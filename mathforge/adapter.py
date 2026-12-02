"""Role-specific, structured proposals via a ChatGPT-authenticated Codex CLI."""
import json
import os
from pathlib import Path
import tempfile
import time

from .process import run
from .verify import TACTICS

PLANS = ["direct", "split", "counterexample"]
ROLES = {"planner": ("route", PLANS), "critic": ("review", ["keep", "prune"]),
         "prover": ("tactic", list(TACTICS))}
FIELDS = {k: {"type": "string", "enum": values} for k, values in ROLES.values()}


def classify(log):
    s = log.lower()
    for category, markers in [
        ("quota", ("usage limit", "quota exceeded", "rate limit", "429 too many")),
        ("authentication", ("401 unauthorized", "not logged in", "invalid api key")),
        ("network", ("request timed out", "connection refused", "failed to connect"))]:
        if any(marker in s for marker in markers):
            return category
    return "executor failure"


def request(prompt, schema, deadline, stop=lambda: False):
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "APPDATA", "LOCALAPPDATA", "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATHEXT",
        "HOME", "USERPROFILE", "LANG", "CODEX_HOME", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY",
        "SYSTEMDRIVE", "COMSPEC"}}
    with tempfile.TemporaryDirectory() as tmp:
        rc, login = run(["codex", "login", "status"], tmp, deadline, stop, env=env)
        if rc or "logged in using chatgpt" not in login.lower():
            raise RuntimeError("authentication: ChatGPT subscription login required")
        path = Path(tmp)
        (path / "schema.json").write_text(json.dumps(schema), encoding="utf-8")
        cmd = ["codex", "-a", "never", "exec", "--ignore-user-config", "-s", "read-only",
               "--ephemeral", "--skip-git-repo-check", "--output-schema", "schema.json",
               "-o", "answer.json", "-"]
        rc, log = run(cmd, tmp, deadline, stop, stdin=prompt, env=env)
        if rc or not (path / "answer.json").is_file():
            raise RuntimeError("codex: " + classify(log))
        return json.loads((path / "answer.json").read_text(encoding="utf-8-sig"))


def object_schema(fields):
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


def sketch(formula, deadline, stop):
    fields = {**FIELDS, "parts":{"type":"array","items":FIELDS["tactic"]}}
    children = [f.expression for f in formula.children()]
    context = {"target":formula.target,"conjuncts":children,"methods":TACTICS}
    prompt = ("Use no tools. Plan, critique, and propose a Lean proof for the frozen goal. "
              "Choose split on a top-level conjunction, counterexample for a false target, "
              "otherwise direct. Review whether to keep that ROUTE, including useful refutations. "
              "Return a root tactic and one tactic per listed conjunct. Context: "+json.dumps(context))
    result = request(prompt,object_schema(fields),min(deadline,time.monotonic()+240),stop)
    if not isinstance(result,dict) or set(result)!=set(fields):
        raise ValueError("invalid research sketch")
    for field, values in ROLES.values():
        if result[field] not in values:
            raise ValueError("invalid sketch "+field)
    if not isinstance(result["parts"],list) or len(result["parts"])!=len(children) or any(
        not isinstance(t,str) or t not in TACTICS for t in result["parts"]
    ):
        raise ValueError("invalid sketch subproofs")
    return result


def propose(role, context, deadline, stop):
    field, values = ROLES[role]
    prompt = ("You are the " + role + " for a Lean 4 research mission. Use no tools. "
              "Choose one listed action. All formulas quantify over n : Nat. split constructs "
              "conjunctions; counterexample searches n=0..63. For critic, keep a viable plan. "
              "For prover, select a tactic for the current goal. Context: " +
              json.dumps(context, ensure_ascii=False))
    result = request(prompt, object_schema({field: FIELDS[field]}), min(deadline,time.monotonic()+240), stop)
    if not isinstance(result, dict) or set(result) != {field} or result[field] not in values:
        raise ValueError("invalid model decision")
    return result[field]
