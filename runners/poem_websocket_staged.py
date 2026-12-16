"""Staged public WebSocket lifecycle checks against stable POEM snapshot 0.1."""

from __future__ import annotations

import asyncio
import json
import secrets

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, ConnectionClosedError, ConnectionClosedOK, WebSocketException
from websockets.frames import CloseCode
from websockets.protocol import State

from poem_adapter import Adapter, Invocation, Mismatch, expect, remaining, run_cases
from poem_websocket import (
    ACCEPTED, FULL, HANDOFF, INCREMENT, INCREMENT_RESULT, INTERACTION_ID, PATH,
    PROTOCOL, READ, READ_RESULT, WIRE_OPTIONS, expect_payload, scripted_server,
)


TIMEOUT_MS = 30_000
PROBE_ID = "bd68dfd4-4b3d-4a85-99ab-726398ecd56c"
TIMEOUT = {"kind": "unknown", "reason": "timeout"}
LOST = {"kind": "unknown", "reason": "transport"}


class Stages:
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

    async def start(self, port: int, service: str, *, expiry: str | None = None) -> None:
        fixture = {
            "port": port, "service": service, "interactionId": INTERACTION_ID,
            "clock": "manual" if expiry else "native", "timeoutMs": TIMEOUT_MS,
        }
        if expiry:
            fixture["expiry"] = expiry
        expect("start stage", await self.command("start", **fixture), {})

    async def inspect(self, revision: str | None = None) -> None:
        expect("pending service observation", await self.command("inspect"), {
            "outcome": None, "revision": revision, "jobs": [],
        })

    async def result(self, expected: dict) -> None:
        expect("staged WebSocket outcome", await self.command("result"), {"outcome": expected})

    async def finish(self, revision: str | None = None, jobs: tuple[str, ...] = ()) -> None:
        expect("final service effects", await self.command("finish", final=True), {
            "revision": revision, "jobs": list(jobs),
        })


async def no_extra_messages(peer, *, lost: bool = False, timed_out: bool = False) -> None:
    if lost:
        if peer.state != State.OPEN:
            raise Mismatch("initiator closed before the scripted transport loss")
        peer.transport.abort()
    try:
        await peer.recv()
    except ConnectionClosedError as exc:
        normal = (CloseCode.NORMAL_CLOSURE, CloseCode.GOING_AWAY, CloseCode.NO_STATUS_RCVD)
        if (lost or timed_out) and all(frame is None or frame.code in normal for frame in (exc.sent, exc.rcvd)):
            return
        raise
    except ConnectionClosedOK:
        if not lost:
            return
        raise Mismatch("initiator closed before the scripted transport loss") from None
    raise Mismatch("unexpected additional staged WebSocket message")


async def deadline_case(
    stages: Stages, port: int, peers, files: dict[str, bytes],
    service: str, offset: int, application: dict, timer_first: bool,
) -> None:
    await stages.start(port, service, expiry="enabled" if timer_first else "held")
    peer = await peers.upgraded.get()
    if service == "read":
        initiation, reply, success = files[READ], files[READ_RESULT], application
    else:
        initiation, reply, success = files[HANDOFF], files[ACCEPTED].decode("ascii"), {"kind": "handed-off"}
    expect_payload(await peer.recv(), initiation)
    await stages.inspect()
    expect("clock stage", await stages.command("clock", elapsedMs=TIMEOUT_MS + offset), {})
    if timer_first:
        # Prove the timer can settle independently of any matching message.
        await stages.result(TIMEOUT)
        try:
            await peer.send(reply)
        except ConnectionClosed:
            # Expiration may close the transport before late delivery.
            pass
    else:
        # Prevent an already-settled expiry timer from masking the receive-side check.
        await stages.inspect()
        await peer.send(reply)
        await stages.result(success if offset < 0 else TIMEOUT)
    await stages.finish()
    await no_extra_messages(peer, timed_out=offset >= 0)


async def reconnect_case(stages: Stages, port: int, peers, files: dict[str, bytes], application: dict) -> None:
    await stages.start(port, "read")
    first = await peers.upgraded.get()
    expect_payload(await first.recv(), files[READ])
    await stages.inspect()
    await no_extra_messages(first, lost=True)
    await stages.result(LOST)
    expect("connections before explicit reconnect", peers.attempts, 1)

    await stages.start(port, "read")
    second = await peers.upgraded.get()
    expect_payload(await second.recv(), files[READ])
    await stages.inspect()
    # Reuse the frozen ID on the replacement socket, with a distinguishable result.
    await second.send(files[READ_RESULT].replace(b"value=caf\xc3\xa9\n", b"value=fresh\n"))
    expected = {"kind": "application", "body": [{**application["body"][0], "value": "fresh"}]}
    await stages.result(expected)
    await stages.finish()
    await no_extra_messages(second)


