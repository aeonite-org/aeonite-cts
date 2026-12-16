"""Public adapter for POEM snapshot 0.1's HTTP vectors."""

from __future__ import annotations

import base64
import io
import json
import re
import secrets
import socket

from poem_adapter import Adapter, Invocation, Mismatch, expect, remaining, run_cases


MAX_WIRE_BYTES = 32_768
MAX_BODY_BYTES = 16_384
TOKEN = rb"[!#$%&'*+.^_\x60|~0-9A-Za-z-]+"
HEADER = re.compile(rb"(" + TOKEN + rb"):([^\x00-\x08\x0a-\x1f\x7f]*)\r\n")
CHUNK_SIZE = re.compile(rb"[0-9A-Fa-f]+")
QUOTED = rb'"(?:[\t \x21\x23-\x5b\x5d-\x7e\x80-\xff]|\\[\t \x21-\x7e\x80-\xff])*"'
CHUNK_EXTENSION = re.compile(rb"[ \t]*;[ \t]*" + TOKEN + rb"(?:[ \t]*=[ \t]*(?:" + TOKEN + rb"|" + QUOTED + rb"))?")


def read_headers(stream: io.BytesIO | io.BufferedReader) -> dict[bytes, list[bytes]]:
    headers: dict[bytes, list[bytes]] = {}
    while (line := stream.readline()) != b"\r\n":
        match = HEADER.fullmatch(line)
        if not match:
            raise ValueError("malformed HTTP header block")
        name, value = match.groups()
        headers.setdefault(name.lower(), []).append(value.strip(b" \t"))
    return headers


def read_chunked(stream: io.BytesIO | io.BufferedReader) -> bytes:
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


def content_length(lengths: list[bytes]) -> int:
    if len(lengths) != 1 or not re.fullmatch(rb"[0-9]+", lengths[0]):
        raise ValueError("invalid HTTP Content-Length")
    digits = lengths[0].lstrip(b"0") or b"0"
    if len(digits) > len(str(MAX_BODY_BYTES)) or int(digits) > MAX_BODY_BYTES:
        raise ValueError("HTTP body exceeds byte limit")
    return int(digits)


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
        length = content_length(lengths)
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
    return run_cases(invocation, cases)
