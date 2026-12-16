import json
import os
import sys
import unittest
from concurrent.futures import Future
from pathlib import Path
from threading import Thread

try:
    from websockets.exceptions import ConnectionClosed, WebSocketException
    from websockets.protocol import State
    from websockets.sync.client import connect
    from websockets.sync.server import serve
except ModuleNotFoundError as exc:
    if exc.name != "websockets":
        raise
    raise unittest.SkipTest("optional POEM WebSocket transport is not installed") from exc

from poem_adapter import Invocation
from poem_websocket_staged import run_staged_websocket
import run_poem


CORPUS = run_poem.LANE / "snapshots/0.1/corpus/vectors"
PROTOCOL = "poem.telex.v1"


def vector(name):
    return (CORPUS / name).read_bytes()


class Fixture:
    """A scripted control for the harness. Native peer runs use real POEM adapters."""

    def __init__(self, fault):
        self.fault = fault
        self.result = None
        self.elapsed = 0
        self.expiry = None
        self.revision = None
        self.jobs = []
        self.queued = []
        self.reservation = None
        self.peer = None
        self.server = None
        self.worker = None

    def listen(self, fixture):
        if fixture["service"] == "mutation":
            self.revision = "0"

        def handle(peer):
            for message in peer:
                if message == vector("http/increment-request.telex"):
                    if self.fault != "no-commit":
                        self.revision = "1"
                    peer.send(vector("http/increment-committed-response.telex"))
                else:
                    lines = message.decode().splitlines()
                    job = lines[-1].removeprefix("value=")
                    interaction_id = [line[6:] for line in lines if line.startswith("value=")][-2]
                    status = "full" if self.queued or self.reservation else "accepted"
                    if status == "accepted" and self.fault != "no-admission":
                        if self.fault == "connection-bound":
                            self.reservation = (peer, job)
                        else:
                            self.queued.append(job)
                    peer.send(f"poem.handoff.v1 {interaction_id} {status}")

        self.server = serve(handle, "127.0.0.1", 0, compression=None, subprotocols=[PROTOCOL])
        self.worker = Thread(target=self.server.serve_forever)
        self.worker.start()
        return {"port": self.server.socket.getsockname()[1]}

    def start(self, fixture):
        if self.peer is not None:
            self.peer.close()
        self.result = Future()
        self.expiry = fixture.get("expiry")
        service = fixture["service"]
        url = f"ws://127.0.0.1:{fixture['port']}/poem"

        def dial():
            return connect(url, proxy=None, subprotocols=[PROTOCOL], compression=None)

        self.peer = dial()
        self.peer.send(vector({
            "read": "http/read-request.telex",
            "mutation": "http/increment-request.telex",
            "one-way": "websocket/one-way-request.telex",
        }[service]))

        def complete():
            try:
                reply = self.peer.recv()
            except ConnectionClosed:
                if self.result.done():
                    return
                if self.fault == "retry":
                    try:
                        dial().close()
                    except (OSError, WebSocketException):
                        pass
                self.result.set_result({"kind": "unknown", "reason": "transport"})
                return
            if self.result.done():
                return
            cutoff = fixture["timeoutMs"]
            expires = self.elapsed > cutoff if self.fault == "inclusive" else self.elapsed >= cutoff
            if expires:
                outcome = {"kind": "unknown", "reason": "timeout"}
                if self.fault == "oversized-extra":
                    self.peer.send(b"x" * 16_385)
            elif service == "one-way":
                assert reply == vector("websocket/handoff-accepted.txt").decode("ascii")
                outcome = {"kind": "handed-off"}
            else:
                value = "fresh" if b"value=fresh\n" in reply else "café"
                if self.fault == "stale":
                    value = "café"
                outcome = {"kind": "application", "body": [
                    {"path": "$.value", "kind": "StringLiteral", "value": value},
                ]}
            self.result.set_result(outcome)

        Thread(target=complete).start()
        return {}

    def apply(self, operation, fixture):
        if operation == "listen":
            return self.listen(fixture)
        if operation == "start":
            return self.start(fixture)
        if operation == "clock":
            self.elapsed = fixture["elapsedMs"]
            if self.elapsed >= 30_000 and (self.expiry == "enabled" or self.fault == "timer-masks-cutoff"):
                reason = "transport" if self.fault == "timer-close-transport" else "timeout"
                self.result.set_result({"kind": "unknown", "reason": reason})
                if self.fault in ("timer-close", "timer-close-transport"):
                    self.peer.close()
            return {}
        if operation == "inspect":
            return {
                "outcome": self.result.result() if self.result.done() else None,
                "revision": self.revision, "jobs": self.jobs,
            }
        if operation == "result":
            return {"outcome": self.result.result(timeout=3)}
        if operation == "release":
            self.jobs.extend(self.queued)
            if self.reservation:
                peer, job = self.reservation
                if peer.state == State.OPEN:
                    self.jobs.append(job)
            return {"jobs": self.jobs}
        if operation == "finish":
            self.close()
            return {"revision": self.revision, "jobs": self.jobs}
        raise AssertionError(operation)

    def close(self):
        if self.peer is not None:
            self.peer.close()
        if self.server is not None:
            self.server.shutdown()
            self.worker.join()
            self.server = None


