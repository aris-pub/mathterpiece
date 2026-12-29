"""Compares mathterpiece/middle/latex.py with MathJax 3.2.2 on random strings of LaTeX, and prints
each string on which they differ. Run: uv run python scripts/latex_compare.py [COUNT] [SEED]"""

import json
import random
import subprocess
import sys
from collections import Counter
from pathlib import Path

from mathterpiece.middle.latex import _table, latex_problem

ROOT = Path(__file__).parent.parent
count = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
table = _table()
macros, envs = list(table["macros"]), list(table["environments"])
COMMON = r"""\frac \sqrt \sum \int \left \right \middle \big \text \mathrm \mathop \limits \nolimits \overset
    \underset \underbrace \overline \hat \begin{matrix} \end{matrix} \begin{cases} \end{cases} \\ & \over
    \begin{aligned} \end{aligned} \operatorname \mathbf \sin \lim \prime \not \dots \displaystyle \color
    \textcolor \boxed \phantom \hspace \tag \label \cr \hline \newcommand \def \binom \term \cancel""".split()
ATOMS = ["x", "1", "12", "+", "=", ",", "(", ")", "[", "]", "|", " ", "'", "^", "_", "^", "_", "{", "}"]
ARGS = ["{x}", "{a+b}", "{1}", "{2em}", "[l]", "[2]", "[1em]", "{red}", "{\\foo}", "{}", "{cc}", "2pt", "{x^2}"]


def piece(depth: int) -> str:
    k = rng.random()
    if k < 0.30:
        return rng.choice(ATOMS)
    if k < 0.45:
        return rng.choice(ARGS)
    if k < 0.60 and depth < 3:
        return "{" + text(depth + 1) + "}"
    if k < 0.66 and depth < 2:
        env = rng.choice(envs)
        return f"\\begin{{{env}}}{rng.choice(['', '{cc}', '{2}', '[c]', '{1em}'])}{text(depth + 1)}\\end{{{env}}}"
    if k < 0.85:
        c = rng.choice(COMMON)
        return c + (" " if c[-1].isalpha() else "")
    name = rng.choice(macros)
    arguments = "".join(rng.choice(ARGS) for _ in range(rng.choice([0, 1, 1, 2, 2, 3])))
    return "\\" + name + arguments + " "


def text(depth: int = 0) -> str:
    return "".join(piece(depth) for _ in range(rng.choice([1, 1, 2, 2, 3, 4, 6])))


# Each command and each environment with a few arguments, and then random strings.
cases = [f"x \\{m}{a} y" for m in macros for a in ("", "{x}", "{x}{y}", "{x}{y}{z}", "[a]{x}{y}", "(x)", "{2em}{1}{1em}")]
cases += [f"\\begin{{{e}}}{a}x & y \\\\ z\\end{{{e}}}" for e in envs for a in ("", "{cc}", "[c]", "{2}", "[c]{2}", "{1em}")]
cases += [f"\\{m}{s}" for m in macros for s in ("^2", "_2^2", "\\limits_2", "{x}^2^2", "{x}{y}^2", "{x}{y}{z}_1")]
cases += [text() for _ in range(count)]
theirs = json.loads(
    subprocess.run(
        ["node", str(ROOT / "scripts/latex_verdicts.cjs")],
        input=json.dumps(cases), capture_output=True, text=True, check=True,
    ).stdout
)
differ, kinds = [], Counter()
for case, their in zip(cases, theirs, strict=True):
    try:
        ours = latex_problem(case)
    except Exception as e:
        ours = f"CRASH {type(e).__name__} {e}"
    if (ours is None) != (their is None) or ours and ours.startswith("CRASH"):
        differ.append((case, their, ours))
        kinds[(str(their)[:40], str(ours)[:50])] += 1
print(len(cases), "strings,", sum(t is None for t in theirs), "that can be typeset,", len(differ), "differ")
for kind, n in kinds.most_common(25):
    example = min((c for c, t, o in differ if (str(t)[:40], str(o)[:50]) == kind), key=len)
    print(f"{n:5} MathJax: {kind[0]} | here: {kind[1]} | {example!r}")
