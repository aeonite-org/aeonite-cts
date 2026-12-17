"""Runnable adapter example for the single-read HTTP vector in snapshot 0.1."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

MEDIA_TYPE = "application/vnd.aeon.poem-experiment+telex"
READ_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
HEADER = '$.["aeon:poem"]'
LOOKUP = {"welcome": "café"}


def document(role: str, interaction: str, field: str, value: str) -> bytes:
    records = [
        ("header", f"{HEADER}.protocol", "poem.v1"),
        ("header", f"{HEADER}.policy", "poem.single.v1"),
        ("header", f"{HEADER}.role", role),
        ("header", f"{HEADER}.interaction", interaction),
        ("path", field, value),
    ]
    preamble = "telex.aes=1\nprofile=aes.complete.v1\nprojection=aeon.document.v1\n"
    root = f"header={HEADER}\nkind=ObjectNode\n"
    body = [f"{plane}={path}\nkind=StringLiteral\nvalue={text}\n" for plane, path, text in records]
    return "\n".join([preamble, root, *body]).encode("utf-8")


def decode_read(payload: bytes) -> tuple[str, str]:
    # Reconstruct the supported canonical form so duplicate, extra or misplaced
    # records cannot be mistaken for this example's read.
    text = payload.decode("utf-8")
    interaction = text.split(f"header={HEADER}.interaction\nkind=StringLiteral\nvalue=", 1)
    if len(interaction) != 2:
        raise ValueError("read requires an interaction ID")
    identifier = interaction[1].partition("\n")[0]
    if not READ_ID.fullmatch(identifier) or payload != document("initiation", identifier, "$.key", "welcome"):
        raise ValueError("unsupported read")
    return identifier, "welcome"


def adapter() -> None:
    lookups = []

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def reply(self, status: int, body: bytes = b"") -> None:
            self.close_connection = True
            self.send_response(status)
            self.send_header("Connection", "close")
            self.send_header("Content-Length", str(len(body)))
            if status == 200:
                self.send_header("Content-Type", MEDIA_TYPE)
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            if self.request_version != "HTTP/1.1":
                self.reply(505)
                return
            if self.path != "/poem":
                self.reply(404)
                return
            types = self.headers.get_all("Content-Type", [])
            if [value.lower() for value in types] != [MEDIA_TYPE] or "Content-Encoding" in self.headers:
                self.reply(415)
                return
            lengths = self.headers.get_all("Content-Length", [])
            if ("Transfer-Encoding" in self.headers or len(lengths) != 1
                    or not re.fullmatch(r"[0-9]{1,5}", lengths[0]) or int(lengths[0]) > 16384):
                self.reply(400)
                return
            length = int(lengths[0])
            payload = self.rfile.read(length)
            if len(payload) != length:
                self.reply(400)
                return
            try:
                identifier, key = decode_read(payload)
            except ValueError:
                self.reply(400)
                return
            lookups.append(key)
            self.reply(200, document("application-response", identifier, "$.value", LOOKUP[key]))

    def emit(result: dict) -> None:
        print(json.dumps({"ok": True, "errors": [], "warnings": [], "result": result}), flush=True)

    request = json.loads(sys.stdin.readline())
    if request["lane"] != "poem" or request["operation"] != "listen" or request["fixture"]["listener"] != "read":
        raise ValueError("expected a POEM read listener request")
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        emit({"port": server.server_port})
        server.handle_request()
    observe = json.loads(sys.stdin.readline())
    if observe["operation"] != "observe":
        raise ValueError("expected a POEM observation request")
    emit({"observationId": observe["fixture"]["observationId"], "lookups": lookups,
          "jobs": [], "revision": None, "jobsBeforeResume": None})


def demonstrate(specs_root: Path) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "runners"))
    from poem_adapter import Invocation, run_cases
    from poem_http import http_case
    from run_poem import LANE, SNAPSHOT, load_snapshot, verify_corpus, verify_specification

    snapshot, directory = load_snapshot(LANE, SNAPSHOT)
    verify_specification(specs_root, snapshot["meta"]["specification_revision"], snapshot["specification"])
    assets = verify_corpus(directory, snapshot["assets"])
    prefix = "vectors/http/"
    manifest = json.loads(assets[prefix + "manifest.json"])
    case = next(entry for entry in manifest["cases"] if entry["id"] == "single-read")
    files = {name: assets[prefix + name] for name in (case["request"], case["response"]["body"])}
    invocation = Invocation([sys.executable, str(Path(__file__).resolve()), "--adapter"], None, os.environ.copy(), 10)
    results = run_cases(invocation, [("http/single-read", http_case, (case, manifest["binding"], files))])
    print(json.dumps({"snapshotId": SNAPSHOT, "cases": results, "acceptanceQualification": False}))
    return 0 if results[0]["status"] == "pass" else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--adapter"]:
        adapter()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--specs-root", required=True, type=Path)
        raise SystemExit(demonstrate(parser.parse_args().specs_root))
