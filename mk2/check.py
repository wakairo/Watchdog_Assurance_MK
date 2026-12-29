"""Inspect the fixed small-case format. Stdout is a verdict, not a proof."""
import json
import sys
from pathlib import Path
from reference import traces


def unique(items):
    obj = dict(items)
    if len(items) != len(obj):
        raise ValueError("duplicate key")
    return obj


def require(test, reason):
    if not test:
        raise ValueError(reason)


def inspect(source, raw):
    paths = traces(source, {"i": 7, "j": 42})
    required = {event["path"] for path in paths for event in path}
    rows = [json.loads(line, object_pairs_hook=unique) for line in raw.splitlines()]
    require(len(rows) == 4 and all(type(x) is dict for x in rows), "incomplete envelope")
    defs = rows[:2]
    require(sorted(x["function"] for x in defs) == ["main", "undo"]
            and all("function" not in x for x in rows[2:]), "definition identity")
    call, end = rows[2:]
    require(call["call"] == "main" and call["passed"] is True
            and type(end["calls"]) is int and end["calls"] == 1
            and end["wrong"] == end["denied"] == {}, "audit incomplete")
    row, = [x for x in defs if x["function"] == "undo"]
    require(row["collected"] is True and row["unused"] is None
            and row["effects_known"] is True and row["holds"] == "always"
            and row["premises"] == [{"live to write": "a"}], "unknown or changed premise")
    require(type(row["effects"]) is list, "bad effects")
    reported = set()
    for e in row["effects"]:
        require(e["kind"] == "Change" and e["parameter"] == "a"
                and e["place"] in ("p.i", "p.j"), "outside effect vocabulary")
        reported.add("a." + e["place"])
    missing = required - reported
    return dict(status="MISSING" if missing else "COVERED", missing=sorted(missing),
                extra=sorted(reported-required), paths=paths)


def judge(source, raw, outcome):
    # Process outcomes are supplied by the collector, never inferred from empty output.
    if outcome != "ok":
        return dict(status="HOLD", reason=outcome)
    try:
        return inspect(source, raw)
    except (KeyError, TypeError, ValueError, RecursionError) as error:
        return dict(status="HOLD", reason=str(error))


if __name__ == "__main__":
    src, report, outcome = sys.argv[1:]
    result = judge(Path(src).read_bytes().decode("utf8"), Path(report).read_bytes(), outcome)
    print(json.dumps(result, ensure_ascii=False))
    sys.exit({"COVERED": 0, "MISSING": 1, "HOLD": 2}[result["status"]])
