"""Staged public HTTP client checks against stable POEM snapshot 0.1."""

from __future__ import annotations

import errno
import io
import json
import re
import secrets
import select
import socket
from contextlib import contextmanager

from poem_adapter import Adapter, Invocation, Mismatch, expect, remaining, run_cases
from poem_http import MAX_WIRE_BYTES, content_length, exchange, read_chunked, read_headers


TIMEOUT_MS = 30_000
TIMEOUT = {"kind": "unknown", "reason": "timeout"}
LOST = {"kind": "unknown", "reason": "transport"}
INVALID = {"kind": "unknown", "reason": "representation"}
HANDOFF = {"kind": "handed-off"}
INTERACTION = re.compile(
    rb'header=\$\.\["aeon:poem"\]\.interaction\nkind=StringLiteral\nvalue='
    rb'([0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})\n\n'
)


class RequestBytes(io.RawIOBase):
    """Apply a wire budget and the case deadline even to fragmented reads."""

    def __init__(self, peer: socket.socket, deadline: float):
        self.peer = peer
        self.deadline = deadline
        self.received = 0

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        self.peer.settimeout(remaining(self.deadline))
        limit = MAX_WIRE_BYTES + 1 - self.received
        size = self.peer.recv_into(memoryview(buffer)[:limit])
        self.received += size
        if self.received > MAX_WIRE_BYTES:
            raise ValueError("HTTP request exceeds wire byte limit")
        return size


def send(peer: socket.socket, data: bytes, deadline: float) -> None:
    peer.settimeout(remaining(deadline))
    peer.sendall(data)


def close_response(peer: socket.socket) -> None:
    try:
        peer.shutdown(socket.SHUT_WR)
    except OSError as exc:
        if exc.errno not in (errno.ECONNRESET, errno.ENOTCONN):
            raise
        # A client may already have closed after receiving a complete response.


def read_request(stream: io.BufferedReader, peer: socket.socket, binding: dict, deadline: float) -> bytes:
    line = f"{binding['method']} {binding['path']} HTTP/{binding['httpVersion']}\r\n".encode("ascii")
    if stream.readline() != line:
        raise Mismatch("expected the snapshot HTTP request line")
    headers = read_headers(stream)
    if headers.get(b"host") != [f"127.0.0.1:{peer.getsockname()[1]}".encode("ascii")]:
        raise Mismatch("expected one Host field matching the loopback authority")
    types = [value.lower() for value in headers.get(b"content-type", [])]
    if types != [binding["mediaType"].encode("ascii").lower()] or b"content-encoding" in headers:
        raise Mismatch("HTTP request representation differs from snapshot expectation")
    lengths = headers.get(b"content-length", [])
    codings = headers.get(b"transfer-encoding", [])
    if codings and (lengths or [coding.lower() for coding in codings] != [b"chunked"]):
        raise ValueError("unsupported HTTP request framing")
    length = None if codings else content_length(lengths)
    if [value.lower() for value in headers.get(b"expect", [])] == [b"100-continue"]:
        send(peer, b"HTTP/1.1 100 Continue\r\n\r\n", deadline)
    if length is None:
        return read_chunked(stream)
    body = stream.read(length)
    if len(body) != length:
        raise ValueError("incomplete HTTP request body")
    return body


def verify_initiation(body: bytes, frozen: bytes, one_way: bool) -> tuple[bytes | None, bytes | None]:
    actual = INTERACTION.search(body)
    pinned = INTERACTION.search(frozen)
    if one_way:
        # HTTP one-way may omit the identifier or include a canonical UUIDv4.
        normalized = body if actual is None else body[:actual.start()] + body[actual.end():]
        # The optional field belongs at the end of the POEM header records.
        if actual is not None and actual.start() != frozen.index(b"\n\npath=") + 2:
            raise Mismatch("HTTP one-way interaction identifier is out of order")
    else:
        if actual is None or pinned is None:
            raise Mismatch("expected a canonical HTTP single-response interaction identifier")
        normalized = body[:actual.start(1)] + pinned[1] + body[actual.end(1):]
    if normalized != frozen:
        raise Mismatch("HTTP initiation differs from snapshot expectation")
    return (actual[1] if actual else None, pinned[1] if pinned else None)


