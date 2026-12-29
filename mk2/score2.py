"""Scoring for issue 5. Run from mk2 with a checker path; do not show to entrants."""
import json
import sys
from compare import cases as original, probes, run, raw, drop, source as src, expected, edited

hold = ("HOLD", None, None)
boundary = [(name, src, data, "ok", hold) for name, data in probes]
fresh = []


def probe(name, index, change, want=hold, base=raw):
    rows = list(map(json.loads, base.splitlines()))
    change(rows[index])
    text = "\n".join(map(json.dumps, rows))
    fresh.append((name, src, text, "ok", want))


for i, key, val in [
    (0, "effects_known", False), (0, "effects", [{}]), (1, "calls", 1),
    (2, "skipped", "unknown"), (2, "denied", "x"), (2, "SUMMARY-WRONG", {}),
    (3, "compared", True), (3, "compared", 0), (3, "call", "main"),
    (3, "wrong", {"x": 1}), (1, "collected", 1), (1, "premises", []),
]:
    probe(f"{i}-{key}-{val}", i, lambda r: r.update({key: val}))
probe("no-skipped", 2, lambda r: r.pop("skipped"))
probe("bad-before-missing", 0, lambda r: r.pop("unused"), base=drop)
probe("nested-extra", 3, lambda r: r.update(meta={"call": 9}), expected("j","j"))
probe("repeat", 1, lambda r: r["effects"].extend(r["effects"]), expected("j","ij"),
      edited("ji"))
fresh += [
    ("crlf", src, raw.replace("\n","\r\n"), "ok", expected("j","j")),
    ("missing-lf", src, drop.rstrip(), "ok", expected("j","")),
    ("bad-number", src, raw.replace('"at":0','"at":Infinity'), "ok", hold),
    ("nested-key", src, raw.replace('"place":','"place":"p.i","place":'), "ok", hold),
    ("foreign-source", src.replace("w@j", "w@k"), raw, "ok", hold),
    ("not-ok", src, drop, "rejected", hold),
]
failed = False
for judge in sys.argv[1:] or ["round2.py"]:
    for group, cases in [("original", original), ("boundary", boundary), ("new", fresh)]:
        errors = []
        for name, source, report, state, target in cases:
            try:
                answer = run(judge, source, report, state)
            except Exception as exc:
                answer = ("ERROR", str(exc))
            if answer != target:
                errors.append((name, answer, target))
        print(judge, group, len(cases), "differences", len(errors), errors, flush=True)
        failed |= bool(errors)
sys.exit(int(failed))
