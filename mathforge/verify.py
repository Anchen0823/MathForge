"""Trusted renderer and reproducible, fail-closed verification."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from .language import Formula
from .process import run

PIN = "leanprover/lean4:v4.33.1"
LEAN_COMMIT = "819816b2e0a3bf405af45ae5c7af2491d8f5bee6"
ALLOW = frozenset({"propext", "Classical.choice", "Quot.sound"})
LEAN_LIMITS = ["-j1", "-M2048", "-T200000"]
TACTICS = {"rfl": "rfl", "simp": "simp", "omega": "omega", "decide": "decide",
           "commute_add": "exact Nat.add_comm _ _", "commute_mul": "exact Nat.mul_comm _ _",
           "simp_arith": "simp +arith", "simp_mul": "simp [Nat.mul_comm, Nat.mul_add, Nat.add_mul]",
           "grind": "grind"}


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def declaration(formula, proof, name="result", depth=0):
    if depth > 12 or not isinstance(proof, dict):
        raise ValueError("invalid proof structure")
    if set(proof) == {"tactic"} and isinstance(proof["tactic"], str) and proof["tactic"] in TACTICS:
        options = "set_option linter.unusedSimpArgs false in\n" if proof["tactic"] == "simp_mul" else ""
        return options + f"theorem {name} : {formula.target} := by\n  intro n\n  {TACTICS[proof['tactic']]}\n"
    if set(proof) != {"parts"} or not isinstance(proof["parts"], list):
        raise ValueError("unknown proof constructor")
    children = formula.children()
    if not children or len(children) != len(proof["parts"]):
        raise ValueError("split does not match frozen goal")
    defs, params, args = [], [], []
    for i, (child, sub) in enumerate(zip(children, proof["parts"])):
        label = f"{name}_{i}"
        defs.append(declaration(child, sub, label, depth + 1))
        params.append(f"(h{i} : {child.target})")
        args.append(f"h{i} n")
    bridge = f"theorem {name}_bridge {' '.join(params)} : {formula.target} := fun n => ⟨{', '.join(args)}⟩\n"
    refs = " ".join(f"{name}_{i}" for i in range(len(children)))
    return "".join(defs) + bridge + f"theorem {name} : {formula.target} := {name}_bridge {refs}\n"


def source(formula, proof):
    target = formula.target
    if isinstance(proof, dict) and set(proof) == {"witness"}:
        k = proof["witness"]
        if type(k) is not int or not 0 <= k <= 65535:
            raise ValueError("invalid Nat witness")
        body = formula.render().replace("n", str(k))
        target = f"¬ ({target})"
        decl = f"theorem result : {target} := by\n  intro h\n  exact (by decide : ¬ {body}) (h {k})\n"
    else:
        decl = declaration(formula, proof)
    return "import Std\nset_option autoImplicit false\n" + decl + f"example : {target} := result\n#print axioms result\n"


class Rejected(ValueError):
    pass


def audit(log):
    if log.strip() == "'result' does not depend on any axioms":
        return []
    match = re.fullmatch(r"'result' depends on axioms:\s*\[([^\[\]]+)\]", log.strip())
    if not match:
        raise Rejected("missing or ambiguous axiom report: " + log[:3000])
    axioms = {s.strip() for s in match[1].split(",")}
    if not axioms <= ALLOW:
        raise Rejected("unapproved axioms: " + ", ".join(sorted(axioms - ALLOW)))
    return sorted(axioms)


def verify(expression, proof, deadline, stop=lambda: False):
    formula = Formula(expression)
    code = source(formula, proof)
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "WINDIR", "PATH", "HOME", "USERPROFILE", "TEMP", "TMP", "ELAN_HOME",
        "LOCALAPPDATA", "APPDATA", "LANG", "SYSTEMDRIVE"}}
    cmd = ["elan", "run", PIN, "lean"]
    logs = []
    for _ in range(2):
        with tempfile.TemporaryDirectory() as tmp:
            if not logs:
                rc, version = run(cmd + ["--version"], tmp, deadline, stop, env=env)
                if rc or LEAN_COMMIT not in version:
                    raise RuntimeError("missing or mismatched pinned Lean: " + version[:300])
            Path(tmp, "Proof.lean").write_text(code, encoding="utf-8")
            rc, log = run(cmd + LEAN_LIMITS + ["Proof.lean"], tmp, deadline, stop, env=env)
            if rc:
                if any(msg in log.lower() for msg in ("excessive memory consumption","out of memory",
                                                       "maximum number of heartbeats","maximum heartbeats")):
                    raise RuntimeError("Lean resource limit: " + log[:500])
                if "Proof.lean:" not in log:
                    raise RuntimeError("Lean infrastructure failure: " + log[:500])
                raise Rejected(log[:3000])
            axioms = audit(log)
            logs.append(log.strip())
    try:
        repo = Path(__file__).resolve().parent.parent
        if not (repo / ".git").exists():
            raise OSError("installed distribution without checkout")
        commit = subprocess.check_output(["git", "-c", "safe.directory="+repo.as_posix(), "rev-parse", "HEAD"], cwd=repo,
                                         stderr=subprocess.DEVNULL, timeout=3, text=True).strip()
    except (OSError, subprocess.SubprocessError):
        try:
            from ._revision import COMMIT as commit
        except ImportError:
            commit = None
    return {"schema": 1, "status": "refuted" if "witness" in proof else "verified",
            "expression": formula.expression, "target": formula.target, "target_hash": digest(formula.target),
            "proof": proof, "source": code, "source_hash": digest(code), "toolchain": PIN,
            "compiler": version.strip(), "limits":LEAN_LIMITS, "git_commit": commit,
            "verifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "allowed_axioms": sorted(ALLOW),
            "axioms": axioms, "clean_runs": logs}
