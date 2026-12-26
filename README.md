# MCM Allocation Framework API

Server for the Medical Countermeasure (MCM) Allocation Framework, a modular tool for comparing ways to
allocate scarce medical countermeasures. Current case study: COVID-19 vaccines in eight Nigerian states. Ghana and Kenya are planned next.

**Research prototype with working results, not peer reviewed. Not for decisions.** Wastage, acceptance, delivery capacity and
fatality by age come from published sources, but some are stand-ins or national figures. The infrastructure score weights are assumptions.

| Address | Returns |
| --- | --- |
| `/api/health` | Status and version |
| `/api/countries` | Countries available |
| `/api/assess/{code}` | The model's inputs and how well each is supported. `GHA` and `KEN` list what is still to be collected |
| `/api/states` | Measured wastage and infrastructure score for all eight states |
| `/api/reliability/{state}` | One state: measured wastage, plus the score's components and sources |
| `/api/scenarios` | Saved simulation results with identical states: one dose or two, and how plans share doses |
| `/api/robustness` | Saved results when states differ, including plans built on the wrong pattern of spread and uncertain wastage |

Places without data return a 404 error instead of an estimate.

    pip install -r requirements.txt pytest "httpx<0.28"
    uvicorn main:app --reload
    pytest

App: https://github.com/atere4ever/mcm-framework-frontend

## Live simulator

`simulation/` is a separate service that runs small Covasim simulations for visitors. It needs more time and
larger packages than Vercel suits, so `render.yaml` sets it up on Render.

It simulates 10,000 people instead of the 50,000 in the full study. Over 40 matched runs at 1 and 3 million doses,
with first-dose protection of 30% and 77%, it picked the same regimen as the full study every time. With 5 runs it
did so 95% to 98% of the time, and with 10 runs 99% to 100%.

    cd simulation
    pip install -r requirements.txt pytest httpx
    uvicorn main:app --port 8001
    pytest
