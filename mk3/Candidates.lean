import Proof

theorem candidateA : ∀ m : Memory, (run undo m).mem = m := by
  intro m
  rfl

theorem candidateB : ∀ m : Memory, m.j = 0 →
    (run undo m).mem = m ∧ (run undo m).writes = [.j, .j] := by
  intro m _
  exact ⟨rfl, rfl⟩

theorem candidateC : ∀ r : Report, r .j = true →
    accepts undo r = true → r .j = true := by
  intro r assumed _
  exact assumed

theorem candidateD : RestoreAndWrite := restoration

theorem candidateE : ∀ r : Report, accepts undo r = true → r .j = true :=
  necessary

theorem candidateF : ExactCoverage accepts := coverage
