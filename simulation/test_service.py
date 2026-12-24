"""Run: pip install -r requirements.txt pytest httpx && pytest"""
import time
import pytest
from fastapi.testclient import TestClient
import main


@pytest.fixture(scope="module")
def api():
    with TestClient(main.app) as client:
        yield client


def finish(api, job, limit=300):
    end = time.time() + limit
    while job["status"] in ("queued", "running") and time.time() < end:
        time.sleep(.5)
        job = api.get(f"/jobs/{job['id']}").json()
    return job


def test_a_run_finishes_and_repeats_are_instant(api):
    body = {"doses": 1_000_000, "protection": 30, "runs": 5}
    job = finish(api, api.post("/jobs", json=body).json())
    assert job["status"] == "finished" and job["done"] == job["total"] == 10
    r = job["result"]
    assert r["runs"] == 5 and r["two"]["deaths_averted"] > r["one"]["deaths_averted"]
    began = time.time()
    again = finish(api, api.post("/jobs", json=body).json())
    assert again["result"] == r and time.time() - began < 2


def test_one_visitor_one_job_and_a_full_queue(api):
    post = lambda ip, p: api.post("/jobs", json={"protection": p, "runs": 20}, headers={"x-forwarded-for": ip})
    first = post("1.1.1.1", 40)
    assert first.status_code == 202
    assert post("1.1.1.1", 41).status_code == 429
    codes = [post(f"2.2.2.{i}", 42 + i).status_code for i in range(main.MAX_QUEUE)]
    assert codes[-1] == 503 and codes.count(202) == main.MAX_QUEUE - 1
    for j in main.jobs.values():                      # visitors leave: their work is dropped
        j["seen"] -= 1000
    time.sleep(8)
    assert all(j["status"] in ("cancelled", "finished") for j in main.jobs.values())


@pytest.mark.parametrize("bad", [{"doses": 50_000_000}, {"protection": 5}, {"runs": 1000}, {"extra": 1}])
def test_unsafe_settings_are_refused(api, bad):
    assert api.post("/jobs", json=bad).status_code == 422


def test_unknown_job(api):
    assert api.get("/jobs/nope").status_code == 404


def test_saved_baselines_match_the_model():
    fresh = main.simulate(0, 0, main.SPREADS["faster"], "none", 3)
    assert main.BASELINES["faster"][2]["deaths"] == pytest.approx(fresh["deaths"], rel=1e-4)
