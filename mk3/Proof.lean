import Spec

-- Only inspect the source locations, independently of memory and trace.
def accepts : Body → Report → Bool
  | .skip, _ => true
  | .pair x y, r => r x && r y

theorem restoration : RestoreAndWrite := by
  intro m
  exact ⟨rfl, rfl⟩

theorem coverage : ExactCoverage accepts := by
  intro b m r
  cases b with
  | skip => simp [accepts, run]
  | pair x y =>
    cases x <;> cases y <;> simp [accepts, run, replaceAt, writeAt]

theorem necessary (r : Report) (h : accepts undo r = true) :
    r .j = true := by
  exact (coverage undo ⟨0, 0⟩ r).mp h .j (by decide)

theorem noChangeInValue : (run undo ⟨0, 0⟩).writes = [.j, .j] := rfl

#print axioms restoration
#print axioms coverage
#print axioms necessary
#print axioms noChangeInValue