async def loss_case(stages: Stages, port: int, peers, files: dict[str, bytes], service: str) -> None:
    setup = {"service": service}
    one_way = service == "one-way"
    if one_way:
        setup.update(capacity=1, startPaused=True)
    result = await stages.command("listen", **setup)
    listener_port = result.get("port")
    if type(listener_port) is not int or not 1 <= listener_port <= 65535:
        raise ValueError("adapter must report a valid staged listener port")
    expect("listen stage", result, {"port": listener_port})
    await stages.start(port, service)
    initiator = await peers.upgraded.get()
    initiation = await initiator.recv()
    expect_payload(initiation, files[HANDOFF if one_way else INCREMENT])
    await stages.inspect(None if one_way else "0")
    async with connect(
        f"ws://127.0.0.1:{listener_port}{PATH}", proxy=None,
        open_timeout=remaining(stages.deadline), **WIRE_OPTIONS,
    ) as responder:
        if responder.subprotocol != PROTOCOL:
            raise Mismatch("staged listener did not negotiate the POEM WebSocket subprotocol")
        await responder.send(initiation)
        withheld = await responder.recv()
        expect_payload(withheld, files[ACCEPTED].decode("ascii") if one_way else files[INCREMENT_RESULT])
        if one_way:
            # Observe the occupied slot before disconnect. Acknowledgement bytes alone
            # don't demonstrate that the native listener actually admitted a job.
            probe = files[HANDOFF].replace(INTERACTION_ID.encode("ascii"), PROBE_ID.encode("ascii"))
            probe = probe.replace(b"value=caf\xc3\xa9\n", b"value=probe\n")
            await responder.send(probe)
            expect_payload(await responder.recv(), files[FULL].decode("ascii").replace(INTERACTION_ID, PROBE_ID))
        await stages.inspect(None if one_way else "1")
        # The responder acted. Drop the initiator transport without forwarding its reply.
        await no_extra_messages(initiator, lost=True)
        await stages.result(LOST)
        await responder.close()
        await no_extra_messages(responder)
    if one_way:
        # A connection-bound reservation must not masquerade as admitted FIFO work.
        expect("admitted jobs after loss", await stages.command("release"), {"jobs": ["café"]})
    await stages.finish(revision=None if one_way else "1", jobs=("café",) if one_way else ())


def staged_case(adapter: Adapter, probe, files: dict[str, bytes], connections: int, *scenario) -> None:
    async def run():
        async with scripted_server(adapter.deadline, connections=connections) as (port, peers):
            async with asyncio.timeout(remaining(adapter.deadline)):
                await probe(Stages(adapter), port, peers, files, *scenario)
                expect("initiator connection attempts", peers.attempts, connections)

    try:
        asyncio.run(run())
    except TimeoutError as exc:
        raise TimeoutError("staged WebSocket case exceeded its deadline") from exc


def run_staged_websocket(assets: dict[str, bytes], invocation: Invocation) -> list[dict]:
    manifest = json.loads(assets["vectors/websocket/manifest.json"])
    files = {name: assets["vectors/" + name] for name in manifest["files"]}
    http = json.loads(assets["vectors/http/manifest.json"])
    body = http["files"]["read-response.telex"]["decoder"]["message"]["body"]
    read = {"kind": "application", "body": body}
    cases = [
        (f"websocket/staged-{service}-{name}-deadline", staged_case,
         (deadline_case, files, 1, service, offset, read, False))
        for service in ("read", "one-way")
        for name, offset in (("before", -1), ("at", 0), ("after", 1))
    ]
    cases.extend(
        (f"websocket/staged-{service}-timer-first", staged_case,
         (deadline_case, files, 1, service, 1, read, True))
        for service in ("read", "one-way")
    )
    cases.extend([
        ("websocket/staged-reconnect", staged_case, (reconnect_case, files, 2, read)),
        ("websocket/staged-lost-commit", staged_case, (loss_case, files, 1, "mutation")),
        ("websocket/staged-lost-handoff", staged_case, (loss_case, files, 1, "one-way")),
    ])
    return run_cases(invocation, cases, (WebSocketException,))
