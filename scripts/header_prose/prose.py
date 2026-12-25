"""Cross-check the decoded roadmap vectors and expand them into independent operations."""
import hashlib
import json
import os

from matrix import (HERE, NUM, PROSE, STR, add, canonical, diagnostic, inspect, project,
                    row, validate)


def normalize(value):
    lines = value.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    used = [i for i, line in enumerate(lines) if line.strip(" \t")]
    if not used:
        return ""
    widths = [len(lines[i]) - len(lines[i].lstrip(" \t")) for i in used]
    common = os.path.commonprefix([lines[i][:w] for i, w in zip(used, widths)])
    return "\n".join(line[len(common):] if line.strip(" \t") else ""
                     for line in lines[used[0]:used[-1] + 1])


def escape(text):
    short = {"\\": "\\\\", "`": "\\`", "\t": "\\t", "\n": "\\n", "\r": "\\r"}
    return "".join(short.get(c, f"\\u{ord(c):04x}" if ord(c) < 32 else c) for c in text)


def literal(value, indent=""):
    if "\n" in value and indent is not None:
        lines = [indent + "  " + escape(line) for line in value.split("\n")]
        return ">`\n" + "\n".join(lines) + "\n" + indent + "`"
    return ">`" + escape(value) + "`"


def seeds():
    raw = (HERE / "fixtures.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "baa233329dcff1913fdf41fc77986b1be8cd0e5080144642186849cc48383794":
        raise ValueError("roadmap seed digest")
    for item in json.loads(raw):
        yield item["id"], item["input"], item["expected"]
    for code in range(32):
        text = f"A{chr(code)}B\nC"
        yield f"c0-{code:02x}", text, "A\nB\nC" if code == 13 else text


def build():
    for key, text, value in seeds():
        if normalize(text) != value or normalize(value) != value:
            raise ValueError(key)
        name = "seed-" + key
        record = row("$.p", PROSE, value)
        source = "p=>`" + escape(text) + "`"
        output = "p = " + literal(value) + "\n"
        inspect(name, source, [(record, source, source[2:])], group="vectors")
        project(name, dict(source=source), [record], "vectors")
        # Reparse independently of byte replay to detect a stable but lossy renderer.
        add("aes", "vectors", name + "-reparse", "project-document",
            dict(source=output), dict(events=[record]))
        for suffix, decoded in (("construct", text), ("idempotent", value)):
            add("aes", "vectors", name + "-" + suffix, "construct-prose",
                dict(text=decoded), dict(events=[record]))
        add("aes", "vectors", name + "-convert", "convert-prose",
            dict(events=[row("$.p", STR, text)]), dict(events=[record]))
        validate(name + "-fixed", [record], group="vectors")
        if text != value:
            bad = [dict(record, value=text)]
            failure = diagnostic("aes", "AES_INVALID_VALUE", "$.p")
            validate(name + "-invalid", bad, failure, group="vectors")
            canonical(name + "-invalid", dict(events=bad), err=failure, group="vectors")
        canonical(name, dict(source=source), output, group="vectors")
        canonical(name + "-records", dict(events=[record]), output, group="vectors")
        canonical(name + "-replay", dict(source=output), output, group="vectors")
        inline = "x@{p = " + literal(value, None) + "} = 1\n"
        canonical(name + "-inline", dict(source="x@{" + source + "}=1"), inline, group="vectors")
        canonical(name + "-inline-replay", dict(source=inline), inline, group="vectors")
        add("aes", "vectors", name + "-inline-reparse", "project-document",
            dict(source=inline), dict(events=[row("$.x", NUM, "1"), row("$.x.@.p", PROSE, value)]))
