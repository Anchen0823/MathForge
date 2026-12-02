"""Freeze a seeded, separate challenge set after development without solving it."""
import argparse
import hashlib
import json
from pathlib import Path
import random

from mathforge.language import Formula

TEMPLATES = (
    "(n + {a}) * {b} == n * {b} + {c}",
    "n * {a} <= (n + {b}) * {a} and n + {b} != n",
    "n <= {a} or {b} < n",
    "(n - {a}) * {b} == n * {b} - {c}",
    "n * n + {a} <= (n + {b}) * (n + {b})",
    "n - {k} == 0",
)


def generate(seed):
    rng = random.Random(seed)
    tasks = []
    for j in range(18):
        a,b = rng.sample(range(3,22),2)
        c = a*b + (j//6)%2
        expression = TEMPLATES[j%6].format(a=a,b=b,c=c,k=rng.randrange(65,140))
        tasks.append({"id":f"H{j+1:02}","title":f"Holdout {j+1:02}","expression":Formula(expression).expression})
    return tasks


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--out",type=Path,required=True)
    args = p.parse_args()
    text = json.dumps(generate(args.seed),indent=2)+"\n"
    with args.out.open("x",encoding="utf8",newline="\n") as f:
        f.write(text)
    print(hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    main()
