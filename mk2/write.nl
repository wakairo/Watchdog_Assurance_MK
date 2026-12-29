struct P { i: usize, j: usize }
struct Q { p: P, k: usize }
fn undo(a: ref<write,Q>) -> unit { let w = a@p; let o = replace(w@j, usize(0)); store(w@j, o) }
fn main() -> unit { unit }
