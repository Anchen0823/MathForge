"""Check a trusted public Mathlib theorem using an already installed, pinned cache."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time

from mathforge.process import run
from mathforge.verify import LEAN_COMMIT, LEAN_LIMITS, PIN, audit, digest

REV = "0df444a360eaa60ab8c11dca51a86af692955474"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--packages",type=Path,default=Path("lean/.lake/packages"))
    p.add_argument("--out",type=Path,required=True)
    args = p.parse_args()
    packages = args.packages.resolve()
    mathlib = packages/"mathlib"
    manifest = json.loads((mathlib/"lake-manifest.json").read_text(encoding="utf8"))
    revisions = {entry["name"]:entry["rev"] for entry in manifest["packages"] if entry["type"]=="git"}
    revisions["mathlib"] = REV
    deadline = time.monotonic()+120
    paths = []
    for name,expected in revisions.items():
        pkg = packages/name
        rc,actual = run(["git","-c","safe.directory="+pkg.as_posix(),"rev-parse","HEAD"],pkg,deadline)
        if rc or actual.strip()!=expected:
            raise RuntimeError("mismatched checkout: "+name)
        paths.append(str(pkg/".lake"/"build"/"lib"/"lean"))
    src = (Path(__file__).resolve().parents[1]/"lean"/"MathlibSmoke.lean").read_text(encoding="utf8")
    obj = mathlib/".lake/build/lib/lean/Mathlib/Data/Nat/Basic.olean"
    env = {**os.environ,"LEAN_PATH":os.pathsep.join(paths)}
    runs = []
    for _ in range(2):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = ["elan","run",PIN,"lean"]
            rc,version = run(cmd+["--version"],tmp,deadline)
            if rc or LEAN_COMMIT not in version:
                raise RuntimeError("mismatched Lean toolchain")
            Path(tmp,"Smoke.lean").write_text(src,encoding="utf8")
            rc,log = run(cmd+LEAN_LIMITS+["Smoke.lean"],tmp,deadline,env=env)
            if rc:
                raise RuntimeError(log)
            axioms = audit(log)
            runs.append(log.strip())
    record = {"compiler":version.strip(),"sources":revisions,"axioms":axioms,"source_hash":digest(src),
              "module_sha256":hashlib.sha256(obj.read_bytes()).hexdigest(),"clean_runs":runs,
              "source_url":"https://github.com/leanprover-community/mathlib4/blob/"+REV+"/Mathlib/Data/Nat/Basic.lean#L67"}
    args.out.write_text(json.dumps(record,indent=2),encoding="utf8")
    print(json.dumps(axioms))


if __name__ == "__main__":
    main()
