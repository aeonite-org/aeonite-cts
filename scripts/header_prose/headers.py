"""Authored Core decisions and cross-lane document examples."""
from matrix import (H, MISMATCH, NUM, PROSE, SEP, STR, SYM, UNTYPED, add, annotations,
                    canonical, core, diagnostic, error, historical, inspect, project, row,
                    span, validate)


def joint():
    for name, profile, summary, typed in (
        ("escaped", ':profile = "core"', r":summary = >`  First\n    Second`", True),
        ("physical", ':profile = "core"', ":summary = >`\n  First\n    Second\n`", True),
        ("typed", 'profile:string = "core"', r"summary = >`First\n  Second`", True),
        ("untyped", 'profile = "core"', r"summary = >`First\n  Second`", False),
    ):
        source = profile + "\n" + summary
        if not profile.startswith(":"):
            source = ":aeon = {\n" + source + "\n}"
        source += "\nn=^1"
        rows = [row(H + ".profile", STR, "core", "string" if typed else None),
                row(H + ".summary", PROSE, "First\n  Second"), row("$.n", SEP, "1")]
        out = (':aeon = {\n  profile' + (':string' if typed else '') + ' = "core"\n'
               '  summary = >`\n    First\n      Second\n  `\n}\n\nn = ^1\n')
        key = "joint-" + name
        annotations(key, source)
        if name != "escaped":  # C1 already exercises this exact input.
            inspect(key, source, [(rows[0], profile, '"core"'), (rows[1], summary, summary.split(" = ")[1]),
                                  (rows[2], "n=^1", "^1")])
            project(key, dict(source=source), rows)
            canonical(key, dict(source=source), out)
        if name == "untyped":
            canonical(key + "-records", dict(events=rows), out)
            project(key + "-replay", dict(source=out), rows)
        if name == "typed":
            project(key + "-replay", dict(source=out), rows)
    bad = ':aeon = {profile = >`core`, summary = >`First\\n  Second`}\nn=^1'
    failure = error(bad, "family", MISMATCH, ">`core`", H + ".profile")
    core("joint-prose", bad, failure)
    project("joint-prose", dict(source=bad), [], err=failure)
    canonical("joint-prose", dict(source=bad), err=failure)
    records = [row(H + ".profile", PROSE, "core"), *rows[1:]]
    validate("joint-prose-generic", records)
    canonical("joint-prose-records", dict(events=records),
              err=diagnostic("family", MISMATCH, H + ".profile"))


