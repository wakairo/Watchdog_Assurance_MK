from pathlib import Path
import json
import re
import sys


SOURCE = re.compile(
    r"""
    \s* struct \s+ P \s* \{ \s* i \s* : \s* usize \s* , \s* j \s* : \s* usize \s* \}
    \s* struct \s+ Q \s* \{ \s* p \s* : \s* P \s* , \s* k \s* : \s* usize \s* \}
    \s* fn \s+ undo \s* \( \s* a \s* : \s* ref \s* < \s* write \s* , \s* Q \s* > \s* \)
    \s* -> \s* unit \s* \{
    \s* (?:
        (?P<unit>unit)
        |
        let \s+ w \s* = \s* a \s* @ \s* p \s* ;
        \s* let \s+ o \s* = \s*
        (?P<replace>replace \s* \( \s* w \s* @ \s* (?P<replace_field>[ij])
            \s* , \s* usize \s* \( \s* 0 \s* \) \s* \)) \s* ;
        \s* (?P<store>store \s* \( \s* w \s* @ \s* (?P<store_field>[ij])
            \s* , \s* o \s* \))
    )
    \s* \}
    \s* fn \s+ main \s* \( \s* \) \s* -> \s* unit \s* \{ \s* unit \s* \} \s*
    """,
    re.ASCII | re.VERBOSE,
)
IDENTIFIER = r"[A-Za-z_][A-Za-z_0-9]*"
PARAMETER = re.compile(IDENTIFIER)
RELATIVE_PATH = re.compile(rf"(?:{IDENTIFIER}(?:\.{IDENTIFIER})*)?")


class Hold(ValueError):
    pass


def source_effects(path):
    source = Path(path).read_text(encoding="utf-8")
    match = SOURCE.fullmatch(source)
    if match is None:
        raise Hold("source is outside the supported undo/main format")

    if match["unit"] is not None:
        line = source.count("\n", 0, match.start("unit")) + 1
        return set(), [{"operation": "unit", "line": line}]

    # w is the projection a@p. Both operations contribute a Change to the set.
    evidence = []
    for operation in ("replace", "store"):
        field = match[f"{operation}_field"]
        line = source.count("\n", 0, match.start(operation)) + 1
        evidence.append({"operation": operation, "line": line, "path": f"a.p.{field}"})
    return {write["path"] for write in evidence}, evidence


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate object key {key!r}")
        obj[key] = value
    return obj


def reject_constant(value):
    raise ValueError(f"{value} is outside JSON syntax")


def audit_rows(path):
    rows = []
    with Path(path).open(encoding="utf-8") as audit:
        for number, line in enumerate(audit, 1):
            if number > 4:
                raise Hold("audit must contain exactly four rows")
            try:
                row = json.loads(
                    line, object_pairs_hook=unique_object, parse_constant=reject_constant
                )
            except (ValueError, RecursionError) as exc:
                raise Hold(f"audit row {number}: invalid JSON ({exc})") from exc
            if not isinstance(row, dict):
                raise Hold(f"audit row {number}: expected an object")
            rows.append(row)
    if len(rows) != 4:
        raise Hold("audit must contain exactly four rows")
    return rows


def definition_effects(row, function, premises):
    if row.get("function") != function:
        raise Hold(f"expected {function} definition in its designated row")
    if row.get("collected") is not True or row.get("effects_known") is not True:
        raise Hold(f"{function}: collection and effects must both be known")
    if "unused" not in row or row["unused"] is not None:
        raise Hold(f"{function}: expected unused to be present and null")
    if row.get("premises") != premises or row.get("holds") != "always":
        raise Hold(f"{function}: unexpected premises or holds")
    effects = row.get("effects")
    if not isinstance(effects, list):
        raise Hold(f"{function}: expected effects array")
    return effects


def reported_effects(path):
    main, undo, call, totals = audit_rows(path)
    if definition_effects(main, "main", []):
        raise Hold("main: expected an empty effects array for its unit body")
    undo_effects = definition_effects(undo, "undo", [{"live to write": "a"}])
    if call.get("call") != "main" or call.get("passed") is not True:
        raise Hold("expected one successful main call")
    calls = totals.get("calls")
    if type(calls) is not int or calls != 1:
        raise Hold("aggregate call count must match the single call row")
    if totals.get("wrong") != {} or totals.get("denied") != {}:
        raise Hold("aggregate wrong and denied must be empty objects")

    reported = set()
    for index, effect in enumerate(undo_effects, 1):
        if not isinstance(effect, dict) or effect.get("kind") != "Change":
            raise Hold(f"undo effect {index}: expected a Change object")
        parameter, place = effect.get("parameter"), effect.get("place")
        if not isinstance(parameter, str) or not PARAMETER.fullmatch(parameter):
            raise Hold(f"undo effect {index}: invalid parameter name")
        if not isinstance(place, str) or not RELATIVE_PATH.fullmatch(place):
            raise Hold(f"undo effect {index}: invalid relative place")
        reported.add(f"{parameter}.{place}" if place else parameter)
    return reported


def check(args):
    if len(args) != 3:
        raise Hold("usage: python3.12 mk2_check.py SOURCE AUDIT_JSONL EXECUTION_STATE")
    source, audit, execution_state = args
    if execution_state != "ok":
        raise Hold("collection execution state must be ok")

    expected, evidence = source_effects(source)
    reported = reported_effects(audit)
    missing = sorted(expected - reported)
    return {
        "status": "MISSING" if missing else "COVERED",
        "missing": missing,
        "extra": sorted(reported - expected),
        "evidence": evidence,
        "reason": (
            "required Change locations are absent from the undo definition"
            if missing
            else "all required Change locations are reported in the undo definition"
        ),
    }, int(bool(missing))


def main():
    try:
        result, exit_code = check(sys.argv[1:])
    except (ValueError, OSError) as exc:
        result, exit_code = {"status": "HOLD", "reason": str(exc)}, 2
    print(json.dumps(result))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())