def adapter_fixture():
    fixture = Fixture(os.environ["POEM_STAGE_FAULT"])
    try:
        for line in sys.stdin:
            request = json.loads(line)
            assert request["lane"] == "poem"
            op = request["operation"].removeprefix("ws-stage-")
            data = request["fixture"]
            value = fixture.apply(op, data)
            stage_id = "stale" if fixture.fault == "stale-stage" and op == "inspect" else data["stageId"]
            result = {**value, "stageId": stage_id}
            print(json.dumps({"ok": True, "errors": [], "warnings": [], "result": result}), flush=True)
    finally:
        fixture.close()


class StagedWebSocketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest, corpus = run_poem.load_snapshot(run_poem.LANE, run_poem.SNAPSHOT)
        cls.assets = run_poem.verify_corpus(corpus, manifest["assets"])

    def cases(self, fault=""):
        invocation = Invocation(
            [sys.executable, str(Path(__file__).resolve())], None, dict(os.environ, POEM_STAGE_FAULT=fault), 5,
        )
        return {row["caseId"]: row for row in run_staged_websocket(self.assets, invocation)}

    def test_eleven_staged_cases_over_loopback(self):
        results = self.cases()
        self.assertEqual(len(results), 11)
        self.assertEqual([row for row in results.values() if row["status"] != "pass"], [])

    def test_timer_first_may_close_after_settling_timeout(self):
        self.assertTrue(all(row["status"] == "pass" for row in self.cases("timer-close").values()))

    def test_boundary_wrong_values_fail(self):
        for fault, case in (
            ("inclusive", "read-at-deadline"),
            ("inclusive", "one-way-at-deadline"),
            ("timer-masks-cutoff", "read-at-deadline"),
            ("timer-close-transport", "read-timer-first"),
            ("stale", "reconnect"),
            ("retry", "lost-commit"),
            ("no-commit", "lost-commit"),
            ("no-admission", "lost-handoff"),
            ("connection-bound", "lost-handoff"),
        ):
            with self.subTest(fault=fault, case=case):
                self.assertEqual(self.cases(fault)["websocket/staged-" + case]["status"], "mismatch")

    def test_stale_stage_reply_fails(self):
        self.assertEqual(self.cases("stale-stage")["websocket/staged-read-at-deadline"]["status"], "adapter-error")

    def test_oversized_extra_message_after_cutoff_fails(self):
        results = self.cases("oversized-extra")
        for service in ("read", "one-way"):
            with self.subTest(service=service):
                self.assertEqual(results[f"websocket/staged-{service}-at-deadline"]["status"], "adapter-error")


if __name__ == "__main__":
    adapter_fixture()