def roots():
    for name, source, token, start in [
        ("object-colon", "x = { :n = 3 }", ":", 0),
        ("after-node", "<n>\n:m = 2", ":", 0),
        ("missing-separator", ":n=3 m=2", "m", 0),
        ("empty-wrapper", ":aeon = {}", "}", 0),
        ("comment-wrapper", ":aeon = {/* empty */}", "}", 0),
        ("scalar-wrapper", ":aeon=1", "1", 0),
        ("typed-wrapper", ":aeon:object={n=3}", ":", 1),
        ("identity-wrapper", ":aeon\\id\\={n=3}", "\\", 0),
        ("attribute-wrapper", ':aeon@{lang="en"}={n=3}', "@", 0),
    ]:
        core(name, source, error(source, "syntax", "SYNTAX_ERROR", token, start=start))
    for name, source in [("mixed", ":n=3, :aeon={x=1}"), ("reverse", ":aeon={x=1}, :n=3"),
                         ("repeated", ":aeon={n=1}\n:aeon={m=2}")]:
        err = error(source, "structure", "HEADER_CONFLICT", ":", start=1)
        core(name, source, err)
        project(name, dict(source=source), [], err=err)
        canonical(name, dict(source=source), err=err)
    for name, source, token, path in [
        ("tag-key", ":<n>, :n = 3", "n", ".n"),
        ("key-tag", ':n = 3, :<"n">', '"n"', ".n"),
        ("decoded", r':n=1, :"\u006e"=2', r'"\u006e"', ".n"),
        ("literal-word", ':yes="one", :yes="two"', "yes", ".yes"),
        ("expanded-tag", ":aeon={<n>, <n>}", "n", ".n"),
    ]:
        failure = error(source, "structure", "DUPLICATE_KEY", token, H + path, source.rindex(token))
        core("duplicate-" + name, source, failure)
        project("duplicate-" + name, dict(source=source), [], err=failure)
    source = ":n\\one\\=1\nn\\one\\=2"
    core("identity-collision", source, error(source, "structure", "DUPLICATE_STRUCTURAL_IDENTITY",
                                            "\\one\\", "$.n", 9))
    for name, source, rows, output in [
        ("anonymous", ":n = [ :n = 3 ]", [row(H + ".n", "ListNode"), row(H + ".n[0]", NUM, "3", "n")],
         ":aeon = {\n  n = [:n = 3]\n}\n"),
        ("quoted", ':"aeon" = "Example"', [row(H + ".aeon", STR, "Example")],
         ':aeon = {\n  aeon = "Example"\n}\n'),
        ("same-name", ":n\\one\\=1\nn\\two\\=2",
         [row(H + ".n", NUM, "1", identity="one"), row("$.n", NUM, "2", identity="two")],
         ":aeon = {\n  n\\one\\ = 1\n}\n\nn\\two\\ = 2\n"),
        ("legacy-payload", 'aeon:mode = "strict"\nname = "Example"',
         [row("$.aeon", STR, "strict", "mode"), row("$.name", STR, "Example")],
         'aeon:mode = "strict"\nname = "Example"\n'),
        ("prefix", ':"aeon:mode"=1\n"aeon:mode"=2',
         [row(H + '.["aeon:mode"]', NUM, "1"), row('$.["aeon:mode"]', NUM, "2")],
         ':aeon = {\n  "aeon:mode" = 1\n}\n\n"aeon:mode" = 2\n'),
        ("empty-member", ':""=1', [row(H + '.[""]', NUM, "1")], ':aeon = {\n  "" = 1\n}\n'),
        ("shorthand-node", ':<extra>', [row(H + ".extra", "NodeLiteral", tag="extra")],
         ':aeon = {\n  <extra>\n}\n'),
        ("node-prefix", ':<"aeon:extra">', [row(H + '.["aeon:extra"]', "NodeLiteral", tag="aeon:extra")],
         ':aeon = {\n  <"aeon:extra">\n}\n'),
        ("list-fields", ':mode=|transport|\n:conventions=["one","two"]\na=1',
         [row(H + ".mode", SYM, "transport", "symbol"), row(H + ".conventions", "ListNode"),
          row(H + ".conventions[0]", STR, "one"), row(H + ".conventions[1]", STR, "two"), row("$.a", NUM, "1")],
         ':aeon = {\n  conventions = ["one", "two"]\n  mode:symbol = |transport|\n}\n\na = 1\n'),
        ("empty", "", [], ""),
        ("header-only", ":n=3", [row(H + ".n", NUM, "3")], ":aeon = {\n  n = 3\n}\n"),
        ("body-only", "n=3", [row("$.n", NUM, "3")], "n = 3\n"),
    ]:
        core(name, source)
        project(name, dict(source=source), rows)
        if source:
            canonical(name, dict(source=source), output)
        canonical(name + "-records", dict(events=rows), output)
        if name == "list-fields":
            project("expanded-list", dict(source=':aeon={mode:symbol=|transport|, conventions=["one","two"]}\na=1'), rows)
    for key, header in [("short", ":poem={section={title=1}}"),
                        ("expanded", ":aeon={poem={section={title=1}}}")]:
        src = header + '\n"aeon:poem"={section={title=2}}\naeon={poem=3}'
        core("collision-" + key, src)
        project("collision-" + key, dict(source=src),
                [row(H + ".poem", "ObjectNode"), row(H + ".poem.section", "ObjectNode"),
                 row(H + ".poem.section.title", NUM, "1"), row('$.["aeon:poem"]', "ObjectNode"),
                 row('$.["aeon:poem"].section', "ObjectNode"), row('$.["aeon:poem"].section.title', NUM, "2"),
                 row("$.aeon", "ObjectNode"), row("$.aeon.poem", NUM, "3")])
    core("legacy-object", ':version=^1.0\nobj={aeon:yes="nested"}\naeon:yes="late"')
    late = "app=1\n:aeon={mode:symbol=|strict|}"
    failure = error(late, "syntax", "SYNTAX_ERROR", ":")
    core("late-wrapper", late, failure)
    project("late-wrapper", dict(source=late), [], err=failure)
    core("wrapper-trivia", ': \naeon /# gap #/= {mode:\nsymbol = |strict|}\napp:string="ok"')
    node = ':<"a.b"@{p=>`  A`}(>`  B`)>'
    nodes = [row(H + '.["a.b"]', "NodeLiteral", tag="a.b"),
             row(H + '.["a.b"].@.p', PROSE, "A"), row(H + '.["a.b"][0]', PROSE, "B")]
    project("node-metadata", dict(source=node), nodes)
    output = ':aeon = {\n  <"a.b"@{p = >`A`}(>`B`)>\n}\n'
    canonical("node-metadata", dict(source=node), output)
    canonical("node-metadata-records", dict(events=nodes), output)
    core("reserved-tag", ":<aeon>")
    core("head-layout", ": /* gap */\n n=3 /*\n*/ :m=4\nx=1")
    core("nested-standard", ':meta = {mode="free", profile=1, version=2}')
    words = ("yes", "no", "on", "off", "true", "false")
    source = ", ".join(f":{key}={i}" for i, key in enumerate(words))
    core("literal-words", source)
    project("literal-words", dict(source=source), [row(H + "." + key, NUM, str(i)) for i, key in enumerate(words)])
    for form, template in [("short", ":meta={}"), ("expanded", ":aeon={{meta={}}}"),
                           ("body", "meta={}"), ("quoted-body", '"aeon:meta"={}')]:
        for key, value, limit, valid in [("zero", "0", 0, True), ("one", "[1]", 1, True),
                                         ("over", "[1]", 0, False)]:
            src = template.format(value)
            path = {"body": "$.meta", "quoted-body": '$.["aeon:meta"]'}.get(form, H + ".meta")
            err = None if valid else error(src, "structure", "NESTING_DEPTH_EXCEEDED", "[", path)
            core("depth-" + form + "-" + key, src, err, max_value_nesting_depth=limit)


