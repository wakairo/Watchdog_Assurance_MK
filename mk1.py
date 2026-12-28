"""MK1. Run on Linux in a fresh output directory. See #1 for the claim."""
import ast
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time

PANK = "https://github.com/wakairo/NewLang_Compiler.git"
A = "64ecc5744908946d67ae45c8c00484465ae3bdd0"
B = "e952df73f49d712cfd393855832f1b2ad63df925"
CASE = "1d54cfa83842a44cf695da52f1025c7e43f4ce623378ec682f34895d9ec1f006"
TARGET = {"kind": "Change", "parameter": "a", "place": "p.j"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch(root, name, sha):
    src = root / name
    src.mkdir()
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=src, text=True).strip()
    git("init", "-q")
    git("remote", "add", "origin", PANK)
    git("fetch", "-q", "--no-tags", "--depth=1", "origin", sha)
    git("checkout", "-q", "--detach", sha)
    if git("rev-parse", "HEAD") != sha or git("status", "--porcelain"):
        raise ValueError("unexpected checkout")
    return src


def inputs(src, out):
    # Read literal data only. Never execute the upstream test or use its verdict.
    tree = ast.parse((src / "tests/p2596/audit.py").read_bytes())
    d = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
         if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
         and n.targets[0].id in ("TYPES", "SUMMARIES", "WITHOUT", "CALLS")}
    defs = [x[0] for x in d["SUMMARIES"] + d["WITHOUT"]]
    case = d["TYPES"] + "\n".join(defs) + "\n" + d["CALLS"]
    (out / "case.nl").write_bytes(case.encode())
    if digest(out / "case.nl") != CASE:
        raise ValueError("wrong combined fixture")
    undo, = [s for s in defs if s.startswith("fn undo(")]
    small = "\n".join(d["TYPES"].splitlines()[:2] + [undo, "fn main() -> unit { unit }", ""])
    (out / "write.nl").write_bytes(small.encode())
    if digest(out / "write.nl") != "b412808ac86149cd186472e20fd9ce3bda890082d6b41cbff3447982a15e1ae7":
        raise ValueError("wrong small fixture")
    (out / "read.nl").write_bytes(small.replace("ref<write,Q>", "ref<read,Q>").encode())


def inject(src):
    path = src / "src/function_summary_internal.h"
    anchor = "    summary_write(c->summaries->lines, c, f, s);"
    code = path.read_text()
    if code.count(anchor) != 1:
        raise ValueError("review injection site before porting")
    drop = '    if (strcmp(f->name, "undo") == 0)\n        s->effects.count = 0;\n'
    path.write_text(code.replace(anchor, drop + anchor))


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def classify(r):
    """Classify the fixed definition, independently of the expected version."""
    audit = r["audit"]
    if r["help"].returncode != 0:
        return "HOLD", []
    if (b"--audit-summaries" not in r["help"].stdout and audit.returncode == 2
            and b"P0-CLI-ARGUMENT" in audit.stderr and not audit.stdout):
        return "UNAVAILABLE", []
    if audit.returncode or r["check"].returncode or r["check"].stderr != audit.stderr:
        return "HOLD", []
    try:
        rows = [json.loads(line, object_pairs_hook=unique) for line in audit.stdout.splitlines()]
        if not rows or not all(isinstance(x, dict) for x in rows):
            return "HOLD", []
        end = rows[-1]
        if end["wrong"] != {} or end["denied"] != {} or end["calls"] != sum("call" in x for x in rows):
            return "HOLD", []
        row, = [x for x in rows[:-1] if x.get("function") == "undo"]
        eff = row["effects"]
        if (row["collected"] is not True or row["unused"] is not None
                or row["effects_known"] is not True or row["holds"] != "always"
                or not isinstance(eff, list) or not all(
                    isinstance(e, dict) and all(isinstance(e[k], str) and e[k] for k in TARGET)
                    for e in eff)):
            return "HOLD", []
        found = any(all(e[k] == v for k, v in TARGET.items()) for e in eff)
        return ("PRESENT" if found else "MISSING"), rows
    except (ValueError, KeyError, TypeError):
        return "HOLD", []


