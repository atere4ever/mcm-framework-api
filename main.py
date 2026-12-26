"""MCM Allocation Framework API. Run locally: uvicorn main:app --reload"""
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from reliability import assess_state
from results import RESULTS
from robustness import ROBUSTNESS
from states import STATES
from wastage import measured_wastage

VERSION = "2.5.0"
app = FastAPI(
    title="MCM Allocation Framework API",
    description="Compares ways to allocate scarce medical countermeasures. "
                "Current case study: COVID-19 vaccines in eight Nigerian states.",
    version=VERSION,
)
# Public, read-only data, so any site may read it
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])

WARNING = "Research prototype with working results, not peer reviewed. Not for decisions: several inputs are estimates or stand-ins."

# What the Nigeria model rests on. Tier 1 = published, 2 = estimated or dated, 3 = placeholder.
NIGERIA_INPUTS = [
    ("Population by state", 1, "NPC/NBS 2022 projection, via citypopulation.de"),
    ("Electricity access", 1, "Nigeria DHS 2024, via a public GitHub copy"),
    ("Income per person", 1, "BudgIT State of States 2022, via Wikipedia"),
    ("Urban share", 1, "Global Data Lab, 2023"),
    ("Age structure", 2, "2006 census. A 2018/19 survey shows more older people in some states, such as Imo, so this is being tested"),
    ("Share of people infected", 2, "Model fitted to reported deaths and a 2020 antibody survey"),
    ("Vaccine acceptance", 2, "Willingness in a February 2021 phone survey, by zone (IJERPH 2022;19:6816). An upper limit"),
    ("Delivery capacity", 2, "National peak in 2022, used for every state (AJBSR 2023;20(3), 002702)"),
    ("Fatality by age", 2, "Global rates by age, scaled to an estimate for Nigeria (Lancet 2022;399:1469)"),
    ("Household size by state", 2, "Living Standards Survey 2018/19 (NBS). Borno uses an older survey, from 2009/10"),
    ("Pattern of spread by state", 2, "Two antibody surveys that disagree, so each is tested. Nearby states stand in for missing ones"),
    ("Wastage by state", 2, "Measured in 2019 for similar childhood vaccines (Vaccines 2024;12:900)"),
]

# "planned" countries have no scores until their data has been collected and checked
COUNTRIES = {
    "NGA": {"name": "Nigeria", "region": "West Africa", "status": "available", "areas": "state"},
    "GHA": {"name": "Ghana", "region": "West Africa", "status": "planned", "areas": "region"},
    "KEN": {"name": "Kenya", "region": "East Africa", "status": "planned", "areas": "county"},
}


@app.get("/")
def root():
    return {"message": app.title, "status": "active", "version": VERSION,
            "endpoints": ["/api/health", "/api/countries", "/api/assess/{country_code}",
                          "/api/states", "/api/reliability/{state}",
                          "/api/scenarios", "/api/robustness"]}


@app.get("/api/health")
def health():
    return {"status": "healthy", "service": app.title, "version": VERSION,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds")}


@app.get("/api/countries")
def countries():
    return {"countries": [{"code": c, **v} for c, v in COUNTRIES.items()]}


@app.get("/api/assess/{country_code}")
def assess_country(country_code: str):
    """List the model's inputs and how well each one is supported."""
    code = country_code.upper()
    if code not in COUNTRIES:
        raise HTTPException(404, f"{code} is not covered. Available: {', '.join(COUNTRIES)}.")
    if COUNTRIES[code]["status"] == "planned":
        return {"success": True, "country": code, "warning": WARNING, "data": {
            "country": f"{COUNTRIES[code]['name']} ({code})", "status": "planned", "summary": None,
            "inputs": [{"name": n.replace("by state", f"by {COUNTRIES[code]['areas']}"), "tier": None, "source": None} for n, _, _ in NIGERIA_INPUTS]}}
    inputs = [{"name": n, "tier": t, "source": s} for n, t, s in NIGERIA_INPUTS]
    count = lambda t: sum(i["tier"] == t for i in inputs)
    return {"success": True, "country": "NGA", "warning": WARNING, "data": {
        "country": "Nigeria (NGA)", "status": "available",
        "summary": {"total_inputs": len(inputs), "tier_1_count": count(1),
                    "tier_2_count": count(2), "tier_3_count": count(3)},
        "inputs": inputs}}


@app.get("/api/states")
def states():
    return {"warning": WARNING, "states": [{"state": n, "wastage": measured_wastage(n), **assess_state(s)} for n, s in STATES.items()]}


@app.get("/api/reliability/{state}")
def state_reliability(state: str):
    name = state.strip().title()
    if name not in STATES:
        raise HTTPException(404, f"No data for {name}. Available: {', '.join(STATES)}.")
    return {"success": True, "state": name, "warning": WARNING, "wastage": measured_wastage(name),
            "reliability": assess_state(STATES[name])}


@app.get("/api/scenarios")
def scenarios():
    """Saved simulation results for the "How many doses, and where?" screen."""
    return {"warning": WARNING, **RESULTS}


@app.get("/api/robustness")
def robustness():
    """Saved results for the "What if the map is wrong?" screen."""
    return {"warning": WARNING, **ROBUSTNESS}
