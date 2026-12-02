# Polynomial identity for (n + 1) * (n + 1)

Mission `f878a19d9a154ddb` · verified · local · tasks 2/32

## Research graph

```mermaid
flowchart TD
  C1["(n + 1) * (n + 1) == 1 * n * n + 2 * n + 1 (verified)"]
  C1 --> R1{"candidate-3a80d4bac5e60c3e (closed)"}
```

## Certificates

- `∀ n : Nat, (((n + (1 : Nat)) * (n + (1 : Nat))) = (((((1 : Nat) * n) * n) + ((2 : Nat) * n)) + (1 : Nat)))` · verified · `3a80d4bac5e60c3e575b899da95362cc4ef085dc1805236e2e26ab80ba4698e6` · axioms ['Classical.choice', 'Quot.sound', 'propext'] · proof `{"tactic": "grind"}`

## Event log

- 1 · claim.open · `{"claim": 1, "expr": "(n + 1) * (n + 1) == 1 * n * n + 2 * n + 1"}`
- 2 · queued · `{"task": 1, "claim": 1, "stage": "plan"}`
- 3 · created · `{"root": 1, "budget": 32, "adapter": "local"}`
- 4 · conjectured · `{"method": "finite differences", "samples": [1, 4, 9, 16, 25, 36, 49, 64, 81, 100, 121, 144, 169, 196, 225, 256, 289, 324, 361, 400, 441, 484, 529, 576, 625, 676, 729, 784, 841, 900, 961, 1024], "coefficients": [1, 2, 1]}`
- 5 · evidence · `{"url": "https://github.com/leanprover/lean4/tree/819816b2e0a3bf405af45ae5c7af2491d8f5bee6/src/Init/Data/Nat", "locator": "Lean declaration Nat.add_mul via #check", "excerpt": "Nat.add_mul", "sha256": "dbc89451fc22b53531a6117a1caa9865959ad040c3ccd11507d1a35f8e64e2c9", "method": "operator transcription"}`
- 6 · route.proposed · `{"route": 1, "children": []}`
- 7 · queued · `{"task": 2, "claim": 1, "stage": "review"}`
- 8 · candidate.submitted · `{"claim": 1, "route": 1, "origin": "operator", "fingerprint": "3a80d4bac5e60c3e575b899da95362cc4ef085dc1805236e2e26ab80ba4698e6"}`
- 9 · leased · `{"task": 2, "token": "a1d467b3cfde497e8a6b7ba2d5c1e7c4"}`
- 10 · running · `{"task": 2}`
- 11 · completed · `{"task": 2, "status": "completed", "detail": {"review": "keep"}}`
- 12 · route.active · `{"route": 1}`
- 13 · queued · `{"task": 3, "claim": 1, "stage": "solve"}`
- 14 · leased · `{"task": 3, "token": "e068c1c1926647ba858c28d990a0fd2c"}`
- 15 · running · `{"task": 3}`
- 16 · completed · `{"task": 3, "status": "completed", "detail": {"source_hash": "3a80d4bac5e60c3e575b899da95362cc4ef085dc1805236e2e26ab80ba4698e6", "proof": {"tactic": "grind"}}}`
- 17 · route.closed · `{"route": 1}`
- 18 · claim.verified · `{"claim": 1, "source_hash": "3a80d4bac5e60c3e575b899da95362cc4ef085dc1805236e2e26ab80ba4698e6"}`
