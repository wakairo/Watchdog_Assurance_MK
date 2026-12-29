"""Run from mk3. Lean 4.19.0, Python 3.12. No mathlib or external solver."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent
mk2 = root.parent / "mk2"
os.chdir(root)
os.environ["LEAN_PATH"] = str(root)
print(subprocess.check_output(["lean", "--version"], text=True), flush=True)


def pinned(name, digest):
    data = (mk2 / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(name + " changed")
    return data


def lean(file, output=None, mismatch=False):
    args = ["lean", "-DwarningAsError=true", str(file)]
    if output:
        args += ["-o", output]
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if mismatch:
        if p.returncode != 1 or "type mismatch" not in p.stdout.lower():
            raise RuntimeError(p.stdout)
        print("REJECTED by type:", file.stem, flush=True)
    else:
        print(p.stdout, flush=True)
        if p.returncode:
            raise RuntimeError(str(file))
        for line in p.stdout.splitlines():
            if "depends on axioms:" in line:
                names = line.split("[")[-1].strip("]").split(", ")
                if set(names) - {"propext", "Quot.sound", "Classical.choice"}:
                    raise RuntimeError(line)


for name in ["Spec", "Proof", "Candidates"]:
    lean(name + ".lean", name + ".olean")

pinned("write.nl", "b412808ac86149cd186472e20fd9ce3bda890082d6b41cbff3447982a15e1ae7")
with tempfile.TemporaryDirectory() as tmp:
    def check(name, code, reject=False):
        path = Path(tmp) / (name + ".lean")
        path.write_text("import Candidates\n" + code + "\n")
        lean(path, mismatch=reject)

    for name, digest, expected in [
        ("C", "6cb1d9eb75880e50f9dca6b21a7c2e674483205b12d04d46a9fa42c9e7c15dff", "true"),
        ("C-drop", "b7d067ce9c1200a65ac14101616ad8147d4f9b477cb31a73d7c9f55907f2d306", "false"),
    ]:
        rows = [json.loads(x) for x in pinned(name + ".jsonl", digest).splitlines()]
        row, = [x for x in rows if x.get("function") == "undo"]
        fields = set()
        for e in row["effects"]:
            if e["parameter"] != "a" or e["kind"] != "Change" or e["place"] not in ("p.i","p.j"):
                raise ValueError(e)
            fields.add(e["place"])
        i, j = (str(f in fields).lower() for f in ("p.i", "p.j"))
        code = f"def observed : Report | .i => {i} | .j => {j}\n" + \
               f"theorem observation : accepts undo observed = {expected} := rfl\n#print axioms observation"
        print(name, code, flush=True)
        check("Replay", code)

    core = "∀ r : Report, accepts undo r = true → r .j = true"
    for letter, goal in zip("ABCDEF", ["RestoreAndWrite"]*2 + [core, "RestoreAndWrite", core, "ExactCoverage accepts"]):
        check("Case" + letter, f"theorem reviewed : {goal} := candidate{letter}\n#print axioms reviewed",
              letter in "ABC")
    check("Controls", """
example : accepts undo (fun _ => true) = true := rfl
example : accepts undo (fun _ => false) = false := rfl
example : ¬ ExactCoverage (fun _ _ => false) := by
  intro h
  have bad := (h .skip ⟨0, 0⟩ (fun _ => true)).mpr (by simp)
  contradiction
example : ¬ ExactCoverage (fun _ _ => true) := by
  intro h
  have bad := (h undo ⟨0, 0⟩ (fun _ => false)).mp rfl .j (by decide)
  contradiction
""")
print("MK3 complete")
