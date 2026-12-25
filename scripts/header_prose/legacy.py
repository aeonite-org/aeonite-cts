"""Reviewed migration of every selected legacy canonical case, in locked manifest order."""
import hashlib
import json
import re

from matrix import H, MISMATCH, canonical, error, historical
from prose import literal

# The indices below refer only to this exact ordered set, including options and expectations.
DIGEST = "542dd084caa98603a3592073453dbf6327b9f98ef128109cae37009d7b00b57e"
SYNTHETIC = ('aeon:header = {\n  encoding = "utf-8"\n  mode = "transport"\n'
             '  profile = "core"\n  version = "1.0"\n}\n')


def rejection(i, src, code):
    if 141 <= i <= 152:
        path = ["z", "z", "a", "a", "a.b", "a.@.b", "a.@.b", "a.b", "b", "copy",
                "a[0]", "a[0].@.b"][i - 141]
        token = re.search(r'~[^,\n}]+', src)[0]
        return error(src, "reference", code, token, "$." + path)
    if 218 <= i <= 220:
        return error(src, "structure", code, "[", "$.x" if i == 220 else H + ".meta")
    if 29 <= i <= 43:
        token = src[src.index("\\"):-1]
        if i in (40, 43):  # First invalid surrogate, before the following escape.
            token = token[:token.index("\\", 1)]
    elif 166 <= i <= 176:
        token = src.split("<")[-1].split(">")[0].split(", ")[-1]
    elif i == 5:
        return error(src, "syntax", code, ":", start=src.index(":aeon"))
    else:
        token = {4: "{", 21: "div", 44: "\n", 45: "\n"}[i]
    return error(src, "syntax", code, token)