def modes():
    # Late declaration. Cross all declared and externally selected policies.
    for decl in (None, "transport", "strict", "custom"):
        for mode in (None, "transport", "strict", "custom"):
            name = (decl or "absent") + "-" + (mode or "default")
            source = ':profile = "core"'
            fields = [(row(H + ".profile", STR, "core", "string"), source, '"core"')]
            if decl:
                binding = f":mode = |{decl}|"
                fields.append((row(H + ".mode", SYM, decl, "symbol"), binding, f"|{decl}|"))
                source += "\n" + binding
            source += "\nx:number=1"
            fields.append((row("$.x", NUM, "1", "number"), "x:number=1", "1"))
            inspect("mode-" + name, source, fields, group="modes", mode=mode, decl=decl)
    for decl in ("strict", "custom"):
        source = f":mode = |{decl}|, x = 1"
        failed = error(source, "claim", UNTYPED, "x = 1", "$.x")
        fixture = dict(source=source, mode="transport")
        add("core", "modes", "gate-" + decl, "aeos-gate", fixture, err=failed)
        core("declared-" + decl + "-missing", source, dict(failed, stage="presence"), "modes")
        if decl == "custom":
            inspect("failed-custom", source, [(row(H + ".mode", SYM, decl, "symbol"), ":mode = |custom|", "|custom|"),
                                              (row("$.x", NUM, "1"), "x = 1", "1")],
                    group="modes", mode="transport", decl=decl, claim_error=failed)
            canonical("claim-custom", fixture, err=failed)
        source = ":mode = |transport|, x = 1"
        core("override-" + decl, source, error(source, "presence", UNTYPED, "x = 1", "$.x"),
             "modes", mode=decl)
        binding = "mode = |" + decl + "|"
        source = ":aeon = {" + binding + "}"
        core("omitted-" + decl, source, error(source, "presence", UNTYPED, binding, H + ".mode"), "modes")
    add("core", "modes", "gate-valid", "aeos-gate",
        dict(source=":mode = |strict|, x:number = 1", mode="transport"), dict(valid=True))
    source = ':aeon = {meta@{lang:string = "en"}:object = {document:string = "public"}, mode:symbol = |strict|}'
    core("metadata-typed", source, group="modes")
    records = [row(H + ".meta", "ObjectNode", datatype="object"),
               row(H + ".meta.@.lang", STR, "en", "string"),
               row(H + ".meta.document", STR, "public", "string"),
               row(H + ".mode", SYM, "strict", "symbol")]
    project("metadata-typed", dict(source=source), records)
    complete = (':aeon = {\n  meta@{lang:string = "en"}:object = {\n    document:string = "public"\n'
                '  }\n  mode:symbol = |strict|\n}\n')
    canonical("metadata", dict(source=source), complete)
    canonical("metadata-records", dict(events=records), complete)
    for name, marker, binding, path in [
        ("field", ":object", 'meta@{lang:string = "en"} = {document:string = "public"}', ".meta"),
        ("nested", "document:string", 'document = "public"', ".meta.document"),
        ("attribute", "lang:string", 'lang = "en"', ".meta.@.lang"),
    ]:
        bad = source.replace(marker, marker.split(":")[0])
        failure = error(bad, "presence", UNTYPED, binding, H + path)
        core("metadata-" + name, bad, failure, "modes")
        project("metadata-" + name, dict(source=bad), [], err=failure)
        canonical("metadata-" + name, dict(source=bad), err=failure)
    for label, source, token, field, stage, code in [
        ("mode-kind", ':mode = "strict"', '"strict"', "mode", "declaration", MISMATCH),
        ("mode-case", ":mode = |STRICT|", "|STRICT|", "mode", "declaration", "INVALID_MODE"),
        ("mode-descriptor", ":mode:label = |strict|", "label", "mode", "declaration", MISMATCH),
        ("version-kind", ':version = "1.0"', '"1.0"', "version", "family", MISMATCH),
        ("version-alias", ":version:sep = ^1.0", "sep", "version", "family", MISMATCH),
        ("profile-custom", ':profile:memo = "ok"', "memo", "profile", "family", MISMATCH),
        ("profile-clarifier", ':profile:string[1] = "ok"', "string[1]", "profile", "family", MISMATCH),
        ("profile-node", ":<profile>", "<profile>", "profile", "family", MISMATCH),
        ("profile-prose", ":profile = >`core`", ">`core`", "profile", "family", MISMATCH),
        ("empty-profile", ':profile = ""', '""', "profile", "value", "INVALID_PROFILE"),
        ("blank-profile", ':profile = " \t\u00a0\u3000"', '" \t\u00a0\u3000"', "profile", "value", "INVALID_PROFILE"),
    ]:
        core(label, source, error(source, stage, code, token, H + "." + field), "modes",
             **({"mode": "strict"} if label == "mode-case" else {}))
    for version in ("1", "01.0", "1.2", "1.0.0"):
        source = ":version = ^" + version
        inspect("version-" + version.replace(".", "-"), source,
                [(row(H + ".version", SEP, version, "kadot"), source, "^" + version)],
                group="modes", version=version)
    for name, value in [("quoted", '^"1.0"'), ("trailing", "^1."), ("time", "^10:00:00")]:
        source = ":version = " + value
        inspect("invalid-" + name, source, group="modes", status="invalid", present=True,
                err=error(source, "value", "INVALID_VERSION", value, H + ".version"))
    src = ":version = ^ 1.0"
    inspect("broken-separator", src, group="modes", status="undiscovered",
            err=error(src, "syntax", "SYNTAX_ERROR", "^"))
    src = ":x = > `oops`\n:version = ^1.0"
    inspect("blocked-version", src, group="modes", status="undiscovered",
            err=error(src, "syntax", "SYNTAX_ERROR", ">"))
    source = ":aeon = {version = ^1..0, mode:symbol = |strict|}"
    core("late-presence", source, error(source, "presence", UNTYPED, "version = ^1..0", H + ".version"), "modes")
    core("late-value", source, error(source, "value", "INVALID_VERSION", "^1..0", H + ".version"),
         "modes", mode="transport")
    core("ordinary-kadot", "time:kadot = ^10:00:00", group="modes")
    core("intrinsic-strict", ":version = ^1.0", group="modes", mode="strict")
    core("profile-matching", ':profile:string = "core"', group="modes")
    for name, source, rows, output in [
        ("version-omitted", ":aeon={version=^1.0}", [row(H + ".version", SEP, "1.0")],
         ":aeon = {\n  version = ^1.0\n}\n"),
        ("standard", ":version:kadot=^1.0\n:mode=|strict|\n:profile=` core `",
         [row(H + ".version", SEP, "1.0", "kadot"), row(H + ".mode", SYM, "strict", "symbol"),
          row(H + ".profile", STR, " core ", "string")],
         ':aeon = {\n  mode:symbol = |strict|\n  profile:string = " core "\n  version:kadot = ^1.0\n}\n'),
        ("custom", ":mode=|custom|\n:summary:memo=>` Hello`\nx:copy=>` Yes`",
         [row(H + ".mode", SYM, "custom", "symbol"), row(H + ".summary", PROSE, "Hello", "memo"),
          row("$.x", PROSE, "Yes", "copy")],
         ":aeon = {\n  mode:symbol = |custom|\n  summary:memo = >`Hello`\n}\n\nx:copy = >`Yes`\n"),
    ]:
        core(name, source, group="modes")
        project(name, dict(source=source), rows)
        canonical(name, dict(source=source), output)
        canonical(name + "-records", dict(events=rows), output)


