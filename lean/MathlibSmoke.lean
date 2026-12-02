import Mathlib.Data.Nat.Basic

-- Reproduce the injectivity of the positive-power map on natural numbers.
theorem result (n : Nat) (hn : n ≠ 0) : Function.Injective (fun a : Nat => a ^ n) :=
  Nat.pow_left_injective hn

example : ∀ n : Nat, n ≠ 0 → Function.Injective (fun a : Nat => a ^ n) := result
#print axioms result