def migrate(i, test):
    fixture, old = test["input"], test["expected"]
    src = fixture["source"].removeprefix(SYNTHETIC)
    src = src.removeprefix("aeon:header={}\n").removeprefix("aeon:header = {\n}\n")
    # Unaffected body subtrees retain their reviewed spelling. Never carry
    # across an old wrapper or infer a field from an implementation default.
    text = old.get("result", {}).get("canonical_text", "")
    body = text.partition("\n}\n")[2].removesuffix("\n")
    head = ""
    if i == 0:
        src = src.replace("aeon:header", ":aeon").replace('mode:number = "strict"', "mode:symbol = |transport|")
        head = text.replace("aeon:header", ":aeon").replace('mode:number = "strict"', "mode:symbol = |transport|")
    elif i == 2:
        src = ': \naeon /# gap #/= {\n  mode:\nsymbol = |strict|\n  encoding:string = "utf-8"\n}\napp:string = "ok"'
        head = ':aeon = {\n  encoding:string = "utf-8"\n  mode:symbol = |strict|\n}'
    elif i == 5:
        src = src.replace("aeon:header", ":aeon").replace('mode:string = "strict"', "mode:symbol = |strict|")
    elif 17 <= i <= 22:
        src = src.replace("aeon:header", ":aeon").replace('mode:string = "strict"', "mode:symbol = |strict|")
        src = src.replace('id="text"', 'id:string="text"').replace('class="dark"', 'class:string="dark"')
        body = body.replace('id = "text"', 'id:string = "text"').replace('class = "dark"', 'class:string = "dark"')
        head = ':aeon = {\n  encoding:string = "utf-8"\n  mode:symbol = |strict|\n}'
    elif src.startswith("aeon:mode"):
        mode = src.split('"')[1]
        src = f":mode = |{mode}|\n" + src.partition("\n")[2]
        head = ":aeon = {\n  mode:symbol = |" + mode + "|\n}"
    elif i in (113, 114, 139, 140, 153):
        # Both previously ordered header dependencies and the historical
        # forward reference now fail isolation, irrespective of position.
        src = re.sub(r'version(.*?)\s*=\s*2\.0', r'version\1 = ^1.0', src.replace("aeon:header", ":aeon"))
        src = src.replace('"transport"', "|transport|")
        name = "version.@.b" if i in (139, 140) else "mode.@.copy"
        token = '~["aeon:version"]' + (".@.z" if name.startswith("version") else "")
        return src, None, error(src, "reference", "MISSING_REFERENCE_TARGET", token, H + "." + name)
    elif i in (115, 116):
        head = ":aeon = {\n  version:kadot = ^1.0\n}"
        src = (src.replace("aeon:version=2.0", ":version=^1.0") if i == 115
               else head + "\n\n" + src.partition("}\n")[2])
    elif i == 215:
        head = ":aeon = {\n  mode:symbol = |transport|\n}"
        src = head + "\n\nx = 0\n"
    elif 216 <= i <= 219:
        head = ":aeon = {\n  meta = [1]\n}"
        src = src.replace("aeon:meta", ":meta").replace("aeon:header", ":aeon")
        if i == 217:
            src = head + "\n\nx = [2]\n"
    # Select the same tagged-node grammar throughout the development target.
    # A named node owns its tag, metadata and direct indexed children.
    if i == 0:
        src, head = (x.replace("n:node = <a(", "<n:node(") for x in (src, head))
    elif i == 3:
        src, body = (x.replace("n = <a(", "<a(") for x in (src, body))
    elif i in (17, 18, 19, 20, 22):
        src, body = (x.replace("content:node = <div(", "<div:node(").replace("page:node = <page(", "<page:node(")
                     for x in (src, body))
    elif i == 24:
        src = '<tag\n@{\n  role = "demo"\n  meta\n  :\n  n\n  =\n  1\n}\n:\nnode\n>'
        body = '<tag@{meta:n = 1, role = "demo"}:node>'
    elif i == 25:
        src = src.replace("\\anonymous-id\\ = <", "\\anonymous-id\\ = 1, <")
        body = body.replace("\\anonymous-id\\ = <", "\\anonymous-id\\ = 1,\n  <")
    elif i in (85, 86, 87, 88, 129, 130):
        src, body = (re.sub(r"a\s*=\s*<tag", "<a", x) for x in (src, body))
    elif i in (131, 132):
        body = "z = 1\n<a@{h = ~z, k = ~z}>"
        src = "z=1\n<a@{k=~z,h=~z}>" if i == 131 else body + "\n"
    elif i == 149:
        # The attribute on <a> is directly addressable. Keep a missing target.
        src = "<a@{z=1}>\nb=~a.@.missing"
    if not old["ok"]:
        return src, None, rejection(i, src, old["errors"][0]["code"])
    if i == 9:
        # A reserved base64 claim needs a complete URL-safe quantum. Keep
        # both URL-only characters and two padding characters in the positive.
        src = src.replace("&abc-_==", "&abc-_w==")
        body = "payload:base64 = &abc-_w=="
    elif i == 26:
        value = "quote:\" apostrophe:' tick:` slash:\\ newline:\n carriage:\n tab:\t backspace:\b formfeed:\f unicode:A braced:😀 pair:😀"
        body = body.split("trimtick = ")[0] + "trimtick = " + literal(value)
    elif i == 56:
        src = src.replace(":trimtick", ":prose")
        body = ("item@{note:prose = >`alpha\\nbeta`}:number = 1\n"
                "one:prose = " + literal(" alpha\nbeta") + "\ntwo:prose = " + literal(" alpha\nbeta"))
    elif i == 57:
        src, body = (v.replace("value =", "value:string =") for v in (src, body))
    elif i == 58:
        src = src.replace(":trimtick", ":prose")
        body = "c:prose = " + literal(" hello\nworld\nhello")
    elif i in (59, 60):
        body = "description:prose = " + literal("first\n second")
    elif i in (85, 86):
        body = "z = 1\n<a(~z, 2)>"
        if i == 86:
            src = body + "\n"
    elif i in (223, 224):
        body = "\n".join(key + " = " + literal("a\nb") for key in ("bare", "crlf", "escaped", "lf"))
        if i == 224:
            src = body + "\n"
    out = "\n\n".join(part for part in (head, body) if part) + "\n"
    if not (head or body) or src.startswith("aeon:") or out.startswith("aeon:"):
        raise ValueError(test["id"])
    return src, out, None


def build():
    tests = list(historical("canonical"))
    if hashlib.sha256(json.dumps(tests, sort_keys=True).encode()).hexdigest() != DIGEST:
        raise ValueError("review legacy canonical inventory before reindexing")
    for i, test in enumerate(tests):
        src, output, failure = migrate(i, test)
        fixture = dict(test["input"], source=src)
        fixture.update(fixture.pop("options", {}))
        name = "legacy-" + test["id"].removeprefix("canonical-")
        canonical(name, fixture, output, failure, "legacy")
        if output and src != output:
            canonical("replay-" + name, dict(fixture, source=output), output, group="legacy")

    invalid = ":mode = |transport|\npayload:base64 = &abc-_=="
    canonical("invalid-base64", dict(source=invalid), group="legacy",
              err=error(invalid, "family", MISMATCH, "&abc-_==", "$.payload"))
    canonical("opaque-encoding", dict(source="payload:encoding = &abc-_=="),
              "payload:encoding = &abc-_==\n", group="legacy")
    canonical("node-attribute", dict(source="<a@{z=1}>\nb=~a.@.z"), "<a@{z = 1}>\nb = ~a.@.z\n", group="legacy")
    for name, source, output in [
        ("empty", "<tag()>\n", "<tag>\n"),
        ("empty-replay", "<tag>\n", "<tag>\n"),
        ("reference", "<z()>\na = ~z\n", "<z>\na = ~z\n"),
    ]:
        canonical("tagged-" + name, dict(source=source), output, group="legacy")