def references():
    targets = ["aeon.version", '["aeon:header"].version', '["aeon:version"]', "version",
               "header.version", r'["<\"aeon\">"].version']
    for kind, marker in (("clone", "~"), ("pointer", "~>")):
        for i, target in enumerate(targets):
            for presence, prefix in [("present", ":version=^1.0\n"), ("absent", "")]:
                source = prefix + "x=" + marker + target
                failure = error(source, "reference", "MISSING_REFERENCE_TARGET", marker + target, "$.x")
                name = f"{kind}-{i}-{presence}"
                core(name, source, failure, "references")
                if i == 2 and prefix:
                    project(name, dict(source=source), [], err=failure)
        for tag, root in [("relative", ""), ("rooted", "$.")]:
            source = ':version=^1.0\nx=' + marker + root + '<"aeon">.version'
            core(kind + "-" + tag, source, error(source, "syntax", "SYNTAX_ERROR", "<"), "references")
        for key, pattern, path in [("within", ":n=1, :x={}", ".x"),
                                   ("direct", ":x={}\nn=1", ".x"),
                                   ("expanded", ":aeon={{x={}}}\nn=1", ".x"),
                                   ("attribute", ":x@{{y={}}}=1\nn=1", ".x.@.y")]:
            source = pattern.format(marker + "n")
            failure = error(source, "reference", "MISSING_REFERENCE_TARGET", marker + "n", H + path)
            core(kind + "-" + key, source, failure, "references")
            project(kind + "-" + key, dict(source=source), [], err=failure)
    body = next(t["input"]["source"] for t in historical("core")
                if t["id"] == "core-header-space-ordinary-body-targets-header-absent")
    core("targets-present", ":version=^1.0\n" + body, group="references")
    core("targets-absent", body, group="references")
    core("sansa", ':version=^1.0\naddress:sansa=$.<"aeon">.version', group="references")
    source = ':version=^1.0\n"aeon:version"=4\ncopy=~["aeon:version"]\nptr=~>["aeon:version"]'
    core("body-target", source, group="references")
    project("body-target", dict(source=source),
            [row(H + ".version", SEP, "1.0", "kadot"), row('$.["aeon:version"]', NUM, "4"),
             row("$.copy", "CloneReference", '$.["aeon:version"]'),
             row("$.ptr", "PointerReference", '$.["aeon:version"]')])
    for key, source, code in [
        ("forward", ':version=^1.0\ncopy=~version\nversion=1', "FORWARD_REFERENCE"),
        ("descendant", ":x={y=1}\nx={}\ncopy=~x.y", "MISSING_REFERENCE_TARGET"),
    ]:
        core(key, source, error(source, "reference", code, "~" + source.split("~")[1].splitlines()[0],
                                "$.copy"), "references")


