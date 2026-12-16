"""Public WebSocket session and shared FIFO cases for POEM snapshot 0.1."""

from __future__ import annotations

import asyncio
import json
from contextlib import AsyncExitStack, asynccontextmanager

from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from poem_adapter import Adapter, Invocation, Mismatch, expect, remaining, run_cases
from poem_websocket import (
    ACCEPTED, FULL, HANDOFF, INTERACTION_ID, PATH, PROTOCOL, READ, READ_RESULT,
    WIRE_OPTIONS, WebSocketStages, expect_payload, scripted_server,
)
from poem_websocket_staged import TIMEOUT_MS, no_extra_messages


SECOND_ID = "75eca596-4268-43eb-8c48-55ca3a12a950"
THIRD_ID = "ee8b7e71-e35a-46b0-a0af-a6b1a2c4e33d"
FOURTH_ID = "a48f5dbb-6f02-4bb0-8f3c-6f977750a51f"
HANDED_OFF = {"kind": "handed-off"}
QUEUE_FULL = {"kind": "rejected", "reason": "full"}
REFUSED = {"kind": "refused", "reason": "reused-id"}


class Wires:
    def __init__(self, assets: dict[str, bytes]):
        manifest = json.loads(assets["vectors/websocket/manifest.json"])
        self.files = {name: assets["vectors/" + name] for name in manifest["files"]}
        http = json.loads(assets["vectors/http/manifest.json"])
        self.read_body = http["files"]["read-response.telex"]["decoder"]["message"]["body"]

    def payload(self, name: str, identifier: str) -> bytes:
        return self.files[name].replace(INTERACTION_ID.encode("ascii"), identifier.encode("ascii"), 1)

    def read_result(self, identifier: str, value: str) -> bytes:
        return self.payload(READ_RESULT, identifier).replace(b"value=caf\xc3\xa9\n", f"value={value}\n".encode())

    def application(self, value: str) -> dict:
        return {"kind": "application", "body": [{**self.read_body[0], "value": value}]}

    def handoff(self, identifier: str, job: str) -> bytes:
        return self.payload(HANDOFF, identifier).replace(b"value=caf\xc3\xa9\n", f"value={job}\n".encode())

    def acknowledgement(self, identifier: str, status: str) -> str:
        return self.payload(ACCEPTED if status == "accepted" else FULL, identifier).decode("ascii")


class Session(WebSocketStages):
    def __init__(self, adapter: Adapter, wires: Wires):
        super().__init__(adapter)
        self.wires = wires

    async def begin(self, connection: str, operation: str, identifier: str, service: str = "read") -> None:
        expect("begin stage", await self.command(
            "begin", connectionId=connection, operationId=operation,
            interactionId=identifier, service=service, timeoutMs=TIMEOUT_MS,
        ), {})

    async def initiation(self, peer, connection: str, operation: str, identifier: str, service: str = "read") -> None:
        await self.begin(connection, operation, identifier, service)
        expect_payload(await peer.recv(), self.wires.payload(READ if service == "read" else HANDOFF, identifier))

    async def checkpoint(self, outcomes: dict, jobs: tuple[str, ...] = ()) -> None:
        expect("session observation", await self.command("inspect"), {"outcomes": outcomes, "jobs": list(jobs)})

    async def result(self, operation: str, outcome: dict) -> None:
        expect(f"{operation} outcome", await self.command("result", operationId=operation), {"outcome": outcome})

    async def finish(self, outcomes: dict, jobs: tuple[str, ...] = ()) -> None:
        expect("final session effects", await self.command("finish", final=True), {
            "outcomes": outcomes, "jobs": list(jobs),
        })

    async def reciprocal_read(self, peer, identifier: str) -> None:
        # Witness progress of the native receive loop on the same connection as prior frames.
        await peer.send(self.wires.payload(READ, identifier))
        expect_payload(await peer.recv(), self.wires.payload(READ_RESULT, identifier))

    async def job(self, index: int, value: str) -> None:
        expect("worker start", await self.command("job", index=index), {"job": value})

    async def complete(self, index: int) -> None:
        expect("worker release", await self.command("complete", index=index), {})

    @asynccontextmanager
    async def queue(self):
        result = await self.command("listen", service="one-way", capacity=2, startPaused=True, holdJobs=True)
        port = result.get("port")
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("adapter must report a valid staged WebSocket listener port")
        expect("listen stage", result, {"port": port})
        peers = []
        async with AsyncExitStack() as connections:
            try:
                for _ in range(2):
                    peer = await connections.enter_async_context(connect(
                        f"ws://127.0.0.1:{port}{PATH}", proxy=None,
                        open_timeout=remaining(self.deadline), **WIRE_OPTIONS,
                    ))
                    peers.append(peer)
                    if peer.subprotocol != PROTOCOL:
                        raise Mismatch("staged listener did not negotiate the POEM WebSocket subprotocol")
                yield tuple(peers)
                for peer in peers:
                    await peer.close()
                    await no_extra_messages(peer)
            finally:
                # Cancellation must not start a fresh close handshake for each open peer.
                for peer in peers:
                    peer.transport.abort()

    async def admit(self, peer, identifier: str, job: str, status: str = "accepted") -> None:
        await peer.send(self.wires.handoff(identifier, job))
        expect_payload(await peer.recv(), self.wires.acknowledgement(identifier, status))


