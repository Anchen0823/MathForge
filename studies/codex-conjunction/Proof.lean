import Std
set_option autoImplicit false
theorem result_0 : ∀ n : Nat, ((n + (0 : Nat)) = n) := by
  intro n
  rfl
theorem result_1 : ∀ n : Nat, (n < (n + (1 : Nat))) := by
  intro n
  omega
theorem result_bridge (h0 : ∀ n : Nat, ((n + (0 : Nat)) = n)) (h1 : ∀ n : Nat, (n < (n + (1 : Nat)))) : ∀ n : Nat, (((n + (0 : Nat)) = n) ∧ (n < (n + (1 : Nat)))) := fun n => ⟨h0 n, h1 n⟩
theorem result : ∀ n : Nat, (((n + (0 : Nat)) = n) ∧ (n < (n + (1 : Nat)))) := result_bridge result_0 result_1
example : ∀ n : Nat, (((n + (0 : Nat)) = n) ∧ (n < (n + (1 : Nat)))) := result
#print axioms result
