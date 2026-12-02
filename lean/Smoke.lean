import Std
theorem smoke : (1 : Nat) + 1 = 2 := by decide
example : 1 + 1 = (2 : Nat) := smoke
#print axioms smoke
