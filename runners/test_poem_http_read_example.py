import os
import socket
import sys
import unittest
from pathlib import Path

from poem_adapter import Invocation, remaining
from poem_http import MAX_WIRE_BYTES, parse_response
from run_poem import LANE

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/poem/http_read.py"
VECTORS = LANE / "snapshots/0.1/corpus/vectors/http"
ORIGINAL_ID = b"574f9552-ccce-4611-a742-5adaed4acb9f"
OTHER_ID = b"a7d96b07-c60a-495d-95da-c60589e7b54d"
MEDIA = b"application/vnd.aeon.poem-experiment+telex"


class PoemReadExampleTests(unittest.TestCase):
    def exchange(self, *, missing_byte=False, version="1.1"):
        body = (VECTORS / "read-request.telex").read_bytes().replace(ORIGINAL_ID, OTHER_ID)
        length = len(body) + int(missing_byte)
        request = (
            f"POST /poem HTTP/{version}\r\nHost: 127.0.0.1\r\nContent-Type: ".encode("ascii") + MEDIA
            + f"\r\nContent-Length: {length}\r\nConnection: close\r\n\r\n".encode("ascii") + body
        )
        invocation = Invocation([sys.executable, str(EXAMPLE), "--adapter"], None, os.environ.copy(), 5)
        with invocation.start("http/single-read") as adapter:
            adapter.send("listen", {"listener": "read"})
            port = adapter.receive()["port"]
            with socket.create_connection(("127.0.0.1", port), timeout=remaining(adapter.deadline)) as peer:
                peer.sendall(request)
                peer.shutdown(socket.SHUT_WR)
                with peer.makefile("rb") as stream:
                    status, content_type, reply = parse_response(stream.read(MAX_WIRE_BYTES + 1))
            adapter.send("observe", {"status": status, "observationId": "observation"})
            adapter.close_input()
            observation = adapter.receive()
            adapter.finish()
        return status, content_type, reply, observation

    def test_correlates_and_observes_the_actual_lookup(self):
        status, content_type, reply, observation = self.exchange()
        self.assertEqual(status, 200)
        self.assertEqual(content_type, [MEDIA])
        self.assertEqual(reply, (VECTORS / "read-response.telex").read_bytes().replace(ORIGINAL_ID, OTHER_ID))
        self.assertEqual(observation, {
            "observationId": "observation", "lookups": ["welcome"], "jobs": [],
            "revision": None, "jobsBeforeResume": None,
        })

    def test_truncated_framing_never_reaches_the_lookup(self):
        status, content_type, reply, observation = self.exchange(missing_byte=True)
        self.assertEqual((status, content_type, reply), (400, [], b""))
        self.assertEqual(observation["lookups"], [])

    def test_wrong_http_version_never_reaches_the_lookup(self):
        status, content_type, reply, observation = self.exchange(version="1.0")
        self.assertEqual((status, content_type, reply), (505, [], b""))
        self.assertEqual(observation["lookups"], [])
