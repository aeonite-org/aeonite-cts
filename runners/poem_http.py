"""Public adapter for POEM snapshot 0.1's HTTP vectors."""

from __future__ import annotations

import base64
import io
import json
import os
import re
import secrets
import select
import signal
import socket
import subprocess
import time
from contextlib import contextmanager
from dataclasses import dataclass


MAX_LINE_BYTES = 32_768
MAX_WIRE_BYTES = 32_768
MAX_BODY_BYTES = 16_384
TOKEN = rb"[!#$%&'*+.^_\x60|~0-9A-Za-z-]+"
HEADER = re.compile(rb"(" + TOKEN + rb"):([^\x00-\x08\x0a-\x1f\x7f]*)\r\n")
CHUNK_SIZE = re.compile(rb"[0-9A-Fa-f]+")
QUOTED = rb'"(?:[\t \x21\x23-\x5b\x5d-\x7e\x80-\xff]|\\[\t \x21-\x7e\x80-\xff])*"'
CHUNK_EXTENSION = re.compile(rb"[ \t]*;[ \t]*" + TOKEN + rb"(?:[ \t]*=[ \t]*(?:" + TOKEN + rb"|" + QUOTED + rb"))?")


class Mismatch(ValueError):
    """A normative observation differs from the snapshot."""


def expect(label: str, actual: object, expected: object) -> None:
    # JSON comparison preserves types and list order while ignoring object order.
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise Mismatch(f"{label} differs from snapshot expectation")


def remaining(deadline: float) -> float:
    until = deadline - time.monotonic()
    if until <= 0:
        raise TimeoutError("case deadline exceeded")
    return until


def unique_fields(pairs: list[tuple[str, object]]) -> dict:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate adapter JSON key")
    return fields


def invalid_constant(value: str) -> None:
    raise ValueError(f"invalid adapter JSON constant: {value}")


@dataclass(frozen=True)
class Invocation:
    command: list[str]
    cwd: str | None
    env: dict[str, str]
    timeout: float

    @contextmanager
    def start(self, case_id: str):
        deadline = time.monotonic() + self.timeout
        process = subprocess.Popen(
            self.command, cwd=self.cwd, env=self.env, start_new_session=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        )
        try:
            yield Adapter(process, case_id, deadline)
        finally:
            # Also clean up helpers that kept an adapter pipe or listener open.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.stdin.close()
            process.stdout.close()
            process.wait()


class Adapter:
    def __init__(self, process: subprocess.Popen, case_id: str, deadline: float):
        self.process = process
        self.case_id = case_id
        self.deadline = deadline
        self.pending = bytearray()
        self.input_fd = process.stdin.fileno()
        self.output_fd = process.stdout.fileno()
        os.set_blocking(self.input_fd, False)

    def send(self, operation: str, fixture: dict) -> None:
        payload = json.dumps({
            "lane": "poem", "case_id": self.case_id, "operation": operation,
            "fixture": fixture, "policy": {},
        }).encode("ascii") + b"\n"
        while payload:
            if not select.select([], [self.input_fd], [], remaining(self.deadline))[1]:
                raise TimeoutError("adapter did not read input before deadline")
            try:
                payload = payload[os.write(self.input_fd, payload):]
            except BlockingIOError:
                continue

    def close_input(self) -> None:
        self.process.stdin.close()

    def read(self, size: int) -> bytes:
        if not select.select([self.output_fd], [], [], remaining(self.deadline))[0]:
            raise TimeoutError("adapter did not complete output before deadline")
        return os.read(self.output_fd, size)

    def receive(self) -> dict:
        scanned = 0
        while (end := self.pending.find(b"\n", scanned)) < 0:
            scanned = len(self.pending)
            if scanned == MAX_LINE_BYTES:
                raise ValueError("adapter envelope exceeds byte limit")
            chunk = self.read(min(4096, MAX_LINE_BYTES - scanned))
            if not chunk:
                raise ValueError("adapter closed stdout before a complete envelope")
            self.pending.extend(chunk)
        line = self.pending[:end]
        del self.pending[:end + 1]
        output = json.loads(
            line.decode("utf-8"), object_pairs_hook=unique_fields, parse_constant=invalid_constant,
        )
        if (
            not isinstance(output, dict) or output.get("ok") is not True
            or output.get("errors") != [] or not isinstance(output.get("warnings"), list)
            or not isinstance(output.get("result"), dict)
        ):
            raise ValueError("adapter must report a successful observation envelope")
        return output["result"]

    def finish(self) -> None:
        if self.pending or self.read(1):
            raise ValueError("adapter emitted extra stdout after its final envelope")
        if self.process.wait(timeout=remaining(self.deadline)):
            raise ValueError("adapter exited unsuccessfully")


