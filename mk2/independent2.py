from decimal import Decimal
from pathlib import Path
import json
import re
import sys


SOURCE = re.compile(
    rb"struct P \{ i: usize, j: usize \}\n"
    rb"struct Q \{ p: P, k: usize \}\n"
    rb"fn undo\(a: ref<write,Q>\) -> unit \{ "
    rb"(?:(?P<unit>unit)|"
    rb"let w = a@p; let o = (?P<replace>replace\(w@(?P<replace_field>[ij]), usize\(0\)\)); "
    rb"(?P<store>store\(w@(?P<store_field>[ij]), o\))) \}\n"
    rb"fn main\(\) -> unit \{ unit \}\n"
)
ROW_IDENTIFIERS = {"function", "call", "calls"}


class Hold(ValueError):
    pass


def read_source(path):
    match = SOURCE.fullmatch(Path(path).read_bytes())
    if match is None:
        raise Hold("source does not have the supported fixed byte format")
    return match


def source_effects(match):
    source = match.string
    if match["unit"] is not None:
        line = source.count(b"\n", 0, match.start("unit")) + 1
        return set(), [{"operation": "unit", "line": line}]

    # w is the projection a@p. Both operations contribute a Change to the set.
    evidence = []
    for operation in ("replace", "store"):
        field = match[f"{operation}_field"].decode("ascii")
        line = source.count(b"\n", 0, match.start(operation)) + 1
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
    with Path(path).open("rb") as audit:
        for number, line in enumerate(audit, 1):
            if number > 4:
                raise Hold("audit must contain exactly four rows")
            line = line[:-2] if line.endswith(b"\r\n") else line.removesuffix(b"\n")
            if b"\r" in line:
                raise Hold(f"audit row {number}: only LF and CRLF line endings are supported")
            if not line.strip(b" \t"):
                raise Hold(f"audit row {number}: blank line")
            try:
                line_text = line.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise Hold(f"audit row {number}: invalid UTF-8") from exc
            try:
                # Decimal preserves all JSON integer tokens without int's digit limit.
                # Fraction/exponent tokens go through the separate default float parser.
                row = json.loads(
                    line_text,
                    object_pairs_hook=unique_object,
                    parse_int=Decimal,
                    parse_constant=reject_constant,
                )
            except ValueError as exc:
                raise Hold(f"audit row {number}: invalid JSON ({exc})") from exc
            except RecursionError as exc:
                raise Hold(f"audit row {number}: JSON nesting exceeds decoder capacity") from exc
            if not isinstance(row, dict):
                raise Hold(f"audit row {number}: expected an object")
            rows.append(row)
    if len(rows) != 4:
        raise Hold("audit must contain exactly four rows")
    for number, (row, key) in enumerate(zip(rows, ("function", "function", "call", "calls")), 1):
        if row.keys() & ROW_IDENTIFIERS != {key}:
            raise Hold(f"audit row {number}: expected {key} as the only row identifier")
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
    if "skipped" not in call or call["skipped"] is not None:
        raise Hold("main call: expected skipped to be present and null")
    for key in ("SUMMARY-WRONG", "denied"):
        if key in call:
            raise Hold(f"main call: {key} must be absent")
    for key in ("calls", "compared"):
        count = totals.get(key)
        if type(count) is not Decimal or count != 1:
            raise Hold(f"aggregate {key} must be the integer 1")
    if totals.get("wrong") != {} or totals.get("denied") != {}:
        raise Hold("aggregate wrong and denied must be empty objects")

    reported = set()
    for index, effect in enumerate(undo_effects, 1):
        if not isinstance(effect, dict) or effect.get("kind") != "Change":
            raise Hold(f"undo effect {index}: expected a Change object")
        parameter, place = effect.get("parameter"), effect.get("place")
        if parameter != "a":
            raise Hold(f"undo effect {index}: expected parameter a")
        if place not in ("p.i", "p.j"):
            raise Hold(f"undo effect {index}: expected relative place p.i or p.j")
        reported.add(f"{parameter}.{place}")
    return reported


def check(args):
    if len(args) != 3:
        raise Hold("usage: python3.12 mk2_check.py SOURCE AUDIT_JSONL EXECUTION_STATE")
    source, audit, execution_state = args
    if execution_state != "ok":
        raise Hold("collection execution state must be ok")

    match = read_source(source)
    reported = reported_effects(audit)
    expected, evidence = source_effects(match)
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
    except (Hold, OSError) as exc:
        result, exit_code = {"status": "HOLD", "reason": str(exc)}, 2
    print(json.dumps(result))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
