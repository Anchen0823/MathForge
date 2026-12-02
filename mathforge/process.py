"""Bounded subprocesses with process-tree cleanup."""
import os
import signal
import subprocess
import time


class Interrupted(RuntimeError):
    pass


def run(args, cwd, deadline, stop=lambda: False, stdin=None, env=None):
    timeout = deadline - time.monotonic()
    if timeout <= 0:
        raise TimeoutError("wall-time exhausted")
    try:
        proc = subprocess.Popen(args, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                start_new_session=os.name != "nt", env=env)
    except OSError as exc:
        raise RuntimeError(f"unable to start {args[0]}") from exc
    try:
        while True:
            if stop():
                raise Interrupted("stop requested or lease lost")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("wall-time exhausted")
            try:
                output, _ = proc.communicate(stdin, timeout=min(1, remaining))
                return proc.returncode, output
            except subprocess.TimeoutExpired:
                stdin = None
    finally:
        if proc.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
            else:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            proc.kill()
            proc.communicate()
