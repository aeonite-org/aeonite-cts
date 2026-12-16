import asyncio
import json
import os
import shlex
import subprocess
import sys
import unittest
from concurrent.futures import Future
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Condition, Thread
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

try:
    from websockets.exceptions import ConnectionClosed
    from websockets.sync.client import connect
    from websockets.sync.server import serve
except ModuleNotFoundError as exc:
    if exc.name != "websockets":
        raise
    raise unittest.SkipTest("optional POEM WebSocket transport is not installed") from exc

from poem_adapter import Invocation
from poem_websocket import HANDOFF, PATH, PROTOCOL, READ
from poem_websocket_session import HANDED_OFF, REFUSED, Session, Wires, run_websocket_session
import run_poem


def corpus():
    manifest, directory = run_poem.load_snapshot(run_poem.LANE, run_poem.SNAPSHOT)
    return run_poem.verify_corpus(directory, manifest["assets"])


def value(frame):
    return frame.decode().strip().split("\n")[-1].removeprefix("value=")


def interaction_id(frame):
    return frame.decode().split('.interaction\nkind=StringLiteral\nvalue=', 1)[1].split("\n", 1)[0]


class Control:
    """Scripted harness controls. Native verification uses the real implementations."""

    def __init__(self, fault):
        self.fault = fault
        self.wires = Wires(corpus())
        self.changed = Condition()
        self.peers = {}
        self.operations = {}
        self.pending = {}
        self.used = set()
        self.inbound = {}
        self.jobs = []
        self.waiting = []
        self.active = None
        self.released = set()
        self.paused = True
        self.stopping = False
        self.server = None

    def open(self, name, port):
        peer = connect(f"ws://127.0.0.1:{port}{PATH}", subprotocols=[PROTOCOL], proxy=None, compression=None)
        self.peers[name] = peer

        def receive():
            try:
                for frame in peer:
                    if isinstance(frame, bytes) and b"value=initiation\n" in frame:
                        peer.send(self.wires.read_result(interaction_id(frame), "café"))
                        continue
                    if isinstance(frame, bytes):
                        identifier, service = interaction_id(frame), "read"
                        outcome = self.wires.application(value(frame))
                    else:
                        _, identifier, status = frame.split()
                        service = "one-way"
                        outcome = HANDED_OFF if status == "accepted" else {"kind": "rejected", "reason": "full"}
                    with self.changed:
                        key = (name, service, identifier)
                        operation = self.pending.get(key)
                        if self.fault == "wrong-" + service and operation is None:
                            operation = self.pending.get(("primary", service, identifier))
                        if self.fault == "stale-" + service and operation is None and name == "primary":
                            operation = next((future for k, future in self.pending.items() if k[1] == service), None)
                        if self.fault == "first-also" and operation is not None and service == "read":
                            earliest = next(iter(self.pending.values()))
                            if earliest is not operation and not earliest.done():
                                earliest.set_result(outcome)
                        if operation is not None:
                            if not operation.done():
                                operation.set_result(outcome)
                            self.pending = {k: f for k, f in self.pending.items() if f is not operation}
            except ConnectionClosed:
                pass

        Thread(target=receive, daemon=True).start()
        return {}

    def begin(self, fixture):
        name, identifier, service = (fixture[k] for k in ("connectionId", "interactionId", "service"))
        future = Future()
        body = self.wires.payload(READ if service == "read" else HANDOFF, identifier)
        with self.changed:
            self.operations[fixture["operationId"]] = future
            key = (None if self.fault == "global-outbound-history" else name, identifier)
            if key in self.used:
                if self.fault == "send-refused":
                    self.peers[name].send(body)
                future.set_result(REFUSED)
                return {}
            self.used.add(key)
            self.pending[name, service, identifier] = future
        self.peers[name].send(body)
        return {}

    def listen(self, capacity):
        def receive(peer):
            for frame in peer:
                identifier = interaction_id(frame)
                key = None if self.fault == "global-history" else peer
                with self.changed:
                    history = self.inbound.setdefault(key, set())
                    if identifier in history:
                        continue
                    occupied = len(self.waiting)
                    if self.fault == "per-connection-queue":
                        occupied = sum(owner is peer for owner, _ in self.waiting)
                    if self.active is not None and self.fault != "waiting-only":
                        occupied += self.fault != "per-connection-queue" or self.active[0] is peer
                    status = "full" if occupied >= capacity else "accepted"
                    if self.fault != "forget-" + status:
                        history.add(identifier)
                    if status == "accepted":
                        self.waiting.append((peer, value(frame)))
                        self.changed.notify_all()
                peer.send(self.wires.acknowledgement(identifier, status))

        def work():
            with self.changed:
                while self.changed.wait_for(lambda: self.stopping or (not self.paused and self.waiting)):
                    if self.stopping:
                        break
                    self.active = self.waiting.pop(-1 if self.fault == "lifo" else 0)
                    index = len(self.jobs)
                    self.jobs.append(self.active[1])
                    self.changed.notify_all()
                    self.changed.wait_for(lambda: self.stopping or index in self.released)
                    self.active = None

        self.server = serve(receive, "127.0.0.1", 0, subprotocols=[PROTOCOL], compression=None)
        Thread(target=self.server.serve_forever, daemon=True).start()
        Thread(target=work, daemon=True).start()
        return {"port": self.server.socket.getsockname()[1]}

    def snapshot(self):
        with self.changed:
            return {"outcomes": {name: f.result() if f.done() else None for name, f in self.operations.items()},
                    "jobs": list(self.jobs)}

    def close(self):
        for peer in self.peers.values():
            peer.close()
        self.peers.clear()
        if self.server is not None:
            with self.changed:
                self.stopping = True
                self.changed.notify_all()
            self.server.shutdown()
            self.server = None

    def apply(self, op, fixture):
        if op == "connect":
            return self.open(fixture["connectionId"], fixture["port"])
        if op == "begin":
            return self.begin(fixture)
        if op == "inspect":
            return self.snapshot()
        if op == "result":
            return {"outcome": self.operations[fixture["operationId"]].result(timeout=3)}
        if op == "listen":
            assert fixture["startPaused"] and fixture["holdJobs"]
            return self.listen(fixture["capacity"])
        if op == "resume":
            with self.changed:
                self.paused = False
                self.changed.notify_all()
            return {}
        if op == "job":
            index = fixture["index"]
            with self.changed:
                assert self.changed.wait_for(lambda: index < len(self.jobs), timeout=3)
                return {"job": self.jobs[index]}
        if op == "complete":
            with self.changed:
                self.released.add(fixture["index"])
                self.changed.notify_all()
            return {}
        if op == "finish":
            self.close()
            return self.snapshot()
        raise AssertionError(op)


