"""Lean declaration lookup, interactive goal inspection and exact experiments."""
import ast
import hashlib
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import urlsplit

from .language import Formula
from .process import run
from .verify import LEAN_COMMIT, LEAN_LIMITS, PIN, TACTICS


def lean_query(code):
    # Callers render only validated identifiers, closed expressions and fixed tactics.
    with tempfile.TemporaryDirectory() as tmp:
        deadline = time.monotonic()+30
        cmd = ["elan","run",PIN,"lean"]
        rc,version = run(cmd+["--version"],tmp,deadline)
        if rc or LEAN_COMMIT not in version:
            raise RuntimeError("pinned Lean unavailable")
        Path(tmp,"Inspect.lean").write_text("import Std\n"+code,encoding="utf8")
        rc,log = run(cmd+LEAN_LIMITS+["Inspect.lean"],tmp,deadline)
        return {"toolchain":PIN,"exit":rc,"log":log.strip()}


def lookup(ident):
    if not isinstance(ident,str) or len(ident)>128 or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_']*(\.[A-Za-z][A-Za-z0-9_']*)*",ident):
        raise ValueError("expected qualified Lean identifier")
    return lean_query("#check "+ident)


def find_lemmas(query,limit=12):
    """Search declaration lines in the pinned public sources. #check resolves names separately."""
    if not isinstance(query,str) or not 1 <= len(query.strip()) <= 96 or not 1 <= limit <= 100:
        raise ValueError("expected search text and a limit in 1..100")
    with tempfile.TemporaryDirectory() as tmp:
        rc,prefix = run(["elan","run",PIN,"lean","--print-prefix"],tmp,time.monotonic()+20)
    if rc:
        raise RuntimeError("unable to locate pinned Lean sources")
    root = Path(prefix.strip())/"src"/"lean"
    if not (root/"Init").is_dir():
        raise RuntimeError("Lean source tree unavailable")
    declaration = re.compile(r"(?:^|\s)(?:theorem|lemma)\s+([^\s(:]+)")
    words = query.casefold().split()
    hits = []
    for module in ("Init","Std"):
        for path in sorted((root/module).rglob("*.lean")):
            for line,text in enumerate(path.read_text(encoding="utf8").splitlines(),1):
                match = declaration.search(text)
                if match and all(w in text.casefold() for w in words):
                    rel = path.relative_to(root).as_posix()
                    hits.append({"name":match[1],"module":rel,"line":line,"excerpt":text.strip(),
                                 "url":f"https://github.com/leanprover/lean4/blob/{LEAN_COMMIT}/src/{rel}#L{line}"})
                    if len(hits) == limit:
                        return hits
    return hits


def inspect_goal(expression,tactic=None):
    target = Formula(expression).target
    if tactic is not None and tactic not in TACTICS:
        raise ValueError("unknown tactic")
    # The temporary example is only an inspection probe. An unfinished goal is expected.
    code = f"example : {target} := by\n  intro n\n  trace_state\n"
    if tactic:
        code += "  "+TACTICS[tactic]+"\n  all_goals trace_state\n"
    return lean_query(code)


def cite(store,mid,url,locator,quote):
    if urlsplit(url).scheme not in ("http","https") or not urlsplit(url).netloc:
        raise ValueError("expected source URL")
    if not locator.strip() or not quote.strip() or max(map(len,(url,locator,quote)))>8192:
        raise ValueError("source locator and excerpt required")
    entry = {"url":url,"locator":locator,"excerpt":quote,
             "sha256":hashlib.sha256(quote.encode()).hexdigest(),"method":"operator transcription"}
    with store.transaction():
        store.mission(mid)
        store.event(mid,"evidence",**entry)
    return entry


def conjecture(store,term):
    """Fit integral quadratic coefficients to three values and screen 32 samples."""
    if not isinstance(term,str) or len(term)>110:
        raise ValueError("term too long")
    # Validate using exactly the Nat grammar consumed by the verifier.
    try:
        node = ast.parse(term.strip(), mode="eval").body
    except SyntaxError as exc:
        raise ValueError("invalid Nat term") from exc
    Formula._term(node,0,True)
    values = [Formula._term(node,n,False) for n in range(32)]
    twice_a = values[2]-2*values[1]+values[0]
    a = twice_a//2
    b = values[1]-values[0]-a
    c = values[0]
    if twice_a % 2 or min(a,b,c)<0 or max(a,b,c)>65535:
        raise ValueError("no supported nonnegative integral quadratic fit")
    if any(v != a*n*n+b*n+c for n,v in enumerate(values)):
        raise ValueError("fit rejected by exact samples")
    expr = f"({ast.unparse(node)}) == {a} * n * n + {b} * n + {c}"
    mid = store.create("Polynomial identity for "+term,expr)
    with store.transaction():
        store.event(mid,"conjectured",method="finite differences",samples=values,coefficients=[a,b,c])
    return mid
