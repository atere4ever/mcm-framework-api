"""Run: pip install -r requirements.txt pytest "httpx<0.28" && pytest"""
import pytest
from fastapi.testclient import TestClient
from main import app

api = TestClient(app)


@pytest.mark.parametrize("state,score", [("Lagos", .82), ("Kano", .34), ("Rivers", .57), ("Kaduna", .43),
                                         ("Borno", .20), ("Yobe", .25), ("Nasarawa", .48), ("Imo", .52)])
def test_scores_match_the_model(state, score):
    r = api.get(f"/api/reliability/{state.lower()}").json()["reliability"]
    assert r["reliability_score"] == pytest.approx(score, abs=.006)
    if not r["floor_applied"]:
        assert sum(r["components"].values()) == pytest.approx(r["reliability_score"], abs=.003)


def test_unknown_places_are_refused_not_invented():
    assert api.get("/api/reliability/Enugu").status_code == 404
    assert api.get("/api/assess/FRA").status_code == 404


@pytest.mark.parametrize("code", ["GHA", "KEN"])
def test_planned_countries_have_no_scores(code):
    d = api.get(f"/api/assess/{code}").json()["data"]
    assert d["status"] == "planned" and d["summary"] is None
    assert all(i["tier"] is None and i["source"] is None for i in d["inputs"])


def test_tier_counts_match_the_list():
    d = api.get("/api/assess/nga").json()["data"]
    for t in (1, 2, 3):
        assert d["summary"][f"tier_{t}_count"] == sum(i["tier"] == t for i in d["inputs"])


def test_other_pages_load():
    assert api.get("/api/health").json()["version"] == "2.5.0"
    assert len(api.get("/api/states").json()["states"]) == 8


def test_scenarios_are_consistent():
    d = api.get("/api/scenarios").json()
    for s in d["first_dose"]:
        assert s["break_even"]["low"] < s["break_even"]["value"] < s["break_even"]["high"]
        assert all(p["low"] < p["averted"] < p["high"] for p in s["one_dose"] + s["two_doses"])
    for p in d["plans"]:                       # 95% of supply is sent, allowing for rounding
        assert sum(p["doses_sent"].values()) == pytest.approx(.95 * p["supply"], abs=4000)
    assert [t["id"] for t in d["optimiser_tests"]] == ["one-1m", "two-1m", "one-3m", "two-3m", "mixed-3m"]


@pytest.mark.parametrize("state,mean", [("Lagos", .254), ("Kano", .243), ("Rivers", .327), ("Kaduna", .230),
                                        ("Borno", .308), ("Yobe", .376), ("Nasarawa", .282), ("Imo", .160)])
def test_wastage_is_measured_not_scored(state, mean):
    d = api.get(f"/api/reliability/{state}").json()
    w = d["wastage"]
    assert w["value"] == pytest.approx(mean, abs=.001) and w["low"] < w["value"] < w["high"]
    assert w["doses_to_send_per_100_used"] == round(100 / (1 - mean))
    assert "expected_wastage" not in d["reliability"]


def test_robustness_covers_every_combination():
    d = api.get("/api/robustness").json()
    true, assumed = [p["id"] for p in d["patterns"]], [p["id"] for p in d["plans"]]
    assert {(r["true"], r["assumed"]) for r in d["results"]} == {(t, a) for t in true for a in assumed}
    assert all(r["low"] < r["gain"] < r["high"] for r in d["results"])
    for r in d["results"]:
        assert r["gain"] == pytest.approx(100 * (r["averted"] / r["by_population"] - 1), abs=.1)
    for p in d["plans"]:
        assert sum(p["doses_sent"].values()) == pytest.approx(.95 * d["supply"], abs=4000)


def test_fair_plans_keep_their_guarantee():
    fair = api.get("/api/robustness").json()["fair"]; pop = fair["by_population"]["doses_sent"]
    assert [o["share"] for o in fair["options"]] == [0, .25, .5, .75]
    for o in fair["options"]:
        assert all(o["doses_sent"][n] >= o["share"] * pop[n] - 1000 for n in pop)       # allowing for rounding
        assert sum(o["doses_sent"].values()) == pytest.approx(950000, abs=4000)
        assert o["passes"] == all(r["low"] > 0 for r in o["results"])
    assert max(o["share"] for o in fair["options"] if o["passes"]) == .5


def test_uncertain_wastage_is_reported_as_it_came_out():
    d = api.get("/api/robustness").json(); clear = lambda rows: all(r["low"] > 0 for r in rows)
    tested = {o["share"]: o["uncertain"] for o in d["fair"]["options"] if "uncertain" in o}
    assert list(tested) == [0, .25, .5] and all(u["passes"] == clear(u["results"]) for u in tested.values())
    six = d["six_states"]                       # the same plan failed with six states, and the app says so
    assert len(six["states"]) == 6 and clear(six["known"]) and not clear(six["uncertain"])


def test_every_result_covers_the_same_states():
    names = {s["state"] for s in api.get("/api/states").json()["states"]}; r = api.get("/api/robustness").json()
    assert all(set(p["infected"]) == names for p in r["patterns"])
    assert all(set(p["doses_sent"]) == names for p in r["plans"] + r["fair"]["options"] + api.get("/api/scenarios").json()["plans"])
