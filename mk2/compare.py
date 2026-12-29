"""MK2-C. Replay the frozen pair. Boundary probes do not redefine the contract."""
from pathlib import Path
from hashlib import sha256
from itertools import product
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
source = (ROOT / "write.nl").read_bytes().decode()
raw = (ROOT / "C.jsonl").read_bytes().decode()
drop = (ROOT / "C-drop.jsonl").read_bytes().decode()
judges = ["check.py", "independent.py"]
if sha256((ROOT / judges[1]).read_bytes()).hexdigest() != "b15594b9b5297b4b9b7f297e8680435c7ebabe02aaa15f0628e60f9a516abc2a":
    raise ValueError("not the submission in issue 4")


def run(judge, src, report, state):
    with tempfile.TemporaryDirectory() as tmp:
        a, b = Path(tmp)/"s.nl", Path(tmp)/"audit"
        a.write_bytes(src.encode())
        b.write_bytes(report.encode())
        p = subprocess.run([sys.executable, "-B", ROOT/judge, a, b, state],
                           capture_output=True, timeout=10)
        obj = json.loads(p.stdout)
        status = obj["status"]
        if p.returncode != ("COVERED", "MISSING", "HOLD").index(status):
            raise ValueError("status/exit disagreement")
        return (status, obj.get("missing"), obj.get("extra"))


def expected(need, have):
    required = {"a.p."+x for x in need}
    reported = {"a.p."+x for x in have}
    return ("MISSING" if required-reported else "COVERED",
            sorted(required-reported), sorted(reported-required))


def variant(fields):
    start, end = source.index("let w"), source.index(" }\nfn main")
    if not fields:
        return source[:start]+"unit"+source[end:]
    it = iter(fields)
    return "".join(t + ("w@"+next(it) if n < 2 else "")
                   for n, t in enumerate(source.split("w@j")))


def edited(fields):
    rows = list(map(json.loads, raw.splitlines()))
    rows[1]["effects"] = [dict(kind="Change", parameter="a", place="p."+x) for x in fields]
    return "".join(json.dumps(row)+"\n" for row in rows)


cases = [("C",source,raw,"ok",expected("j","j")),
         ("C-drop",source,drop,"ok",expected("j",""))]
for need, have in product(["","ii","ij","ji","jj"],["","i","j","ij"]):
    cases.append((f"{need or 'unit'}/{have or '-'}",variant(need),edited(have),"ok",expected(need,have)))
for label, report, state in [
    ("failure",raw,"internal_error"), ("limit",raw,"resource_limit"),
    ("unknown",raw.replace('"effects_known":true','"effects_known":false'),"ok"),
    ("duplicate",raw.replace('"undo"', '"undo","function":"undo"'),"ok"),
    ("truncated",raw.splitlines()[1],"ok"), ("bad-count", raw.replace('"calls":1','"calls":true'),"ok"),
]:
    cases.append((label,source,report,state,("HOLD",None,None)))
lines = raw.splitlines(keepends=True)
probes = [
    ("swapped-definitions", "".join([lines[1],lines[0],*lines[2:]])),
    ("main-unknown", raw.replace('"collected":true','"collected":false',1)),
    ("non-JSON-number",raw.replace('"at":0','"at":NaN')),
    ("mixed-record",raw.replace('"call":"main"','"call":"main","function":"undo"')),
    ("invented-field",edited("jk")), ("other-param",raw.replace('"parameter":"a"','"parameter":"b"')),
    ("missing-main-premises",raw.replace('"premises":[],','')),
    ("conflicting-call",raw.replace('"call":"main"','"call":"main","SUMMARY-WRONG":{"a call that returns":1}')),
]

if __name__ == "__main__":
    for judge in judges:
        wrong = [key for key, src, data, state, want in cases if run(judge,src,data,state) != want]
        print(judge, len(cases), "mismatches", wrong)
        if wrong:
            raise AssertionError(wrong)
    for label, report in probes:
        print(label, *(run(j,source,report,"ok")[0] for j in judges))