def run(root, out, name, sha, src):
    start = time.monotonic()
    log = out / name
    log.mkdir()
    build = root / ("build-" + name)
    if name.endswith("-drop"):
        inject(src)
        (log / "drop.patch").write_bytes(subprocess.check_output(["git", "diff"], cwd=src))
    cmake = "/usr/bin/cmake" if Path("/usr/bin/cmake").exists() else "cmake"
    commands = [[cmake, "--version"], ["clang", "--version"],
                [cmake, "-S", str(src), "-B", str(build), "-DCMAKE_C_COMPILER=clang",
                 "-DNEWLANG_FRONTEND_ONLY=ON", "-DBUILD_TESTING=OFF", "-DCMAKE_BUILD_TYPE=Debug"],
                [cmake, "--build", str(build), "--target", "newlangc", "-j2"]]
    print(name, sha, flush=True)
    with (log / "build.log").open("wb") as f:
        for cmd in commands:
            f.write((json.dumps(cmd) + "\n").encode())
            f.flush()
            subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, check=True)
    exe = build / "newlangc"
    args = {"help": ["--help"], "write": ["--check", "write.nl"], "read": ["--check", "read.nl"],
            "check": ["--check", "case.nl"], "audit": ["--audit-summaries", "case.nl"]}
    args["small-audit"] = ["--audit-summaries", "write.nl"]
    r = {}
    for tag, flags in args.items():
        p = subprocess.run([exe, *flags], cwd=out, capture_output=True, timeout=90)
        (log / (tag + ".out")).write_bytes(p.stdout)
        (log / (tag + ".err")).write_bytes(p.stderr)
        r[tag] = p
    status, rows = classify(r)
    small, small_rows = classify(dict(help=r["help"], audit=r["small-audit"], check=r["write"]))
    controls = (r["write"].returncode == 0 and r["read"].returncode == 3
                and b"read.nl:3:64-3:67:" in r["read"].stderr
                and b"P3-TYPE-MISMATCH" in r["read"].stderr)
    full_check = r["check"].returncode == 0
    # First observation: case.nl also contains a separate recursive definition.
    repeated_limit = (sha == A and r["check"].returncode == 3
                      and b"case.nl:36:95-36:118:" in r["check"].stderr
                      and b"P11-RECURSIVE-ANALYSIS-PRECISION" in r["check"].stderr)
    record = dict(sha=sha, binary=digest(exe), args=args, rc={k: p.returncode for k, p in r.items()},
                  status=status, small=small, controls=controls, full_check=full_check,
                  repeated_limit=repeated_limit, seconds=round(time.monotonic()-start, 2))
    (log / "run.json").write_text(json.dumps(record, indent=2) + "\n")
    print(name, status, record["rc"], "controls", controls, flush=True)
    print(name, "small", small, "full_check", full_check, "repeated_limit", repeated_limit)
    for tag in ("audit", "small-audit"):
        p = r[tag]
        print(name, tag, "sha256", hashlib.sha256(p.stdout).hexdigest())
        for line in p.stdout.splitlines():
            if b'"undo"' in line:
                print(line.decode(errors="replace"))
        if p.stderr:
            print(p.stderr.decode(errors="replace"))
    return record, rows, small_rows


def same_except_change(rows, changed):
    expected = []
    for row in rows:
        if row.get("function") == "undo":
            if row["effects"] != [TARGET]:
                return False
            row = dict(row, effects=[])
        expected.append(row)
    return bool(expected) and expected == changed


def main():
    if len(sys.argv) not in (2, 3) or (len(sys.argv) == 3 and not re.fullmatch("[a-f0-9]{40}", sys.argv[2])):
        sys.exit("usage: python3 mk1.py NEW-DIR [END-SHA]")
    out = Path(sys.argv[1]).resolve()
    out.mkdir()
    (out / "environment.txt").write_text(f"{platform.platform()}\n{sys.version}\nmk1.py {digest(Path(__file__))}\n")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        b = fetch(root, "B", B)
        inputs(b, out)
        ok = True
        if len(sys.argv) == 2:
            a, _, _ = run(root, out, "A", A, fetch(root, "A", A))
            ok = (a["status"] == a["small"] == "UNAVAILABLE"
                  and a["controls"] and a["repeated_limit"])
            name, sha, src = "B", B, b
        else:
            name, sha = "C", sys.argv[2]
            src = fetch(root, name, sha)
        other = root / (name + "-drop")
        subprocess.run(["git", "worktree", "add", "-q", "--detach", str(other), sha], cwd=src, check=True)
        normal, rows, small = run(root, out, name, sha, src)
        mutant, changed, small_changed = run(root, out, name + "-drop", sha, other)
        for key, original, revised in (("status", rows, changed), ("small", small, small_changed)):
            exact = (normal[key] == "PRESENT" and mutant[key] == "MISSING"
                     and same_except_change(original, revised))
            print(key, "Only the target was lost:", exact)
            ok = ok and exact
        manifest = "".join(f"{digest(p)}  {p.relative_to(out)}\n" for p in sorted(out.rglob("*")) if p.is_file())
        (out / "SHA256SUMS").write_text(manifest)
        return 0 if ok and normal["controls"] and mutant["controls"] else 1


if __name__ == "__main__":
    sys.exit(main())