def transport():
    for key, source, signal in [
        ("exact", "//! format:aeon", "aeon"),
        ("horizontal", "//! format:aeon \t \r\n", "aeon"),
        ("conformance", "#!/bin/aeon\n//! format:aeon.test.v1\n", "aeon.test.v1"),
        ("bom", "\ufeff#!/bin/aeon\r\n//! format:aeon\t\r\n", "aeon"),
        ("unknown", "//! format:Other-2_x.9", "Other-2_x.9"),
        ("versioned", "//! format:aeon.v1", "aeon.v1"),
        ("prefix", "//!format:aeon", None), ("space", "//! format: aeon", None),
        ("suffix", "//! format:aeon extra", None), ("punctuation", "//! format:aeon!", None),
        ("nbsp", "//! format:aeon\u00a0", None), ("indent", " //! format:aeon", None),
        ("blank", "\n//! format:aeon", None), ("comment", "// hello\n//! format:aeon", None),
        ("second", "#!/bin/aeon\n\n//! format:aeon", None),
    ]:
        inspect("format-" + key, source, group="transport", fmt=signal)
        annotations("format-" + key, source)
    for key, src in [("host", "\ufeff#!/bin/aeon\n//! format:aeon\n"), ("comments", "// x\n"), ("layout", " \t\r\n")]:
        canonical("empty-" + key, dict(source=src), "")
    for name, raw in [("truncated", b"\xf0\x9f\x8c"), ("overlong", b"\xc0\xaf"),
                          ("surrogate", b"\xed\xa0\x80"), ("continuation", b"\x80")]:
        data = b'x=' + raw
        fixture = dict(bytes_hex=data.hex(), chunk_ends=list(range(1, len(data))))
        failure = diagnostic("input", "INVALID_UTF8", None, [2, len(data)])
        inspect(name, "", fixture=fixture, group="transport", err=failure, status="undiscovered")
        canonical(name, fixture, err=failure)
    source = "\ufeff\ufeffx=1"
    inspect("double-bom", source, fixture=dict(bytes_hex=source.encode().hex(), chunk_ends=[1, 3, 4]),
            group="transport", err=diagnostic("syntax", "SYNTAX_ERROR", None, [3, 6]), status="undiscovered")
    source = '\ufeff//! format:aeon\r\n//# 🌊\r\n:p=>`  café\r\n    🌊`\r\nx="�"'
    fixture = dict(bytes_hex=source.encode().hex(), chunk_ends=list(range(1, len(source.encode()))))
    rows = [row(H + ".p", PROSE, "café\n  🌊"), row("$.x", STR, "�")]
    second = inspect("every-byte", source, [(rows[0], ":p=>`  café\r\n    🌊`", ">`  café\r\n    🌊`"),
                                            (rows[1], 'x="�"', '"�"')],
                     group="transport", fixture=fixture, fmt="aeon")
    annotations("every-byte", source, [("doc", "//# 🌊", H + ".p")], fixture)
    project("every-byte", fixture, rows)
    canonical("every-byte", fixture, ':aeon = {\n  p = >`\n    café\n      🌊\n  `\n}\n\nx = "�"\n')
    first = "\ufeff//! format:Other\n:mode=|strict|"
    start = inspect("frame-start", first, [(row(H + ".mode", SYM, "strict", "symbol"), ":mode=|strict|", "|strict|")],
                    group="transport", fixture=dict(bytes_hex=first.encode().hex()), fmt="Other", decl="strict")
    last = inspect("frame-end", "x=1", [(row("$.x", NUM, "1"), "x=1", "1")],
                   group="transport", fixture=dict(bytes_hex="783d31"))
    frames = [start, last, second, last]
    add("core", "transport", "reset", "inspect-frames", dict(frames=[t["input"] for t in frames]),
        dict(frames=[t["expected"]["result"] for t in frames]))
    for key, sep in [("lf", "\n"), ("crlf", "\r\n")]:
        text = 'first = "café"' + sep + r'text = "a\r\nb"' + sep
        rows = [row("$.first", STR, "café"), row("$.text", STR, "a\r\nb")]
        inspect("offsets-" + key, text, [(rows[0], 'first = "café"', '"café"'),
                                         (rows[1], r'text = "a\r\nb"', r'"a\r\nb"')], group="transport")
        project("offsets-" + key, dict(source=text), rows)


