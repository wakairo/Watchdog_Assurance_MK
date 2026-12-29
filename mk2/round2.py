"""MK2 round 2. Accept evidence before interpreting it. See issue 5."""
import json
import sys
from pathlib import Path
from check import unique, require
from reference import traces


def invalid_number(value):
    raise ValueError("non-JSON number")


def eligible(raw):
    text = raw.decode("utf-8").replace("\r\n", "\n").removesuffix("\n")
    require("\r" not in text, "invalid line break")
    rows = [json.loads(line, object_pairs_hook=unique, parse_constant=invalid_number)
            for line in text.split("\n")]
    require(len(rows) == 4, "expected four records")
    for obj, key in zip(rows, ("function", "function", "call", "calls")):
        require(type(obj) is dict and obj.keys() & {"function", "call", "calls"} == {key},
                "ambiguous record role")
    main, undo, call, total = rows
    for row, name, premises in [(main, "main", []), (undo, "undo", [{"live to write":"a"}])]:
        require(row["function"] == name and row["collected"] is True
                and row["effects_known"] is True and row["unused"] is None
                and row["holds"] == "always" and row["premises"] == premises,
                "ineligible definition: " + name)
    require(main["effects"] == [] and type(undo["effects"]) is list, "bad effects")
    require(call["call"] == "main" and call["passed"] is True and call["skipped"] is None
            and not call.keys() & {"SUMMARY-WRONG", "denied"}, "call not clean")
    require(all(type(total[k]) is int and total[k] == 1 for k in ("calls", "compared"))
            and total["wrong"] == total["denied"] == {}, "bad total")
    reported = set()
    for effect in undo["effects"]:
        require(effect["kind"] == "Change" and effect["parameter"] == "a"
                and effect["place"] in ("p.i", "p.j"), "outside declared places")
        reported.add("a." + effect["place"])
    return reported


def check(src, report, state):
    require(state == "ok", "collection: " + state)
    paths = traces(Path(src).read_bytes().decode(), {"i": 7, "j": 42})
    have = eligible(Path(report).read_bytes())
    need = {op["path"] for path in paths for op in path}
    return dict(status="MISSING" if need-have else "COVERED", eligible=True,
                missing=sorted(need-have), extra=sorted(have-need), paths=paths)


if __name__ == "__main__":
    try:
        result = check(*sys.argv[1:])
    except (KeyError, TypeError, ValueError, OSError, RecursionError) as e:
        result = dict(status="HOLD", eligible=False, reason=str(e))
    print(json.dumps(result))
    sys.exit(("COVERED", "MISSING", "HOLD").index(result["status"]))