def read_headers(stream: io.BytesIO) -> dict[bytes, list[bytes]]:
    headers: dict[bytes, list[bytes]] = {}
    while (line := stream.readline()) != b"\r\n":
        match = HEADER.fullmatch(line)
        if not match:
            raise ValueError("malformed HTTP header block")
        name, value = match.groups()
        headers.setdefault(name.lower(), []).append(value.strip(b" \t"))
    return headers


def read_chunked(stream: io.BytesIO) -> bytes:
    body = bytearray()
    while True:
        line = stream.readline()
        if not line.endswith(b"\r\n") or not (size := CHUNK_SIZE.match(line)):
            raise ValueError("invalid HTTP chunk size")
        end = len(line) - 2
        cursor = size.end()
        while cursor < end:
            extension = CHUNK_EXTENSION.match(line, cursor, end)
            if not extension:
                raise ValueError("invalid HTTP chunk extension")
            cursor = extension.end()
        length = int(size[0], 16)
        if length > MAX_BODY_BYTES - len(body):
            raise ValueError("HTTP body exceeds byte limit")
        if length == 0:
            trailers = read_headers(stream)
            if trailers.keys() & {b"content-type", b"content-encoding", b"content-length", b"transfer-encoding"}:
                raise ValueError("unexpected HTTP representation or framing trailer")
            return bytes(body)
        body.extend(stream.read(length))
        if stream.read(2) != b"\r\n":
            raise ValueError("incomplete HTTP chunk")


def parse_response(wire: bytes) -> tuple[int, list[bytes], bytes]:
    stream = io.BytesIO(wire)
    while True:
        line = stream.readline()
        match = re.fullmatch(rb"HTTP/1\.1 ([1-5][0-9]{2}) [\t\x20-\x7e\x80-\xff]*\r\n", line)
        if not match:
            raise ValueError("expected an HTTP/1.1 status line")
        status = int(match[1])
        headers = read_headers(stream)
        if status == 101:
            raise ValueError("unexpected HTTP upgrade")
        if status >= 200:
            break
        if b"content-length" in headers or b"transfer-encoding" in headers:
            raise ValueError("unexpected informational response framing")

    if b"content-encoding" in headers:
        raise ValueError("unexpected HTTP Content-Encoding")
    lengths = headers.get(b"content-length", [])
    codings = headers.get(b"transfer-encoding", [])
    if status == 204 and (lengths or codings):
        raise ValueError("unexpected HTTP 204 framing")
    if codings:
        if lengths or [coding.lower() for coding in codings] != [b"chunked"]:
            raise ValueError("unsupported HTTP Transfer-Encoding")
        body = read_chunked(stream)
    elif lengths:
        if len(lengths) != 1 or not re.fullmatch(rb"[0-9]+", lengths[0]):
            raise ValueError("invalid HTTP Content-Length")
        digits = lengths[0].lstrip(b"0") or b"0"
        if len(digits) > len(str(MAX_BODY_BYTES)) or int(digits) > MAX_BODY_BYTES:
            raise ValueError("HTTP body exceeds byte limit")
        length = int(digits)
        body = stream.read(length)
        if len(body) != length:
            raise ValueError("incomplete HTTP body")
    else:
        body = stream.read(MAX_BODY_BYTES + 1)
    if len(body) > MAX_BODY_BYTES or stream.read(1):
        raise ValueError("extra bytes after HTTP response or body exceeds byte limit")
    return status, [value.lower() for value in headers.get(b"content-type", [])], body