def source_spans():
    # Spans are UTF-8 coordinates in the original source, even for multiline
    # field values. Only an authored expanded wrapper owns a namespace span.
    for key, prefix, member, suffix in [
        ("expanded", ":aeon /# Head #/ = {\r\n  ", '"a.b"', "\r\n}"),
        ("short", "", ':"a.b"', ""),
    ]:
        literal = ">`  é\r\n   🌊`"
        field = member + " = " + literal
        whole = prefix + field + suffix
        text = "\ufeff//! format:aeon\r\n//# Root\r\n" + whole + " //? Seen\r\nx=1"
        target = H + '.["a.b"]'
        add("core", "transport", "spans-" + key, "source-spans", dict(source=text),
            dict(wrapper_span=span(text, whole) if prefix else None,
                 bindings=[dict(path=target, binding_span=span(text, field), literal_span=span(text, literal)),
                           dict(path="$.x", binding_span=span(text, "x=1"), literal_span=span(text, "1"))]))
        items = [("doc", "//# Root", H if prefix else target)]
        if prefix:
            items.append(("doc", "/# Head #/", target))
        annotations("spans-" + key, text, [*items, ("hint", "//? Seen", H if prefix else target)])


def attachments():
    for key, first, second in [("mode", "mode:symbol=|strict|", "version:kadot=^1.0"),
                               ("version", "version:kadot=^1.0", "mode:symbol=|strict|")]:
        text = f"//# Root\n:aeon /# Head #/ = {{\n  {first}\n  //# Second\n  {second}\n}} //? Reviewed"
        annotations("head-" + key, text, [("doc", "//# Root", H), ("doc", "/# Head #/", H + "." + key),
                                          ("doc", "//# Second", H + "." + second.split(":")[0]),
                                          ("hint", "//? Reviewed", H)])
    annotations("quoted", '//# Field\n:"aeon:extra"=1\n//# Body\n"aeon:extra"=2',
                [("doc", "//# Field", H + '.["aeon:extra"]'), ("doc", "//# Body", '$.["aeon:extra"]')])
    annotations("descendant", ':aeon={meta={\n//# Nested\np=>`//# prose\n//? text`\n}}',
                [("doc", "//# Nested", H + ".meta.p")])
    annotations("node", '//# Tag\n:<"aeon:extra">', [("doc", "//# Tag", H + '.["aeon:extra"]')])
    annotations("quoted-aeon", '//# Field\n:"aeon"="Example"', [("doc", "//# Field", H + ".aeon")])


