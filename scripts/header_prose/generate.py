"""Regenerate or check only the opt-in C2 artifacts. Never invoke an adapter."""
import argparse
import hashlib
import json

import headers
import legacy
import prose
from matrix import ROOT, SUITES


def artifacts():
    SUITES.clear()
    headers.build()
    prose.build()
    legacy.build()
    for lane, groups in [
        ("core", ["roots", "modes", "references", "transport", "vectors"]),
        ("annotations", ["attachments"]),
        ("aes", ["planes", "vectors"]),
        ("canonical", ["layout", "vectors", "legacy"]),
    ]:
        base = ROOT / "cts" / lane / "v1"
        stem = lane + "-header-prose"
        manifest = base / (stem + "-cts.v1.next.json")
        # Keep the C1 smoke suite and its reviewed pin.
        doc = json.loads(manifest.read_bytes())
        doc["suites"] = doc["suites"][:1]
        total = len(json.loads((base / doc["suites"][0]["file"]).read_bytes())["tests"])
        for group in groups:
            name = stem + "-" + group
            tests = SUITES[lane, group]
            total += len(tests)
            # One case per line keeps a changed oracle local in diffs.
            lines = ",\n".join("    " + json.dumps(t, ensure_ascii=True) for t in tests)
            data = ('{\n  "id": "' + name + '",\n  "tests": [\n' + lines + '\n  ]\n}\n').encode()
            file = "suites/" + name + ".json"
            yield base / file, data
            doc["suites"].append(dict(id=name, file=file,
                                      content_sha256=hashlib.sha256(data).hexdigest(), exclude_tests=[]))
        doc["meta"].update(snapshot_id=stem + "-next-cts-v1-snapshot-0.2", test_count=total)
        yield manifest, (json.dumps(doc, indent=2) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace generated C2 suites and manifest references")
    args = parser.parse_args()
    for path, data in artifacts():
        if args.write:
            path.write_bytes(data)
        elif not path.exists() or path.read_bytes() != data:
            raise SystemExit("Stale generated fixture: " + str(path.relative_to(ROOT)))