def response(status: int, media_type: str | None = None, body: bytes = b"") -> bytes:
    reason = "OK" if status == 200 else "No Content"
    fields = [f"HTTP/1.1 {status} {reason}", "Connection: close"]
    if media_type is not None:
        fields.append(f"Content-Type: {media_type}")
    if status != 204:
        fields.append(f"Content-Length: {len(body)}")
    return "\r\n".join(fields).encode("ascii") + b"\r\n\r\n" + body


class Stages:
    def __init__(self, adapter: Adapter):
        self.adapter = adapter
        self.deadline = adapter.deadline

    def command(self, operation: str, *, final: bool = False, **fixture) -> dict:
        token = secrets.token_hex(16)
        self.adapter.send(f"http-stage-{operation}", {**fixture, "stageId": token})
        if final:
            self.adapter.close_input()
        result = self.adapter.receive()
        if result.pop("stageId", None) != token:
            raise ValueError("adapter result does not match the current HTTP stage")
        if final:
            self.adapter.finish()
        return result

    @contextmanager
    def start(self, binding: dict, service: str, frozen: bytes, *, expiry: str | None = None):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(2)
            fixture = {
                "port": listener.getsockname()[1], "service": service, "timeoutMs": TIMEOUT_MS,
                "clock": "manual" if expiry else "native",
            }
            if expiry:
                fixture["expiry"] = expiry
            expect("start stage", self.command("start", **fixture), {})
            listener.settimeout(remaining(self.deadline))
            peer, _ = listener.accept()
            with peer, io.BufferedReader(RequestBytes(peer, self.deadline)) as stream:
                body = read_request(stream, peer, binding, self.deadline)
                received_id, frozen_id = verify_initiation(body, frozen, service == "one-way")
                yield peer, body, received_id, frozen_id
                try:
                    extra = stream.read(1)
                except ConnectionResetError:
                    # A client may abort after settling and closing the exchange.
                    # Bytes already read ahead are still checked by the buffered stream.
                    extra = b""
                if extra:
                    raise Mismatch("unexpected additional bytes from the HTTP initiator")
                if select.select([listener], [], [], 0)[0]:
                    raise Mismatch("unexpected additional HTTP connection")

    def inspect(self, revision: str | None = None) -> None:
        expect("pending operation and service effects", self.command("inspect"), {
            "outcome": None, "revision": revision, "jobs": [],
        })

    def result(self, outcome: dict) -> None:
        expect("HTTP client outcome", self.command("result"), {"outcome": outcome})

    def finish(self, outcome: dict, revision: str | None = None, jobs: tuple[str, ...] = ()) -> None:
        expect("final outcome and service effects", self.command("finish", final=True), {
            "outcome": outcome, "revision": revision, "jobs": list(jobs),
        })


def terminal(files: dict, case: dict, received_id: bytes | None, frozen_id: bytes | None) -> bytes:
    name = case["response"]["body"]
    return b"" if name is None else files[name].replace(frozen_id, received_id, 1)


def deadline_case(adapter, binding, files, case, success, offset, timer_first) -> None:
    stages = Stages(adapter)
    with stages.start(
        binding, case["listener"], files[case["request"]], expiry="enabled" if timer_first else "held",
    ) as (peer, _, received_id, frozen_id):
        stages.inspect()
        expect("clock stage", stages.command("clock", elapsedMs=TIMEOUT_MS + offset), {})
        expected = success if offset < 0 else TIMEOUT
        if timer_first:
            stages.result(TIMEOUT)
        else:
            stages.inspect()
        reply = case["response"]
        wire = response(reply["status"], reply["contentType"], terminal(files, case, received_id, frozen_id))
        try:
            send(peer, wire, stages.deadline)
        except OSError as exc:
            if not timer_first or exc.errno not in (errno.EPIPE, errno.ECONNRESET, errno.ENOTCONN):
                raise
        else:
            close_response(peer)
        stages.result(expected)
        stages.finish(expected)


