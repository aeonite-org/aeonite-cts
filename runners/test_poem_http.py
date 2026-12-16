import json
import os
import socket
import sys
import unittest
from pathlib import Path

from poem_http import Invocation, parse_response, run_http_vectors


MEDIA_TYPE = "application/vnd.aeon.poem-experiment+telex"


def fixture_adapter():
    """Independent wire and process controls for testing the harness itself."""
    faults = set(os.environ["POEM_TEST_FAULTS"].split(","))

    def output(result):
        print(json.dumps({"ok": True, "errors": [], "warnings": [], "result": result}), flush=True)

    request = json.loads(sys.stdin.readline())
    assert request["lane"] == "poem"
    if request["operation"] == "decode":
        encoded = {"decode/sample.bin": "zf8=", "decode/response.telex": "Y2Fmw6kK"}
        assert request["fixture"] == {"bytes": encoded[request["case_id"]]}
        assert not sys.stdin.read()
        reason = "metadata" if "decoder" in faults else "representation"
        output({"rejection": {"reason": reason}})
    else:
        assert request["operation"] == "listen"
        assert request["fixture"] == {"listener": "read", "discloseProtocolErrors": True}
        with socket.create_server(("127.0.0.1", 0)) as listener:
            output({"port": listener.getsockname()[1]})
            effects = {"jobs": [], "lookups": ["welcome"], "revision": None, "jobsBeforeResume": None}
            if "early-effects" in faults:
                output(effects)
            with listener.accept()[0] as peer, peer.makefile("rb") as wire:
                assert wire.readline() == b"POST /poem HTTP/1.1\r\n"
                headers = {}
                while (line := wire.readline()) != b"\r\n":
                    key, value = line.decode("ascii").split(":", 1)
                    headers[key.lower()] = value.strip()
                assert headers["content-type"] == MEDIA_TYPE
                assert headers["connection"] == "close"
                assert wire.read(int(headers["content-length"])) == b"\xcd\xff"
                status = "201" if "status" in faults else "200"
                media_type = "text/plain" if "media-type" in faults else MEDIA_TYPE.upper()
                body = b"wrong" if "body" in faults else b"caf\xc3\xa9\n"
                peer.sendall(
                    f"HTTP/1.1 {status} Test\r\nContent-Type: {media_type}\r\n"
                    f"Content-Length: {len(body)}\r\n\r\n".encode() + body
                )
        next_line = sys.stdin.readline()
        if next_line:
            observe = json.loads(next_line)
            assert observe["operation"] == "observe" and observe["fixture"]["status"] == 200
            assert not sys.stdin.read()
            effects["observationId"] = observe["fixture"]["observationId"]
            for key in effects.keys() & faults:
                effects[key] = ["unexpected"]
            if "early-effects" not in faults:
                output(effects)
    if "extra-stdout" in faults:
        print("extra")
    if "exit" in faults:
        sys.exit(2)


