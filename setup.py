"""Embed the source revision when building a wheel or source distribution."""
from pathlib import Path
import re
import subprocess

from setuptools import setup
from setuptools.command.build_py import build_py
from setuptools.command.sdist import sdist


def stamp(folder):
    root = Path(__file__).resolve().parent
    if not (root/".git").exists():
        return  # An sdist built from Git already carries the original revision.
    try:
        commit = subprocess.check_output(["git","-c","safe.directory="+root.as_posix(),"rev-parse","HEAD"],
                                         cwd=root,stderr=subprocess.DEVNULL,text=True,timeout=3).strip()
    except (OSError,subprocess.SubprocessError):
        return
    if re.fullmatch("[a-f0-9]{40,64}",commit):
        (Path(folder)/"mathforge"/"_revision.py").write_text(f"COMMIT = '{commit}'\n",encoding="utf8")


class Build(build_py):
    def run(self):
        super().run()
        stamp(self.build_lib)


class Source(sdist):
    def make_release_tree(self,base_dir,files):
        super().make_release_tree(base_dir,files)
        stamp(base_dir)


setup(cmdclass={"build_py":Build,"sdist":Source})