def declared_prose():
    # Preserve the strict compact and physical block positives on both planes.
    for key, literal, value, summary in [
        ("compact", ">`text`", "text", ">`text`"),
        ("multiline", ">`\n  first\n  second\n`", "first\nsecond", ">`\n    first\n    second\n  `"),
    ]:
        name = "declared-prose-" + key
        mode = "mode:symbol = |strict|"
        field = "summary:prose = " + literal
        body = "v:prose = " + literal
        source = ":aeon = {\n  " + mode + "\n  " + field + "\n}\n" + body + "\n"
        rows = [row(H + ".mode", SYM, "strict", "symbol"),
                row(H + ".summary", PROSE, value, "prose"), row("$.v", PROSE, value, "prose")]
        inspect(name, source, [(rows[0], mode, "|strict|"), (rows[1], field, literal),
                               (rows[2], body, literal)], group="vectors", decl="strict")
        project(name, dict(source=source), rows, "vectors")
        validate(name + "-complete", rows, group="vectors")
        validate(name + "-partial", rows, partial=True, group="vectors")
        out = ":aeon = {\n  " + mode + "\n  summary:prose = " + summary + "\n}\n\n" + body + "\n"
        canonical(name, dict(source=source), out)
        canonical(name + "-records", dict(events=rows), out)
        canonical(name + "-replay", dict(source=out), out)