class WireTests(unittest.TestCase):
    def test_informational_then_chunked_terminal(self):
        wire = (
            b"HTTP/1.1 100 Continue\r\n\r\nHTTP/1.1 103 Early Hints\r\n\r\n"
            b"HTTP/1.1 200 OK\r\nContent-Type: \tX/Y \t\r\nTransfer-Encoding: chunked\r\n\r\n"
            b'2 ; flag = "yes; ok"\r\nab\r\n1\r\nc\r\n0\r\n\r\n'
        )
        self.assertEqual(parse_response(wire), (200, [b"x/y"], b"abc"))

    def test_bodyless_and_eof_framing(self):
        self.assertEqual(parse_response(b"HTTP/1.1 204 No Content\r\n\r\n"), (204, [], b""))
        self.assertEqual(parse_response(b"HTTP/1.1 400 Bad Request\r\n\r\n"), (400, [], b""))

    def test_incomplete_or_extra_bytes_are_rejected(self):
        for framing in (
            b"Content-Length: 3\r\n\r\nab",
            b"Content-Length: 1\r\n\r\nab",
            b"Transfer-Encoding: chunked\r\n\r\n1\r\na\r\n0\r\n",
            b"Transfer-Encoding: chunked\r\n\r\n1\r\naXX0\r\n\r\n",
            b"Transfer-Encoding: chunked\r\n\r\n1;\r\na\r\n0\r\n\r\n",
            b"Transfer-Encoding: chunked\r\n\r\n0\r\n\r\nextra",
            b"Transfer-Encoding: chunked\r\nContent-Length: 0\r\n\r\n0\r\n\r\n",
            b"Content-Encoding: identity\r\n\r\n",
            b"X-Note: \tbrief\x0b\r\n\r\n",
        ):
            with self.subTest(framing=framing), self.assertRaises(ValueError):
                parse_response(b"HTTP/1.1 200 OK\r\n" + framing)
        for response in (
            b"HTTP/1.1 204 No Content\r\nContent-Length: 0\r\n\r\n",
            b"HTTP/1.0 204 No Content\r\n\r\n",
            b"HTTP/1.1 101 Switching Protocols\r\n\r\n",
        ):
            with self.subTest(response=response), self.assertRaises(ValueError):
                parse_response(response)


class AdapterTests(unittest.TestCase):
    def cases(self, faults="", command=None, timeout=5):
        manifest = {
            "binding": {"method": "POST", "path": "/poem", "httpVersion": "1.1", "mediaType": MEDIA_TYPE},
            "files": {
                name: {"decoder": {"rejection": {"reason": "representation"}}}
                for name in ("sample.bin", "response.telex")
            },
            "cases": [{
                "id": "test", "listener": "read", "discloseProtocolErrors": True, "request": "sample.bin",
                "effects": {"jobs": [], "lookups": ["welcome"], "revision": None},
                "response": {"status": 200, "contentType": MEDIA_TYPE, "body": "response.telex"},
            }],
        }
        prefix = "vectors/http/"
        assets = {
            prefix + "manifest.json": json.dumps(manifest).encode(),
            prefix + "sample.bin": b"\xcd\xff",
            prefix + "response.telex": b"caf\xc3\xa9\n",
        }
        invocation = Invocation(
            command or [sys.executable, str(Path(__file__).resolve()), "adapter"],
            None, dict(os.environ, POEM_TEST_FAULTS=faults), timeout,
        )
        return run_http_vectors(assets, invocation)

    def test_correct_observations_pass(self):
        self.assertEqual([row["status"] for row in self.cases()], ["pass"] * 3)

    def test_wrong_normative_fields_fail_their_case(self):
        self.assertEqual(self.cases("decoder")[0]["status"], "mismatch")
        for fault in ("status", "media-type", "body", "jobs", "lookups", "revision", "jobsBeforeResume"):
            with self.subTest(fault=fault):
                self.assertEqual(self.cases(fault)[-1]["status"], "mismatch")

    def test_extra_stdout_and_failed_exit_are_adapter_errors(self):
        for fault in ("extra-stdout", "exit"):
            with self.subTest(fault=fault):
                self.assertEqual([row["status"] for row in self.cases(fault)], ["adapter-error"] * 3)

    def test_preannounced_effects_cannot_satisfy_observe(self):
        self.assertEqual(self.cases("early-effects")[-1]["status"], "adapter-error")

    def test_deadline_kills_stalled_adapter(self):
        rows = self.cases(command=[sys.executable, "-c", "import time; time.sleep(30)"], timeout=0.2)
        self.assertEqual([row["status"] for row in rows], ["adapter-error"] * 3)
        self.assertTrue(all("deadline" in row["detail"] for row in rows))

    def test_overlong_unterminated_stdout_is_bounded(self):
        rows = self.cases(command=[sys.executable, "-c", "import sys; sys.stdout.write('x' * 40000)"])
        self.assertEqual([row["status"] for row in rows], ["adapter-error"] * 3)
        self.assertTrue(all("byte limit" in row["detail"] for row in rows))


if __name__ == "__main__":
    fixture_adapter()
