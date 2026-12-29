"""Small closed source fragment. No import from the compiler, audit or harness."""
import re

PREFIX = ("struct P { i: usize, j: usize }\nstruct Q { p: P, k: usize }\n"
          "fn undo(a: ref<write,Q>) -> unit { ")
SUFFIX = " }\nfn main() -> unit { unit }\n"


def traces(source, initial):
    """Enumerate the supported paths. Log each write even if it changes no bits."""
    if not source.startswith(PREFIX) or not source.endswith(SUFFIX):
        raise ValueError("outside source fragment")
    body = source[len(PREFIX):-len(SUFFIX)]
    if body == "unit":
        return [[]]
    m = re.fullmatch(r"let w = a@p; let o = replace\(w@([ij]), usize\(0\)\); store\(w@([ij]), o\)", body)
    if not m:
        raise ValueError("outside source fragment")
    first, second = m.groups()
    memory = dict(initial)
    old = memory[first]
    events = []
    for op, field, value in (("replace", first, 0), ("store", second, old)):
        events.append(dict(op=op, offset=source.index(op+"("), path="a.p."+field,
                           before=memory[field], after=value))
        memory[field] = value
    return [events]