def invalid_case(adapter, binding, files, case, variant) -> None:
    stages = Stages(adapter)
    with stages.start(binding, case["listener"], files[case["request"]]) as (peer, _, received_id, frozen_id):
        stages.inspect()
        if variant == "ack":
            wire = response(204, binding["mediaType"])
        else:
            first = terminal(files, case, received_id, frozen_id)
            second = first if variant == "duplicate" else files["read-invalid-metadata-error.telex"].replace(
                frozen_id, received_id, 1,
            )
            wire = response(200, binding["mediaType"], first + b"\n" + second)
        send(peer, wire, stages.deadline)
        close_response(peer)
        stages.result(INVALID)
        stages.finish(INVALID)


def loss_case(adapter, binding, files, case) -> None:
    stages = Stages(adapter)
    service = case["listener"]
    one_way = service == "one-way"
    setup = {"capacity": 1, "startPaused": True} if one_way else {}
    listener = stages.command("listen", service=service, **setup)
    port = listener.get("port")
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("adapter must report a valid staged HTTP listener port")
    expect("listen stage", listener, {"port": port})

    with stages.start(binding, service, files[case["request"]]) as (peer, initiation, received_id, frozen_id):
        if port == peer.getsockname()[1]:
            raise ValueError("staged responder and scripted peer must use distinct ports")
        stages.inspect(None if one_way else "0")
        reply = case["response"]
        media = [] if reply["contentType"] is None else [reply["contentType"].encode("ascii").lower()]
        if exchange(port, binding, initiation, stages.deadline) != (
            reply["status"], media, terminal(files, case, received_id, frozen_id),
        ):
            raise Mismatch("withheld HTTP reply differs from snapshot expectation")
        revision = case["effects"]["revision"]
        jobs = case["effects"]["jobs"]
        if one_way:
            # A distinct job must see the occupied slot while the original job is paused.
            probe = files[case["request"]].replace(jobs[0].encode("utf-8"), b"probe")
            if exchange(port, binding, probe, stages.deadline) != (503, [], b""):
                raise Mismatch("paused FIFO did not reject a second job")
        stages.inspect(revision)
        # The responder has acted. Deliver EOF to the original client without its reply.
        peer.shutdown(socket.SHUT_WR)
        stages.result(LOST)
        if one_way:
            expect("FIFO work after acknowledgement loss", stages.command("release"), {"jobs": jobs})
        stages.finish(LOST, revision, jobs)


def run_staged_http(assets: dict[str, bytes], invocation: Invocation) -> list[dict]:
    prefix = "vectors/http/"
    manifest = json.loads(assets[prefix + "manifest.json"])
    files = {name: assets[prefix + name] for name in manifest["files"]}
    binding = manifest["binding"]
    by_id = {case["id"]: case for case in manifest["cases"]}
    read, handoff = by_id["single-read"], by_id["one-way-handoff"]
    application = {"kind": "application", "body": manifest["files"][read["response"]["body"]]["decoder"]["message"]["body"]}
    cases = [
        (f"http/staged-{case['listener']}-{boundary}", deadline_case, (binding, files, case, success, offset, timer))
        for case, success in ((read, application), (handoff, HANDOFF))
        for boundary, offset, timer in (
            ("before-deadline", -1, False), ("at-deadline", 0, False),
            ("after-deadline", 1, False), ("timer-first", 1, True),
        )
    ]
    cases.extend([
        ("http/staged-duplicate-terminals", invalid_case, (binding, files, read, "duplicate")),
        ("http/staged-conflicting-terminals", invalid_case, (binding, files, read, "conflict")),
        ("http/staged-invalid-acknowledgement", invalid_case, (binding, files, handoff, "ack")),
        ("http/staged-lost-commit", loss_case, (binding, files, by_id["committed-increment"])),
        ("http/staged-lost-handoff", loss_case, (binding, files, handoff)),
    ])
    return run_cases(invocation, cases)