def exchange(port: int, binding: dict, body: bytes, deadline: float) -> tuple[int, list[bytes], bytes]:
    wire = bytearray()
    headers = (
        f"{binding['method']} {binding['path']} HTTP/{binding['httpVersion']}\r\n"
        f"Host: 127.0.0.1:{port}\r\n"
        f"Content-Type: {binding['mediaType']}\r\n"
        f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n"
    ).encode("ascii")
    with socket.create_connection(("127.0.0.1", port), timeout=remaining(deadline)) as peer:
        peer.settimeout(remaining(deadline))
        peer.sendall(headers + body)
        while True:
            peer.settimeout(remaining(deadline))
            chunk = peer.recv(min(4096, MAX_WIRE_BYTES + 1 - len(wire)))
            if not chunk:
                break
            wire.extend(chunk)
            if len(wire) > MAX_WIRE_BYTES:
                raise ValueError("HTTP response exceeds wire byte limit")
    return parse_response(wire)


def decode_case(adapter: Adapter, data: bytes, expected: dict) -> None:
    adapter.send("decode", {"bytes": base64.b64encode(data).decode("ascii")})
    adapter.close_input()
    observed = adapter.receive()
    adapter.finish()
    expect("decoder result", observed, expected)


def http_case(adapter: Adapter, case: dict, binding: dict, files: dict[str, bytes]) -> None:
    listener = case["listener"]
    adapter.send("listen", {
        "listener": listener, "discloseProtocolErrors": case["discloseProtocolErrors"],
    })
    port = adapter.receive().get("port")
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("adapter must report a valid IPv4 loopback listener port")
    status, content_types, body = exchange(port, binding, files[case["request"]], adapter.deadline)
    expected = case["response"]
    expect("HTTP status", status, expected["status"])
    media_type = expected["contentType"]
    if content_types != ([] if media_type is None else [media_type.encode("ascii").lower()]):
        raise Mismatch("HTTP Content-Type differs from snapshot expectation")
    if body != (b"" if expected["body"] is None else files[expected["body"]]):
        raise Mismatch("HTTP body bytes differ from snapshot expectation")
    observation_id = secrets.token_hex(16)
    adapter.send("observe", {"status": status, "observationId": observation_id})
    adapter.close_input()
    observed = adapter.receive()
    adapter.finish()
    if observed.pop("observationId", None) != observation_id:
        raise ValueError("adapter observation does not match the observe request")
    expect("protected effects", observed, {
        **case["effects"], "jobsBeforeResume": [] if listener == "one-way" else None,
    })


def run_http_vectors(assets: dict[str, bytes], invocation: Invocation) -> list[dict]:
    prefix = "vectors/http/"
    manifest = json.loads(assets[prefix + "manifest.json"])
    files = {name: assets[prefix + name] for name in manifest["files"]}
    cases = [
        (f"decode/{name}", decode_case, (files[name], pinned["decoder"]))
        for name, pinned in manifest["files"].items()
    ] + [
        (f"http/{case['id']}", http_case, (case, manifest["binding"], files))
        for case in manifest["cases"]
    ]
    results = []
    for case_id, probe, args in cases:
        try:
            with invocation.start(case_id) as adapter:
                probe(adapter, *args)
        except Mismatch as exc:
            results.append({"caseId": case_id, "status": "mismatch", "detail": str(exc)})
        except (OSError, ValueError, RecursionError, subprocess.SubprocessError) as exc:
            results.append({"caseId": case_id, "status": "adapter-error", "detail": str(exc)})
        else:
            results.append({"caseId": case_id, "status": "pass"})
    return results
