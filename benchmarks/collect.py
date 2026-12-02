"""One bounded subscription call for the public development set."""
import argparse
import json
import re
from pathlib import Path
import time

from mathforge.adapter import FIELDS, object_schema, request
from mathforge.language import Formula
from mathforge.verify import TACTICS, digest

ROOT = Path(__file__).resolve().parent


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("out",type=Path)
    cli.add_argument("--tasks",type=Path,default=ROOT/"dev.json")
    args = cli.parse_args()
    tasks = json.loads(args.tasks.read_text(encoding="utf8"))
    inputs = []
    for t in tasks:
        if not isinstance(t["id"],str) or not re.fullmatch("[A-Za-z0-9_-]{1,40}",t["id"]):
            raise ValueError("invalid benchmark identifier")
        inputs.append({"id":t["id"],"expression":Formula(t["expression"]).expression})
    if len({t["id"] for t in inputs}) != len(inputs):
        raise ValueError("duplicate benchmark identifier")
    fields = {k: FIELDS[k] for k in ["route", "review", "tactic"]}
    fields["parts"] = {"type": "array", "items": {"type": "string", "enum": list(TACTICS)}}
    schema = object_schema({t["id"]: object_schema(fields) for t in tasks})
    prompt = ("No tools. For each development research mission, act as planner (route), critic "
              "(keep/prune), and prover (tactic). Each expression is universally quantified over "
              "n : Nat. Always split a top-level conjunction into its parts and give one tactic per "
              "part. Otherwise give empty parts. Counterexample enumerates 0..63. Tactics are Lean 4 "
              "Std rfl/simp/omega/decide, Nat.add_comm, Nat.mul_comm, simp +arith, or simp with "
              "Nat.mul_comm, Nat.mul_add, Nat.add_mul. Use counterexample for false conjectures.\n"
              + json.dumps(inputs, ensure_ascii=False))
    started = time.monotonic()
    proposals = request(prompt, schema, started + 300)
    result = {"adapter": "codex-cli", "authentication": "ChatGPT", "usage": "unknown",
              "seconds": round(time.monotonic()-started, 2), "prompt": prompt,
              "set_hash": digest(json.dumps(tasks, sort_keys=True)), "proposals": proposals}
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