async def reverse_replies(session: Session, peer) -> None:
    wires = session.wires
    await session.initiation(peer, "primary", "first", INTERACTION_ID)
    await session.initiation(peer, "primary", "second", SECOND_ID)
    await session.checkpoint({"first": None, "second": None})

    second = wires.application("second result")
    await peer.send(wires.read_result(SECOND_ID, "second result"))
    await session.result("second", second)
    await session.checkpoint({"first": None, "second": second})

    first = wires.application("first result")
    await peer.send(wires.read_result(INTERACTION_ID, "first result"))
    await session.result("first", first)
    await session.finish({"first": first, "second": second})


async def wrong_connection(session: Session, primary, other) -> None:
    wires = session.wires
    await session.initiation(primary, "primary", "read", INTERACTION_ID)
    await session.initiation(primary, "primary", "handoff", SECOND_ID, "one-way")
    await other.send(wires.read_result(INTERACTION_ID, "wrong socket"))
    await other.send(wires.acknowledgement(SECOND_ID, "full"))
    await session.reciprocal_read(other, THIRD_ID)
    await session.checkpoint({"read": None, "handoff": None})

    # The same identifiers are eligible for new outbound waits on the other socket.
    await session.initiation(other, "other", "other-read", INTERACTION_ID)
    await session.initiation(other, "other", "other-handoff", SECOND_ID, "one-way")
    await other.send(wires.read_result(INTERACTION_ID, "other socket"))
    await other.send(wires.acknowledgement(SECOND_ID, "full"))
    separate = {"other-read": wires.application("other socket"), "other-handoff": QUEUE_FULL}
    for operation, outcome in separate.items():
        await session.result(operation, outcome)
    await session.checkpoint({"read": None, "handoff": None, **separate})

    await primary.send(wires.read_result(INTERACTION_ID, "correct socket"))
    await primary.send(wires.acknowledgement(SECOND_ID, "accepted"))
    answer = wires.application("correct socket")
    await session.result("read", answer)
    await session.result("handoff", HANDED_OFF)
    await session.finish({"read": answer, "handoff": HANDED_OFF, **separate})


async def outbound_replay(session: Session, peer) -> None:
    wires = session.wires
    await session.initiation(peer, "primary", "read", INTERACTION_ID)
    await peer.send(wires.read_result(INTERACTION_ID, "original"))
    original = wires.application("original")
    await session.result("read", original)
    await session.initiation(peer, "primary", "handoff", SECOND_ID, "one-way")
    await peer.send(wires.acknowledgement(SECOND_ID, "accepted"))
    await session.result("handoff", HANDED_OFF)

    outcomes = {"read": original, "handoff": HANDED_OFF}
    for operation, identifier, service in (
        ("read-reuse", INTERACTION_ID, "read"),
        ("cross-policy-reuse", INTERACTION_ID, "one-way"),
        ("handoff-reuse", SECOND_ID, "one-way"),
    ):
        await session.begin("primary", operation, identifier, service)
        await session.result(operation, REFUSED)
        outcomes[operation] = REFUSED

    await session.initiation(peer, "primary", "fresh-read", THIRD_ID)
    await session.initiation(peer, "primary", "fresh-handoff", FOURTH_ID, "one-way")
    await peer.send(wires.read_result(INTERACTION_ID, "replayed"))
    await peer.send(wires.acknowledgement(SECOND_ID, "full"))
    # The marker tests continued processing and the independent inbound history.
    await session.reciprocal_read(peer, INTERACTION_ID)
    await session.checkpoint({**outcomes, "fresh-read": None, "fresh-handoff": None})

    await peer.send(wires.read_result(THIRD_ID, "fresh"))
    await peer.send(wires.acknowledgement(FOURTH_ID, "accepted"))
    fresh = wires.application("fresh")
    await session.result("fresh-read", fresh)
    await session.result("fresh-handoff", HANDED_OFF)
    await session.finish({**outcomes, "fresh-read": fresh, "fresh-handoff": HANDED_OFF})


