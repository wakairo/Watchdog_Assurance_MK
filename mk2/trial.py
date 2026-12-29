"""Replays, calibration cases, then deliberately weakened judges. No network."""
import hashlib
import json
from pathlib import Path
from check import judge
from reference import traces

HERE = Path(__file__).parent


def pinned(name, expected):
    data = (HERE / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(name + " changed")
    return data.decode()


src = pinned("write.nl", "b412808ac86149cd186472e20fd9ce3bda890082d6b41cbff3447982a15e1ae7")
raw = pinned("C.jsonl", "6cb1d9eb75880e50f9dca6b21a7c2e674483205b12d04d46a9fa42c9e7c15dff")
drop = pinned("C-drop.jsonl", "b7d067ce9c1200a65ac14101616ad8147d4f9b477cb31a73d7c9f55907f2d306")
i = raw.replace('"p.j"', '"p.i"')
extra = raw.replace('"effects":[{', '"effects":[{"kind":"Change","parameter":"a","place":"p.i"},{')
swap = src.replace("w@j", "w@i")
empty = src[:src.index("let w")] + "unit" + src[src.index(" }\nfn main"):]
body = src[src.index("let w"):src.index(" }\nfn main")]
branch = src.replace(body, "if (true) { " + body + " } else { unit }")
call = src.replace(body, "helper(a)").replace("fn main", "fn helper(a: ref<write,Q>) -> unit { "+body+" }\nfn main")
cases = [
    ("C", src, raw, "ok", "COVERED"),
    ("C-drop", src, drop, "ok", "MISSING"),
    ("wrong-field", src, i, "ok", "MISSING"),
    ("extra-field", src, extra, "ok", "COVERED"),
    ("new-source", swap, raw, "ok", "MISSING"),
    ("new-source-good", swap, i, "ok", "COVERED"),
    ("no-write", empty, drop, "ok", "COVERED"),
    ("branch", branch, drop, "ok", "HOLD"),
    ("callee", call, drop, "ok", "HOLD"),
    ("refusal", src, "", "rejected", "HOLD"),
    ("timeout", src, raw, "resource_limit", "HOLD"),
    ("failure", src, raw, "internal_error", "HOLD"),
    ("unknown", src, raw.replace('"effects_known":true', '"effects_known":false'), "ok", "HOLD"),
    ("duplicate", src, raw.replace('"undo"', '"undo","function":"undo"'), "ok", "HOLD"),
    ("truncated", src, raw.splitlines()[1], "ok", "HOLD"),
]
for name, source, output, outcome, expected in cases:
    result = judge(source, output, outcome)
    print(name, result["status"], result.get("extra", result.get("reason")))
    if result["status"] != expected or (name == "extra-field" and result["extra"] != ["a.p.i"]):
        raise AssertionError(name)

zero, = traces(src, {"i": 7, "j": 0})
if [(e["before"], e["after"]) for e in zero] != [(0, 0), (0, 0)]:
    raise AssertionError("same value still written")

# Calibrate the suite itself. Apply bad rules only to the supported observations.
def final_only(source, output):
    events, = traces(source, {"i": 7, "j": 42})
    if events and events[0]["before"] == events[-1]["after"]:
        return "COVERED"
    return judge(source, output, "ok")["status"]


bad_rules = {
    "final-only": final_only,
    "always-use-j": lambda s, r: judge(src, r, "ok")["status"],
    "exact-only": lambda s, r: "MISSING" if judge(s, r, "ok")["extra"] else judge(s, r, "ok")["status"],
}
for rule, classify in bad_rules.items():
    caught = [n for n, s, r, _, expected in cases if expected != "HOLD" and classify(s, r) != expected]
    print(rule, "caught by", caught)
    if not caught:
        raise AssertionError(rule)
