"""Save the runs without vaccine, which never depend on the visitor's dose settings.

    python make_baselines.py      (rerun if model.py, calibration.json or the packages change)
"""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from model import AGENTS, SPREADS, simulate


def one(job):
    name, seed = job
    return name, {k: round(v, 3) for k, v in simulate(0, 0, SPREADS[name], "none", seed).items()}


if __name__ == "__main__":
    out = {name: [] for name in SPREADS}
    with ProcessPoolExecutor(2) as pool:
        for name, r in pool.map(one, [(n, s) for n in SPREADS for s in range(1, 21)]):
            out[name].append(r)
    (Path(__file__).parent / "baselines.json").write_text(json.dumps({"agents": AGENTS, "runs": out}))