def adapter():
    control = Control(os.environ["POEM_SESSION_FAULT"])
    try:
        for line in sys.stdin:
            request = json.loads(line)
            fixture = request["fixture"]
            operation = request["operation"].removeprefix("ws-stage-")
            payload = control.apply(operation, fixture)
            token = "wrong stage" if control.fault == "stage-id" and operation == "inspect" else fixture["stageId"]
            print(json.dumps({"ok": True, "errors": [], "warnings": [], "result": {"stageId": token, **payload}}),
                  flush=True)
    finally:
        control.close()


class WebSocketSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = corpus()

    def cases(self, fault=""):
        invocation = Invocation(
            [sys.executable, str(Path(__file__).resolve())], None, dict(os.environ, POEM_SESSION_FAULT=fault), 4,
        )
        return {row["caseId"].removeprefix("websocket/session-"): row
                for row in run_websocket_session(self.assets, invocation)}

    def test_loopback_session_controls(self):
        rows = self.cases()
        self.assertEqual(set(rows), {"out-of-order-replies", "wrong-connection", "outbound-replay",
                                     "inbound-replay", "shared-queue-saturation"})
        self.assertTrue(all(row["status"] == "pass" for row in rows.values()), rows)

    def test_fault_controls_fail_the_relevant_case(self):
        for fault, case in (
            ("first-also", "out-of-order-replies"),
            ("wrong-read", "wrong-connection"),
            ("wrong-one-way", "wrong-connection"),
            ("send-refused", "outbound-replay"),
            ("stale-read", "outbound-replay"),
            ("stale-one-way", "outbound-replay"),
            ("forget-accepted", "inbound-replay"),
            ("forget-full", "inbound-replay"),
            ("lifo", "inbound-replay"),
            ("per-connection-queue", "shared-queue-saturation"),
            ("waiting-only", "shared-queue-saturation"),
        ):
            with self.subTest(fault=fault, case=case):
                self.assertEqual(self.cases(fault)[case]["status"], "mismatch", fault)

    def test_global_history_cannot_admit_the_same_id_on_another_socket(self):
        row = self.cases("global-history")["inbound-replay"]
        self.assertEqual(row["status"], "adapter-error")
        self.assertIn("deadline", row["detail"])

    def test_global_outbound_history_cannot_reuse_ids_on_another_socket(self):
        row = self.cases("global-outbound-history")["wrong-connection"]
        self.assertEqual(row["status"], "adapter-error")
        self.assertIn("deadline", row["detail"])

    def test_wrong_stage_id_fails(self):
        self.assertEqual(self.cases("stage-id")["out-of-order-replies"]["status"], "adapter-error")

    def test_public_cli_receipts(self):
        runner = Path(run_poem.__file__).resolve()
        root = os.environ.get("AEONIC_POEM_SPECS_ROOT", str(runner.parents[2] / "aeonite-specs"))
        pin = json.loads((run_poem.LANE / run_poem.MANIFEST).read_bytes())["meta"]["specification_revision"]
        if subprocess.run(["git", "-C", root, "cat-file", "-e", pin], capture_output=True).returncode:
            self.skipTest("local aeonite-specs checkout lacks the POEM pin")
        command = [
            sys.executable, str(runner), "--specs-root", root, "--transport", "websocket", "--session",
            "--sut", shlex.join([sys.executable, str(Path(__file__).resolve())]),
        ]
        for fault, exit_status in (("", 0), ("wrong-read", 1)):
            with self.subTest(fault=fault):
                result = subprocess.run(
                    command, capture_output=True, text=True, timeout=20,
                    env=dict(os.environ, POEM_SESSION_FAULT=fault),
                )
                self.assertEqual(result.returncode, exit_status, (result.stdout, result.stderr))
                receipt = json.loads(result.stdout)
                self.assertEqual(receipt["snapshotId"], run_poem.SNAPSHOT)
                self.assertEqual(receipt["coverage"], "websocket-session-v1")
                self.assertEqual(receipt["status"], "sut-failed" if fault else "sut-passed")
                self.assertFalse(receipt["acceptanceQualification"])
                self.assertEqual(len(receipt["cases"]), 5)
                failed = [row["caseId"] for row in receipt["cases"] if row["status"] != "pass"]
                self.assertEqual(failed, ["websocket/session-wrong-connection"] if fault else [])


class QueueTeardownTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancellation_aborts_both_transports_before_waiting_for_close(self):
        events = []
        sequence = iter(("first", "second"))

        @asynccontextmanager
        async def opened(*args, **kwargs):
            name = next(sequence)
            transport = SimpleNamespace(abort=lambda: events.append(("abort", name)))
            try:
                yield SimpleNamespace(subprotocol=PROTOCOL, transport=transport)
            finally:
                events.append(("close", name))

        session = Session(SimpleNamespace(deadline=float("inf")), Wires(corpus()))
        session.command = AsyncMock(return_value={"port": 12345})
        with patch("poem_websocket_session.connect", opened), self.assertRaises(asyncio.CancelledError):
            async with session.queue():
                raise asyncio.CancelledError
        self.assertEqual(events, [("abort", "first"), ("abort", "second"), ("close", "second"), ("close", "first")])


if __name__ == "__main__":
    adapter()
