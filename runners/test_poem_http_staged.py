import json
import os
import shlex
import socket
import subprocess
import sys
import unittest
from concurrent.futures import Future
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from poem_http import parse_response
from poem_http_staged import INTERACTION, TIMEOUT, LOST, TIMEOUT_MS
import run_poem


CORPUS = run_poem.LANE / "snapshots/0.1/corpus/vectors/http"
MEDIA = "application/vnd.aeon.poem-experiment+telex"
NEW_ID = b"9a398560-da66-45e1-9717-b6e24598ccfe"


def vector(name):
    return (CORPUS / name).read_bytes()


class Control:
    """Scripted harness controls. They do not implement POEM."""

    def __init__(self):
        self.case = None
        self.elapsed = 0
        self.outcome = Future()
        self.revision = None
        self.queued = []
        self.jobs = []
        self.fault = os.getenv("HTTP_STAGE_CONTROL")
        self.listener = None
        self.worker = None

    def listen(self, fixture):
        state = self
        mutation = fixture["service"] == "mutation"
        if mutation:
            self.revision = "0"

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_):
                pass

            def do_POST(self):
                initiation = self.rfile.read(int(self.headers["Content-Length"]))
                if mutation:
                    state.revision = "0" if state.fault == "no-commit" else "1"
                    match = INTERACTION.search(initiation)
                    frozen = vector("increment-committed-response.telex")
                    body = frozen.replace(INTERACTION.search(frozen)[1], match[1])
                    self.send_response(200)
                    self.send_header("Content-Type", MEDIA)
                    self.send_header("Content-Length", str(len(body)))
                else:
                    body = b""
                    if state.queued:
                        self.send_response(503)
                        self.send_header("Content-Length", "0")
                    else:
                        if state.fault != "no-admission":
                            state.queued.append("probe" if b"value=probe\n" in initiation else "café")
                        self.send_response(204)
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)

        self.listener = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        Thread(target=self.listener.serve_forever, args=(0.01,), daemon=True).start()
        return {"port": self.listener.server_port}

    def start(self, fixture):
        service = fixture["service"]
        self.expiry = fixture.get("expiry")
        port = fixture["port"]
        self.peer = peer = socket.create_connection(("127.0.0.1", port), timeout=3)
        body = vector({"read": "read-request.telex", "mutation": "increment-request.telex",
                       "one-way": "one-way-request.telex"}[service])
        if service != "one-way":
            body = body.replace(INTERACTION.search(body)[1], NEW_ID)
        elif self.fault == "optional-id":
            offset = body.index(b"\n\npath=") + 2
            record = INTERACTION.search(vector("read-request.telex"))[0]
            body = body[:offset] + record + body[offset:]
        if self.fault == "wrong-wire" and service == "read":
            body = body.replace(b"value=welcome\n", b"value=other\n")
        if self.fault == "unbounded-line" and service == "read":
            peer.sendall(b"POST /poem HTTP/1.1\r\nX-Padding: " + b"x" * 32_768)
            return {}
        headers = f"POST /poem HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: {MEDIA}\r\n"
        def complete():
            if self.fault == "chunked":
                peer.sendall((headers + "Transfer-Encoding: chunked\r\nExpect: 100-continue\r\n\r\n").encode("ascii"))
                with peer.makefile("rb") as interim:
                    assert interim.readline() == b"HTTP/1.1 100 Continue\r\n"
                    assert interim.readline() == b"\r\n"
                peer.sendall(f"{len(body):x}\r\n".encode("ascii") + body + b"\r\n0\r\n\r\n")
            else:
                peer.sendall((headers + f"Content-Length: {len(body)}\r\n\r\n").encode("ascii") + body)
            wire = bytearray()
            while data := peer.recv(1024):
                wire.extend(data)
            if self.outcome.done():
                if self.fault == "overwrite-timeout":
                    self.outcome = Future()
                    self.outcome.set_result(LOST)
                return
            if not wire:
                if self.fault == "retry":
                    with socket.create_connection(("127.0.0.1", port), timeout=3):
                        pass
                if self.fault == "pipeline":
                    peer.sendall(b"POST /poem HTTP/1.1\r\n")
                outcome = LOST
            elif self.elapsed >= TIMEOUT_MS and self.fault != "accept-at-cutoff":
                outcome = TIMEOUT
            else:
                status, types, reply = parse_response(bytes(wire))
                if status == 204 and (not types or self.fault == "accept-invalid-ack"):
                    outcome = {"kind": "handed-off"}
                elif service == "read" and (reply.count(b"telex.aes=1") == 1 or self.fault == "accept-duplicate"):
                    assert NEW_ID in reply
                    outcome = {"kind": "application", "body": [
                        {"path": "$.value", "kind": "StringLiteral", "value": "café"},
                    ]}
                else:
                    outcome = {"kind": "unknown", "reason": "representation"}
            self.outcome.set_result(outcome)

        self.worker = Thread(target=complete, daemon=True)
        self.worker.start()
        return {}

    def apply(self, operation, fixture):
        if operation == "start":
            return self.start(fixture)
        if operation == "clock":
            self.elapsed = fixture["elapsedMs"]
            if self.elapsed >= TIMEOUT_MS and self.expiry == "enabled":
                self.outcome.set_result(TIMEOUT)
            return {}
        if operation == "listen":
            return self.listen(fixture)
        if operation == "inspect":
            return {"outcome": self.outcome.result() if self.outcome.done() else None,
                    "revision": self.revision, "jobs": self.jobs}
        if operation == "result":
            return {"outcome": self.outcome.result(timeout=3)}
        if operation == "release":
            if self.fault != "discard":
                self.jobs.extend(self.queued)
            return {"jobs": self.jobs}
        if operation == "finish":
            self.worker.join(timeout=3)
            self.peer.close()
            if self.listener is not None:
                self.listener.shutdown()
                self.listener.server_close()
            if self.fault == "bad-reopen" and self.revision is not None:
                self.revision = "0"
            return {"outcome": self.outcome.result(), "revision": self.revision, "jobs": self.jobs}
        raise AssertionError(operation)


