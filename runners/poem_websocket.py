"""Live public WebSocket scenarios using the POEM snapshot 0.1 vectors."""

from __future__ import annotations

import asyncio
import json
import secrets
import socket
from contextlib import ExitStack, asynccontextmanager, contextmanager
from http import HTTPStatus

from websockets.asyncio.server import ServerConnection, serve
from websockets.exceptions import ConnectionClosedOK, WebSocketException
from websockets.sync.client import connect

from poem_adapter import Adapter, Invocation, Mismatch, expect, remaining, run_cases


PROTOCOL = "poem.telex.v1"
PATH = "/poem"
INTERACTION_ID = "574f9552-ccce-4611-a742-5adaed4acb9f"
WIRE_OPTIONS = {
    "subprotocols": [PROTOCOL],
    "compression": None,
    "ping_interval": None,
    "close_timeout": 0.2,
    "max_size": 16_384,
    "max_queue": 4,
}
READ = "http/read-request.telex"
READ_RESULT = "http/read-response.telex"
ERROR_RESULT = "http/read-invalid-metadata-error.telex"
INCREMENT = "http/increment-request.telex"
INCREMENT_RESULT = "http/increment-committed-response.telex"
HANDOFF = "websocket/one-way-request.telex"
NO_ID = "http/one-way-request.telex"
ACCEPTED = "websocket/handoff-accepted.txt"
FULL = "websocket/handoff-full.txt"
TRAILING_LF = "websocket/handoff-full-trailing-lf.txt"


class WebSocketStages:
    def __init__(self, adapter: Adapter):
        self.adapter = adapter
        self.deadline = adapter.deadline

    async def command(self, operation: str, *, final: bool = False, **fixture) -> dict:
        token = secrets.token_hex(16)

        def exchange():
            self.adapter.send(f"ws-stage-{operation}", {**fixture, "stageId": token})
            if final:
                self.adapter.close_input()
            result = self.adapter.receive()
            if result.pop("stageId", None) != token:
                raise ValueError("adapter result does not match the current WebSocket stage")
            if final:
                self.adapter.finish()
            return result

        return await asyncio.to_thread(exchange)


def observe(adapter: Adapter) -> dict:
    request_id = secrets.token_hex(16)
    adapter.send("ws-observe", {"observationId": request_id})
    adapter.close_input()
    result = adapter.receive()
    adapter.finish()
    if result.pop("observationId", None) != request_id:
        raise ValueError("adapter observation does not match the ws-observe request")
    return result


def expect_payload(actual: bytes | str, expected: bytes | str) -> None:
    if type(actual) is not type(expected) or actual != expected:
        kind = "binary" if isinstance(expected, bytes) else "text"
        raise Mismatch(f"WebSocket message differs from expected {kind} payload")


def finish_exchange(peer, deadline: float) -> None:
    # Any extra messages already delivered before the close remain readable.
    peer.close()
    try:
        peer.recv(timeout=remaining(deadline))
    except ConnectionClosedOK:
        return
    raise Mismatch("unexpected additional WebSocket message")


@contextmanager
def listener_connection(port: int, deadline: float):
    with connect(
        f"ws://127.0.0.1:{port}{PATH}", proxy=None,
        open_timeout=remaining(deadline), **WIRE_OPTIONS,
    ) as peer:
        if peer.subprotocol != PROTOCOL:
            raise Mismatch("listener did not negotiate the POEM WebSocket subprotocol")
        yield peer


def listener_case(adapter: Adapter, files: dict[str, bytes], service: str) -> None:
    setup = {"service": service}
    if service == "one-way":
        setup.update(capacity=1, startPaused=True)
    adapter.send("ws-listen", setup)
    port = adapter.receive().get("port")
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("adapter must report a valid IPv4 loopback listener port")
    deadline = adapter.deadline
    with ExitStack() as sockets:
        peer = sockets.enter_context(listener_connection(port, deadline))
        if service == "one-way":
            peer.send(files[NO_ID])
            # Distinct jobs let the observation identify which initiation reached the FIFO.
            probe = files[HANDOFF].replace(b"value=caf\xc3\xa9\n", b"value=probe\n")
            peer.send(probe)
            expect_payload(peer.recv(timeout=remaining(deadline)), files[ACCEPTED].decode("ascii"))
            other = sockets.enter_context(listener_connection(port, deadline))
            other.send(files[HANDOFF])
            expect_payload(other.recv(timeout=remaining(deadline)), files[FULL].decode("ascii"))
            finish_exchange(other, deadline)
        else:
            initiation, terminal = (READ, READ_RESULT) if service == "read" else (INCREMENT, INCREMENT_RESULT)
            peer.send(files[initiation])
            expect_payload(peer.recv(timeout=remaining(deadline)), files[terminal])
        finish_exchange(peer, deadline)

    expect("WebSocket protected effects", observe(adapter), {
        "lookups": ["welcome"] if service == "read" else [],
        "jobs": ["probe"] if service == "one-way" else [],
        "revision": "1" if service == "mutation" else None,
        "jobsBeforeResume": [] if service == "one-way" else None,
    })