def literals():
    for name, template, path in [
        ("list", 'v:list=[:prose="x"]', '$.v[0]'),
        ("tuple", 'v:tuple=(:prose="x", 2)', '$.v[0]'),
        ("object", 'v:object={x:prose="x"}', '$.v.x'),
        ("attribute", 'v@{x:prose="x"}:number=1', '$.v.@.x'),
    ]:
        core("wrong-" + name, template, error(template, "family", MISMATCH, '"x"', path), "vectors", mode="strict")
    for key, literal in [("double", '"x"'), ("single", "'x'"), ("ordinary", "`x`"),
                         ("symbol", "|x|"), ("number", "1")]:
        source = "x:prose = " + literal
        core("wrong-" + key, source, error(source, "family", MISMATCH, literal, "$.x"), "vectors")
    for name, src, stage, code, token in [
        ("repeated", "x = >>`x`", "syntax", "SYNTAX_ERROR", ">"),
        ("separated", "x = > `x`", "syntax", "SYNTAX_ERROR", ">"),
        ("interrupted", "x = >/**/`x`", "syntax", "SYNTAX_ERROR", ">"),
        ("escape", r"x = >`x\q`", "syntax", "INVALID_ESCAPE", r"\q"),
        ("removed", "x:trimtick = >`a`", "policy", "CUSTOM_DATATYPE_NOT_ALLOWED", "trimtick"),
        ("string", "x:string = >`a`", "family", MISMATCH, ">`a`"),
    ]:
        failure = error(src, stage, code, token, None if stage == "syntax" else "$.x")
        core("opener-" + name, src, failure, "vectors", mode="strict")
        canonical("bad-" + name, dict(source=src, mode="strict"), err=failure)
    for label, record in [("prose-string", row("$.x", PROSE, "abc", "string")),
                          ("string-prose", row("$.x", STR, "abc", "prose")),
                          ("mode-kind", row(H + ".mode", STR, "strict"))]:
        validate(label, [record])
        failure = (diagnostic("declaration", MISMATCH, H + ".mode") if label == "mode-kind"
                   else diagnostic("family", MISMATCH, "$.x"))
        canonical(label, dict(events=[record]), err=failure)
    missing = diagnostic("aes", "AES_MISSING_PARENT", "$.x.p")
    bad = diagnostic("aes", "AES_INVALID_VALUE", "$.x.p")
    for partial in (False, True):
        suffix = "partial" if partial else "complete"
        validate("body-" + suffix, [row("$.x.p", PROSE, "A")], None if partial else missing, partial)
        validate("header-" + suffix, [row(H + ".x.p", PROSE, "A")], missing, partial)
        validate("mixed-" + suffix, [row(H + ".p", PROSE, "A"), row("$.x", "ObjectNode"),
                                     row("$.x.p", PROSE, "B", "memo")], partial=partial)
        validate("invalid-" + suffix, [row("$.x", "ObjectNode"), row("$.x.p", PROSE, " A")], bad, partial)
    validate("header-root", [dict(header="$", kind="ObjectNode")], diagnostic("aes", "AES_INVALID_HEADER_PATH"))
    validate("header-invalid", [row(H + ".p", PROSE, "A\r\nB")], diagnostic("aes", "AES_INVALID_VALUE", "$.p"))
    for name, src, out in [
        ("nested", r'x=[(>`A\nB`,2),[>`C\nD`]]',
         'x = [\n  (\n    >`\n      A\n      B\n    `,\n    2\n  ),\n  [\n    >`\n      C\n      D\n    `\n  ]\n]\n'),
        ("attribute", r'x@{meta={p=[(>`A\nB`,2)]}}=1', 'x@{meta = { p = [(>`A\\nB`, 2)] }} = 1\n'),
        ("simple", 'x=(>` hello`,42)', 'x = (>`hello`, 42)\n'),
        ("ordinary", 's=`  A\r\n  B`\np=>`  A\r\n  B`', 'p = >`\n  A\n  B\n`\ns = "  A\\r\\n  B"\n'),
        ("node-child", '<tag(>`A\nB`)>', '<tag(\n  >`\n    A\n    B\n  `\n)>\n'),
    ]:
        canonical(name, dict(source=src), out)
        canonical(name + "-replay", dict(source=out), out)
    for source in [r'p=>`  a\r\n  b`', "p=>`  a\r\n  b`", "p=>`  a\r  b`"]:
        key = "escaped" if "\\" in source else "crlf" if "\n" in source else "cr"
        record = row("$.p", PROSE, "a\nb")
        inspect("newline-" + key, source, [(record, source, source[2:])], group="vectors")
        project("newline-" + key, dict(source=source), [record])
        canonical("newline-" + key, dict(source=source), "p = >`\n  a\n  b\n`\n")
    old = {test["id"]: test["input"] for test in historical("aes")}
    project("gutters", dict(source=old["aes-trimtick-001-exact-gutter-values"]["source"]),
            [row("$." + key, PROSE, text) for key, text in [
                ("spaces", "  first\nsecond\nthird"), ("tabs", "first\n\tsecond\nthird"),
                ("mixed", "\tfirst\n second\n\tthird"), ("inline", "first\n\tsecond")]])
    for key in ("ordinary", "trimticks"):
        src = old["aes-projection-newline-" + key]["source"]
        if key == "ordinary":
            rows = [row("$." + name, STR, value) for name, value in [
                ("bare", "a\rb"), ("crlf", "a\r\nb"), ("lf", "a\nb"), ("literal", r"a\r\nb"),
                ("mixed", "a\nb\r\nc\rd"), ("raw", "a\r\nb\rc"), ("rawlf", "a\nb")]]
            replay = old["aes-projection-newline-ordinary-replay"]["source"].split("\n}\n", 1)[1]
        else:
            rows = [row("$." + name, PROSE, "a\nb") for name in ("bare", "crlf", "escaped", "lf")]
            replay = "".join(r["path"][2:] + " = >`\n  a\n  b\n`\n" for r in rows)
        project("historical-" + key, dict(source=src), rows)
        project("historical-" + key + "-replay", dict(source=replay), rows)


def build():
    joint()
    roots()
    modes()
    references()
    transport()
    source_spans()
    attachments()
    declared_prose()
    literals()
