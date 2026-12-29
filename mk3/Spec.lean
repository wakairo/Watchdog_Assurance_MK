-- MK3. The two fields of a.p are the only possible locations.
inductive Field where
  | i | j
  deriving DecidableEq

structure Memory where
  i : Nat
  j : Nat

inductive Body where
  | skip
  | pair (first second : Field)

def undo : Body := .pair .j .j

structure State where
  mem : Memory
  writes : List Field

def readAt (m : Memory) : Field → Nat
  | .i => m.i
  | .j => m.j

def writeAt (s : State) (f : Field) (n : Nat) : State :=
  let updated := match f with
    | .i => { s.mem with i := n }
    | .j => { s.mem with j := n }
  ⟨updated, s.writes ++ [f]⟩

def replaceAt (s : State) (f : Field) (n : Nat) : Nat × State :=
  (readAt s.mem f, writeAt s f n)

def run (b : Body) (m : Memory) : State :=
  let s : State := ⟨m, []⟩
  match b with
  | .skip => s
  | .pair x y =>
    let (old, mid) := replaceAt s x 0
    writeAt mid y old

-- A normalized may-set, after external checks of evidence eligibility.
abbrev Report := Field → Bool

def RestoreAndWrite : Prop :=
  ∀ m : Memory, (run undo m).mem = m ∧ (run undo m).writes = [.j, .j]

def ExactCoverage (check : Body → Report → Bool) : Prop :=
  ∀ (b : Body) (m : Memory) (r : Report),
    check b r = true ↔ ∀ f ∈ (run b m).writes, r f = true
