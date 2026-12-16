import asyncio
import json
import os
import sys
import time
import unittest
from pathlib import Path
from threading import Thread
from unittest.mock import patch

try:
    from websockets.asyncio.server import ServerConnection
    from websockets.sync.client import connect
    from websockets.sync.server import serve
except ModuleNotFoundError as exc:
    if exc.name != "websockets":
        raise
    raise unittest.SkipTest("optional POEM WebSocket transport is not installed") from exc

from poem_adapter import Invocation
from poem_websocket import run_websocket_vectors, scripted_server
import run_poem


CORPUS = run_poem.LANE / "snapshots/0.1/corpus/vectors"
PROTOCOL = "poem.telex.v1"


def vector(name):
    return (CORPUS / name).read_bytes()


def report(result):
    print(json.dumps({"ok": True, "errors": [], "warnings": [], "result": result}), flush=True)


def observation():
    message = json.loads(sys.stdin.readline())
    assert message["operation"] == "ws-observe"
    assert not sys.stdin.read()
    return message["fixture"]["observationId"]


def listener_fixture(fixture, fault):
    service = fixture["service"]
    accepted = False
    effects = {"lookups": [], "jobs": [], "revision": None, "jobsBeforeResume": None}

    def handle(peer):
        nonlocal accepted
        for message in peer:
            if service == "one-way":
                if message == vector("http/one-way-request.telex"):
                    if fault == "missing-id":
                        peer.send(vector("websocket/handoff-accepted.txt").decode("ascii"))
                    continue
                if accepted:
                    assert message == vector("websocket/one-way-request.telex")
                    peer.send(vector("websocket/handoff-full.txt").decode("ascii"))
                else:
                    assert message == vector("websocket/one-way-request.telex").replace(
                        "value=café\n".encode(), b"value=probe\n",
                    )
                    accepted = True
                    peer.send(vector("websocket/handoff-accepted.txt").decode("ascii"))
                    effects["jobs"] = ["café"] if fault == "misattributed-job" else ["probe"]
                    effects["jobsBeforeResume"] = ["probe"] if fault == "early-job" else []
            elif service == "mutation":
                assert message == vector("http/increment-request.telex")
                peer.send(vector("http/increment-committed-response.telex"))
                effects["revision"] = "2" if fault == "revision" else "1"
            else:
                assert message == vector("http/read-request.telex")
                reply = vector("http/read-response.telex")
                peer.send(reply.decode("utf-8") if fault == "listener-kind" else reply)
                effects["lookups"].append("welcome")

    subprotocols = None if fault == "protocol" else [PROTOCOL]
    with serve(handle, "127.0.0.1", 0, compression=None, subprotocols=subprotocols) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            report({"port": server.socket.getsockname()[1]})
            effects["observationId"] = observation()
            if fault == "nonce":
                effects["observationId"] = "older"
            report(effects)
        finally:
            server.shutdown()
            worker.join()


def initiator_fixture(fixture, case_id, fault):
    service = fixture["service"]
    if service == "one-way":
        initiation = vector("websocket/one-way-request.telex")
    elif service == "mutation":
        initiation = vector("http/increment-request.telex")
    else:
        initiation = vector("http/read-request.telex")
    if fault == "initiation-kind":
        initiation = initiation.decode("utf-8")

    lookups = []
    with connect(
        f"ws://127.0.0.1:{fixture['port']}/poem", proxy=None,
        subprotocols=[PROTOCOL], compression=None,
    ) as peer:
        peer.send(initiation)
        if fault == "duplicate-initiation" and service == "mutation":
            peer.send(initiation)
        reply = peer.recv()
        if reply == vector("http/read-request.telex"):
            lookups.append("welcome")
            peer.send(vector("http/read-response.telex"))
            reply = peer.recv()

        if service == "one-way":
            if fault not in ("accept-binary-full", "accept-trailing-lf"):
                while isinstance(reply, bytes) or reply.endswith("\n"):
                    reply = peer.recv()
            elif fault == "accept-binary-full" and isinstance(reply, str) and reply.endswith("\n"):
                reply = peer.recv()
            outcome = {"kind": "handed-off"} if reply == vector("websocket/handoff-accepted.txt").decode() else {
                "kind": "rejected", "reason": "full",
            }
        elif service == "mutation":
            assert reply == vector("http/increment-committed-response.telex")
            outcome = {"kind": "application", "body": [
                {"path": "$.status", "kind": "StringLiteral", "value": "committed"},
                {"path": "$.revision", "kind": "NumberLiteral", "value": "1"},
            ]}
        elif case_id.endswith("protocol-error"):
            assert reply == vector("http/read-invalid-metadata-error.telex")
            outcome = {"kind": "protocol-error", "errorId": "poem.message.invalid-metadata"}
            if fault == "error-id":
                outcome["errorId"] = "unexpected"
            if fault == "extra-terminal":
                peer.send(vector("http/read-response.telex"))
        else:
            assert reply == vector("http/read-response.telex")
            outcome = {"kind": "application", "body": [
                {"path": "$.value", "kind": "StringLiteral", "value": "café"},
            ]}
        report({"observationId": observation(), "lookups": lookups, "outcome": outcome})


class WebSocketAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest, corpus = run_poem.load_snapshot(run_poem.LANE, run_poem.SNAPSHOT)
        cls.assets = run_poem.verify_corpus(corpus, manifest["assets"])

    def run_vectors(self, fault=""):
        invocation = Invocation(
            [sys.executable, str(Path(__file__).resolve())], None, dict(os.environ, POEM_WS_TEST_FAULT=fault), 5,
        )
        return {result["caseId"]: result for result in run_websocket_vectors(self.assets, invocation)}

    def test_live_wire_and_adapter_controls_pass_all_eight_cases(self):
        results = self.run_vectors()
        self.assertEqual(len(results), 8)
        self.assertEqual([row for row in results.values() if row["status"] != "pass"], [])

    def test_wrong_opcodes_and_effects_fail_the_case(self):
        for fault, suffix in (
            ("listener-kind", "listener-read"),
            ("initiation-kind", "initiator-duplex-read"),
            ("revision", "listener-mutation"),
            ("early-job", "listener-one-way"),
            ("misattributed-job", "listener-one-way"),
            ("missing-id", "listener-one-way"),
            ("duplicate-initiation", "initiator-commit"),
            ("extra-terminal", "initiator-protocol-error"),
            ("error-id", "initiator-protocol-error"),
            ("accept-trailing-lf", "initiator-handoff-accepted"),
            ("accept-binary-full", "initiator-handoff-accepted"),
        ):
            with self.subTest(fault=fault):
                self.assertEqual(self.run_vectors(fault)["websocket/" + suffix]["status"], "mismatch")

    def test_wrong_upgrade_and_stale_observation_fail(self):
        self.assertEqual(self.run_vectors("protocol")["websocket/listener-read"]["status"], "mismatch")
        self.assertEqual(self.run_vectors("nonce")["websocket/listener-read"]["status"], "adapter-error")


class ScriptedServerTests(unittest.IsolatedAsyncioTestCase):
    async def test_teardown_closes_incomplete_upgrade(self):
        accepted = asyncio.Event()
        connection_made = ServerConnection.connection_made

        def record_accept(peer, transport):
            connection_made(peer, transport)
            accepted.set()

        with patch.object(ServerConnection, "connection_made", record_accept):
            async with asyncio.timeout(2):
                async with scripted_server(time.monotonic() + 10) as (port, _):
                    reader, writer = await asyncio.open_connection("127.0.0.1", port)
                    self.addCleanup(writer.close)
                    await accepted.wait()
                self.assertEqual(await reader.read(), b"")
                writer.close()
                await writer.wait_closed()


if __name__ == "__main__":
    request = json.loads(sys.stdin.readline())
    fault = os.environ["POEM_WS_TEST_FAULT"]
    if request["operation"] == "ws-listen":
        listener_fixture(request["fixture"], fault)
    else:
        assert request["operation"] == "ws-connect"
        initiator_fixture(request["fixture"], request["case_id"], fault)
