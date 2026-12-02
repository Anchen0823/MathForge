import Std
set_option autoImplicit false
theorem result : ∀ n : Nat, (((n + (1 : Nat)) * (n + (1 : Nat))) = (((((1 : Nat) * n) * n) + ((2 : Nat) * n)) + (1 : Nat))) := by
  intro n
  grind
example : ∀ n : Nat, (((n + (1 : Nat)) * (n + (1 : Nat))) = (((((1 : Nat) * n) * n) + ((2 : Nat) * n)) + (1 : Nat))) := result
#print axioms result