def adapter_main():
    control = Control()
    for line in sys.stdin:
        data = json.loads(line)
        assert data["lane"] == "poem"
        fixture = data["fixture"]
        stage = fixture.pop("stageId")
        operation = data["operation"].removeprefix("http-stage-")
        result = control.apply(operation, fixture)
        if control.fault == "wrong-stage":
            stage = "stale"
        print(json.dumps({"ok": True, "errors": [], "warnings": [], "result": {"stageId": stage, **result}}), flush=True)


class StagedHTTPTests(unittest.TestCase):
    def invoke(self, fault="", *extra):
        root = Path(os.getenv("AEONIC_POEM_SPECS_ROOT", Path(run_poem.__file__).resolve().parents[2] / "aeonite-specs"))
        pin = json.loads((run_poem.LANE / run_poem.MANIFEST).read_bytes())["meta"]["specification_revision"]
        available = subprocess.run(["git", "-C", str(root), "cat-file", "-e", pin],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if available.returncode:
            self.skipTest("local aeonite-specs checkout lacks the POEM pin")
        return subprocess.run([
            sys.executable, str(Path(run_poem.__file__)), "--specs-root", str(root),
            "--sut", shlex.join([sys.executable, str(Path(__file__).resolve()), "adapter"]),
            "--transport", "http", "--staged", "--timeout", "3",
            "--env", f"HTTP_STAGE_CONTROL={fault}", *extra,
        ], capture_output=True, text=True, timeout=45)

    def test_staged_receipt_and_wire_controls(self):
        for control in ("", "chunked", "optional-id"):
            with self.subTest(control=control):
                result = self.invoke(control)
                self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
                receipt = json.loads(result.stdout)
                self.assertEqual(receipt["snapshotId"], run_poem.SNAPSHOT)
                self.assertEqual(receipt["coverage"], "http-staged-v1")
                self.assertEqual(receipt["status"], "sut-passed")
                self.assertFalse(receipt["acceptanceQualification"])
                self.assertEqual(len(receipt["cases"]), 13)
                self.assertTrue(all(row["status"] == "pass" for row in receipt["cases"]))

    def test_staged_failure_receipts(self):
        for control, failed_case, status in [
            ("accept-at-cutoff", "read-at-deadline", "mismatch"),
            ("accept-at-cutoff", "one-way-at-deadline", "mismatch"),
            ("overwrite-timeout", "one-way-timer-first", "mismatch"),
            ("accept-duplicate", "duplicate-terminals", "mismatch"),
            ("accept-duplicate", "conflicting-terminals", "mismatch"),
            ("accept-invalid-ack", "invalid-acknowledgement", "mismatch"),
            ("no-commit", "lost-commit", "mismatch"),
            ("bad-reopen", "lost-commit", "mismatch"),
            ("no-admission", "lost-handoff", "mismatch"),
            ("discard", "lost-handoff", "mismatch"),
            ("retry", "lost-commit", "mismatch"),
            ("pipeline", "lost-handoff", "mismatch"),
            ("wrong-stage", "read-before-deadline", "adapter-error"),
            ("unbounded-line", "read-before-deadline", "adapter-error"),
            ("wrong-wire", "read-before-deadline", "mismatch"),
        ]:
            with self.subTest(control=control, case=failed_case):
                result = self.invoke(control)
                self.assertEqual(result.returncode, 1, (result.stdout, result.stderr))
                receipt = json.loads(result.stdout)
                self.assertEqual(receipt["status"], "sut-failed")
                cases = {row["caseId"]: row for row in receipt["cases"]}
                self.assertEqual(cases[f"http/staged-{failed_case}"]["status"], status, result.stdout)

    def test_experimental_snapshot_cannot_run_adapter(self):
        result = self.invoke("", "--snapshot", run_poem.NEXT_SNAPSHOT)
        self.assertEqual(result.returncode, 2)
        self.assertIn(f"--sut requires {run_poem.SNAPSHOT}", result.stderr)


if __name__ == "__main__" and sys.argv[1:] == ["adapter"]:
    adapter_main()
