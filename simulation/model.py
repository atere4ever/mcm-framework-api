"""One small matched simulation of Nigeria's first COVID-19 wave: no vaccine, one dose each or two doses each.

Same method as first_dose.py in the full study, with fewer simulated people so it fits a small server.
A share `protection` of people are fully protected by their first dose, and the rest only by a second.
Outcome: expected deaths, the sum over infections of each person's risk of dying. It is far less noisy
than counting deaths. This reads Covasim 4.1 internals, so the version is pinned.
"""
import ctypes
import gc
import json
import os
from pathlib import Path

os.environ.setdefault("NUMBA_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MPLBACKEND", "Agg")

AGENTS = int(os.getenv("AGENTS", "10000"))
DAYS, START, GAP = 216, 10, 21
ACCEPT = 0.8683                          # adults willing: 2021 phone survey by zone, weighted by state
RATE = max(1, round(AGENTS * 0.0023))    # doses a day: 2.3 per 1,000 people, the 2022 national peak
POPULATION = 63_569_000                  # eight case-study states, 2022
USABLE = 0.7011                          # share of doses left after 5% reserve and measured wastage
DRAWS = json.loads((Path(__file__).parent / "calibration.json").read_text())["draws"]
SPREADS = {"slower": 0.85, "fitted": 1.0, "faster": 1.15}
PLANS = {"none": 0, "one": 1, "two": 2}
FULL = dict(nab_init=dict(dist="normal", par1=-0.5, par2=2), nab_boost=1, doses=1, interval=None)


def track_risk(cv):
    import numpy as np
    if getattr(cv.COVID, "_risk_tracked", False):
        return
    original = cv.COVID.set_prognoses

    def set_prognoses(self, uids, *args, **kwargs):
        v, q = np.nan_to_num(self.exposed_variant[uids]).astype(int), self.pars
        r = (q.rel_symp_prob * self.symp_prob[uids] * (1 - self.symp_imm[uids, v])
             * q.rel_severe_prob * self.severe_prob[uids] * (1 - self.sev_imm[uids, v])
             * q.rel_crit_prob * self.crit_prob[uids] * q.rel_death_prob * self.death_prob[uids])
        self.expected_deaths = getattr(self, "expected_deaths", 0.0) + float(np.sum(np.asarray(r)))
        return original(self, uids, *args, **kwargs)
    cv.COVID.set_prognoses, cv.COVID._risk_tracked = set_prognoses, True


def release_memory():
    """Give memory back to the system between runs, so a small server does not fill up."""
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except OSError:
        pass                             # not Linux


def simulate(doses, protection, spread, plan, seed):
    """Return deaths and infections, scaled to the eight states."""
    import covasim as cv
    import numpy as np
    track_risk(cv)
    beta, infected, change = DRAWS[(seed - 1) % len(DRAWS)]
    interventions, each = [cv.change_beta(days=91, changes=change)], PLANS[plan]
    if each:
        n = int(round(doses * USABLE / POPULATION * AGENTS / each))
        schedule = {}

        def sequence(people):
            age, rng = np.asarray(people.age), np.random.default_rng(seed + 10_000)
            pick = []
            for lo, hi in ((65, 200), (50, 65), (18, 50)):          # oldest group first
                band = rng.permutation(np.flatnonzero((age >= lo) & (age < hi)))
                pick.append(band[:int(round(ACCEPT * len(band)))])
            who = np.concatenate(pick)[:n]
            first = START + np.arange(len(who)) // RATE
            takes = rng.random(len(who)) < protection
            day = np.where(takes, first, first + GAP if each == 2 else 10_000)
            keep = day < DAYS
            order = np.argsort(day[keep], kind="stable")
            schedule["n"] = np.bincount(day[keep], minlength=DAYS + 1)
            return who[keep][order].astype(int)

        interventions.append(cv.vaccinate_num(vaccine=dict(FULL), label="full", sequence=sequence,
                                              num_doses=lambda sim: int(schedule["n"][int(sim.ti)])))
    sim = cv.Sim(pop_size=AGENTS, start_day="2020-04-01", n_days=DAYS, rand_seed=seed, beta=beta * spread,
                 pop_infected=max(1, round(infected * AGENTS)), location="nigeria", pop_type="hybrid",
                 contacts=dict(h=4, s=20, w=16, c=20), interventions=interventions, verbose=0)
    sim.run()
    scale = POPULATION / AGENTS
    out = {"deaths": float(sim.diseases.covid.expected_deaths) * scale,
           "infections": float(sim.summary["cum_infections"]) * scale}
    del sim, interventions
    release_memory()
    return out


def warm_up():
    """Load the packages before the first visitor needs them."""
    simulate(1e6, 0.77, 1.0, "one", 1)


if __name__ == "__main__":               # run once at build time, so compiled code is ready
    print(simulate(1e6, 0.77, 1.0, "one", 1))