@asynccontextmanager
async def scripted_server(deadline: float, connections: int = 1):
    peers = ScriptedPeers(connections)
    done = asyncio.Event()
    transports = {}

    class CaseConnection(ServerConnection):
        def connection_made(self, transport):
            super().connection_made(transport)
            peers.attempts += 1
            if done.is_set() or peers.attempts > connections:
                transport.abort()
            else:
                transports[self] = transport

        def connection_lost(self, exc):
            transports.pop(self, None)
            super().connection_lost(exc)

    async def ready(peer):
        if done.is_set():
            return
        peers.upgraded.put_nowait(peer)
        await done.wait()

    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]

        def validate_request(peer, request):
            expected = {
                "Host": [f"127.0.0.1:{port}"],
                "Sec-WebSocket-Version": ["13"],
                "Sec-WebSocket-Protocol": [PROTOCOL],
            }
            if request.path != PATH or any(request.headers.get_all(k) != v for k, v in expected.items()):
                return peer.respond(HTTPStatus.BAD_REQUEST, "Invalid POEM upgrade\n")
            return None

        async with serve(
            ready, sock=listener, open_timeout=remaining(deadline),
            process_request=validate_request, create_connection=CaseConnection, **WIRE_OPTIONS,
        ):
            try:
                yield port, peers
            finally:
                done.set()
                # Close incomplete upgrades at the case deadline rather than waiting
                # for each connection's independently scheduled handshake timeout.
                for transport in tuple(transports.values()):
                    transport.abort()


class ScriptedPeers:
    def __init__(self, connections: int):
        self.attempts = 0
        self.upgraded: asyncio.Queue[ServerConnection] = asyncio.Queue(maxsize=connections)


def initiator_case(
    adapter: Adapter, files: dict[str, bytes], service: str, expected_wire: str,
    replies: tuple[tuple[str, bool], ...], expected_outcome: dict, duplex: bool = False,
) -> None:
    async def exchange():
        async with scripted_server(adapter.deadline) as (port, peers):
            async with asyncio.timeout(remaining(adapter.deadline)):
                adapter.send("ws-connect", {"service": service, "port": port, "interactionId": INTERACTION_ID})
                peer = await peers.upgraded.get()
                expect_payload(await peer.recv(), files[expected_wire])
                if duplex:
                    await peer.send(files[READ])
                    expect_payload(await peer.recv(), files[READ_RESULT])
                for name, text in replies:
                    data = files[name]
                    await peer.send(data.decode("ascii") if text else data)
                # The peer may perform its close handshake before the adapter exits.
                observed = await asyncio.to_thread(observe, adapter)
                expect("WebSocket initiator outcome", observed, {
                    "outcome": expected_outcome, "lookups": ["welcome"] if duplex else [],
                })
                await peer.close()
                try:
                    await peer.recv()
                except ConnectionClosedOK:
                    return
                raise Mismatch("unexpected additional WebSocket message")

    asyncio.run(exchange())


def run_websocket_vectors(assets: dict[str, bytes], invocation: Invocation) -> list[dict]:
    manifest = json.loads(assets["vectors/websocket/manifest.json"])
    files = {name: assets["vectors/" + name] for name in manifest["files"]}
    expected = json.loads(assets["vectors/http/manifest.json"])["files"]

    def application(name: str) -> dict:
        return {"kind": "application", "body": expected[name]["decoder"]["message"]["body"]}

    cases = [
        (f"websocket/listener-{service}", listener_case, (files, service))
        for service in ("read", "mutation", "one-way")
    ]
    scenarios = [
        ("duplex-read", "read", READ, ((READ_RESULT, False),), application("read-response.telex"), True),
        ("protocol-error", "read", READ, ((ERROR_RESULT, False),), {
            "kind": "protocol-error", "errorId": expected["read-invalid-metadata-error.telex"]["decoder"]["message"]["errorId"],
        }, False),
        ("commit", "mutation", INCREMENT, ((INCREMENT_RESULT, False),), application("increment-committed-response.telex"), False),
        ("handoff-accepted", "one-way", HANDOFF, ((TRAILING_LF, True), (FULL, False), (ACCEPTED, True)),
         {"kind": "handed-off"}, False),
        ("handoff-full", "one-way", HANDOFF, ((FULL, True),), {"kind": "rejected", "reason": "full"}, False),
    ]
    cases.extend((f"websocket/initiator-{name}", initiator_case, (files, *args)) for name, *args in scenarios)
    return run_cases(invocation, cases, (WebSocketException,))
