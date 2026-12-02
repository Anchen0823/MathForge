# Additive identity and strict successor

Mission `e80aaafb10a948d6` · verified · codex-batch · tasks 9/32

## Research graph

```mermaid
flowchart TD
  C1["n + 0 == n and n < n + 1 (verified)"]
  C2["n + 0 == n (verified)"]
  C3["n < n + 1 (verified)"]
  C1 --> R1{"split (closed)"}
  R1 --> C2
  R1 --> C3
  C2 --> R2{"direct (closed)"}
  C3 --> R3{"direct (closed)"}
```

## Certificates

- `∀ n : Nat, (((n + (0 : Nat)) = n) ∧ (n < (n + (1 : Nat))))` · verified · `482a761cbc69c11e19824353742f1ca2f39ec735ddb302af336e757390775aa8` · axioms ['Quot.sound', 'propext'] · proof `{"parts": [{"tactic": "rfl"}, {"tactic": "omega"}]}`
- `∀ n : Nat, ((n + (0 : Nat)) = n)` · verified · `e9547f6855c69128cef82dc52f20f0ce95601257c7bfe28e3553898c301e978b` · axioms [] · proof `{"tactic": "rfl"}`
- `∀ n : Nat, (n < (n + (1 : Nat)))` · verified · `58e12f0300fe0bc4b41067dd141e4e990d62eb49a883365adfbf7ee875fb9907` · axioms ['Quot.sound', 'propext'] · proof `{"tactic": "omega"}`

## Event log

- 1 · claim.open · `{"claim": 1, "expr": "n + 0 == n and n < n + 1"}`
- 2 · queued · `{"task": 1, "claim": 1, "stage": "plan"}`
- 3 · created · `{"root": 1, "budget": 32, "adapter": "codex-batch"}`
- 4 · leased · `{"task": 1, "token": "5247705422c840529de6f4eafc9ea906"}`
- 5 · running · `{"task": 1}`
- 6 · completed · `{"task": 1, "status": "completed", "detail": {"route": "split", "model_proposal": {"route": "split", "review": "keep", "tactic": "simp", "parts": ["rfl", "omega"]}}}`
- 7 · claim.open · `{"claim": 2, "expr": "n + 0 == n"}`
- 8 · queued · `{"task": 2, "claim": 2, "stage": "plan"}`
- 9 · claim.open · `{"claim": 3, "expr": "n < n + 1"}`
- 10 · queued · `{"task": 3, "claim": 3, "stage": "plan"}`
- 11 · route.proposed · `{"route": 1, "children": [2, 3]}`
- 12 · queued · `{"task": 4, "claim": 1, "stage": "review"}`
- 13 · leased · `{"task": 4, "token": "dcfc5d08b19f4ef48fb3add2fda29500"}`
- 14 · running · `{"task": 4}`
- 15 · leased · `{"task": 2, "token": "e5c63bd19ba7466590adb3098554bf18"}`
- 16 · running · `{"task": 2}`
- 17 · completed · `{"task": 2, "status": "completed", "detail": {"route": "direct"}}`
- 18 · route.proposed · `{"route": 2, "children": []}`
- 19 · queued · `{"task": 5, "claim": 2, "stage": "review"}`
- 20 · leased · `{"task": 5, "token": "e6b92a7bdf374cc4826e9cdf366f96ca"}`
- 21 · running · `{"task": 5}`
- 22 · completed · `{"task": 4, "status": "completed", "detail": {"review": "keep"}}`
- 23 · route.active · `{"route": 1}`
- 24 · leased · `{"task": 3, "token": "7a4c792d764f4b348693fbd00cf822d7"}`
- 25 · running · `{"task": 3}`
- 26 · completed · `{"task": 3, "status": "completed", "detail": {"route": "direct"}}`
- 27 · route.proposed · `{"route": 3, "children": []}`
- 28 · queued · `{"task": 6, "claim": 3, "stage": "review"}`
- 29 · leased · `{"task": 6, "token": "9f15246b65674ba29e1958034bc9b244"}`
- 30 · running · `{"task": 6}`
- 31 · completed · `{"task": 5, "status": "completed", "detail": {"review": "keep"}}`
- 32 · route.active · `{"route": 2}`
- 33 · queued · `{"task": 7, "claim": 2, "stage": "solve"}`
- 34 · leased · `{"task": 7, "token": "5795a36f04ca4a2aa5748db3778cf885"}`
- 35 · running · `{"task": 7}`
- 36 · completed · `{"task": 6, "status": "completed", "detail": {"review": "keep"}}`
- 37 · route.active · `{"route": 3}`
- 38 · queued · `{"task": 8, "claim": 3, "stage": "solve"}`
- 39 · leased · `{"task": 8, "token": "cf71b0ed41594f4db4ed357ba17a1fd1"}`
- 40 · running · `{"task": 8}`
- 41 · completed · `{"task": 7, "status": "completed", "detail": {"source_hash": "e9547f6855c69128cef82dc52f20f0ce95601257c7bfe28e3553898c301e978b", "proof": {"tactic": "rfl"}}}`
- 42 · route.closed · `{"route": 2}`
- 43 · claim.verified · `{"claim": 2, "source_hash": "e9547f6855c69128cef82dc52f20f0ce95601257c7bfe28e3553898c301e978b"}`
- 44 · completed · `{"task": 8, "status": "completed", "detail": {"source_hash": "58e12f0300fe0bc4b41067dd141e4e990d62eb49a883365adfbf7ee875fb9907", "proof": {"tactic": "omega"}}}`
- 45 · route.closed · `{"route": 3}`
- 46 · claim.verified · `{"claim": 3, "source_hash": "58e12f0300fe0bc4b41067dd141e4e990d62eb49a883365adfbf7ee875fb9907"}`
- 47 · queued · `{"task": 9, "claim": 1, "stage": "bridge"}`
- 48 · leased · `{"task": 9, "token": "2c2cc9243d954e1a8e67dffbab1692ed"}`
- 49 · running · `{"task": 9}`
- 50 · completed · `{"task": 9, "status": "completed", "detail": {"source_hash": "482a761cbc69c11e19824353742f1ca2f39ec735ddb302af336e757390775aa8", "proof": {"parts": [{"tactic": "rfl"}, {"tactic": "omega"}]}}}`
- 51 · route.closed · `{"route": 1}`
- 52 · claim.verified · `{"claim": 1, "source_hash": "482a761cbc69c11e19824353742f1ca2f39ec735ddb302af336e757390775aa8"}`