async def inbound_replay(session: Session) -> None:
    wires = session.wires
    async with session.queue() as (first, second):
        await session.admit(first, INTERACTION_ID, "head")
        await session.admit(first, SECOND_ID, "waiting")
        await session.admit(first, THIRD_ID, "declined", "full")
        await session.checkpoint({})
        expect("resume stage", await session.command("resume"), {})
        await session.job(0, "head")
        await session.complete(0)
        # The next callback is a barrier: head has released its slot and waiting holds one.
        await session.job(1, "waiting")
        await first.send(wires.handoff(INTERACTION_ID, "replayed-admission"))
        await first.send(wires.handoff(THIRD_ID, "replayed-decline"))
        await session.admit(first, FOURTH_ID, "marker")
        await session.complete(1)
        await session.job(2, "marker")

        # The original UUID can admit distinct work in the second socket's history.
        await session.admit(second, INTERACTION_ID, "other socket")
        await session.complete(2)
        await session.job(3, "other socket")
        await session.complete(3)
    await session.finish({}, ("head", "waiting", "marker", "other socket"))


async def saturation(session: Session) -> None:
    wires = session.wires
    async with session.queue() as (first, second):
        await session.admit(first, INTERACTION_ID, "head")
        await session.checkpoint({})
        expect("resume stage", await session.command("resume"), {})
        await session.job(0, "head")

        await asyncio.gather(
            first.send(wires.handoff(SECOND_ID, "left")),
            second.send(wires.handoff(THIRD_ID, "right")),
        )
        replies = await asyncio.gather(first.recv(), second.recv())
        admitted = [
            replies[0] == wires.acknowledgement(SECOND_ID, "accepted"),
            replies[1] == wires.acknowledgement(THIRD_ID, "accepted"),
        ]
        expect("one remaining FIFO slot", sum(admitted), 1)
        for reply, identifier, accepted in zip(replies, (SECOND_ID, THIRD_ID), admitted, strict=True):
            expect_payload(reply, wires.acknowledgement(identifier, "accepted" if accepted else "full"))
        winner = "left" if admitted[0] else "right"
        await session.checkpoint({}, ("head",))
        await session.complete(0)
        await session.job(1, winner)
        await session.admit(second, FOURTH_ID, "marker")
        await session.complete(1)
        await session.job(2, "marker")
        await session.complete(2)
    await session.finish({}, ("head", winner, "marker"))


def session_case(adapter: Adapter, wires: Wires, probe, connections: int = 0) -> None:
    async def run():
        session = Session(adapter, wires)
        async with asyncio.timeout(remaining(adapter.deadline)):
            if not connections:
                await probe(session)
                return
            async with scripted_server(adapter.deadline, connections=connections) as (port, peers):
                connected = []
                for name in ("primary", "other")[:connections]:
                    expect("connect stage", await session.command("connect", connectionId=name, port=port), {})
                    connected.append(await peers.upgraded.get())
                await probe(session, *connected)
                for peer in connected:
                    await no_extra_messages(peer)
                expect("initiator connection attempts", peers.attempts, connections)

    try:
        asyncio.run(run())
    except TimeoutError as exc:
        raise TimeoutError("WebSocket session case exceeded its deadline") from exc


def run_websocket_session(assets: dict[str, bytes], invocation: Invocation) -> list[dict]:
    wires = Wires(assets)
    scenarios = [
        ("out-of-order-replies", reverse_replies, 1),
        ("wrong-connection", wrong_connection, 2),
        ("outbound-replay", outbound_replay, 1),
        ("inbound-replay", inbound_replay, 0),
        ("shared-queue-saturation", saturation, 0),
    ]
    return run_cases(invocation, [
        (f"websocket/session-{name}", session_case, (wires, probe, connections))
        for name, probe, connections in scenarios
    ], (WebSocketException,))
