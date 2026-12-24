# MCM Allocation Framework API

Server for the Medical Countermeasure (MCM) Allocation Framework, a modular tool for comparing ways to
allocate scarce medical countermeasures. Current case study: COVID-19 vaccines in six Nigerian states.

**Research prototype, not for decisions.** Reliability weights, wastage, acceptance, delivery capacity and
fatality by age are assumptions.

| Address | Returns |
| --- | --- |
| `/api/health` | Status and version |
| `/api/countries` | Countries available |
| `/api/assess/NGA` | The model's inputs and how well each is supported |
| `/api/states` | Cold chain reliability for all six states |
| `/api/reliability/{state}` | One state, with its components and sources |
| `/api/scenarios` | Saved simulation results: one dose or two, and how plans share doses |

Places without data return a 404 error instead of an estimate.

    pip install -r requirements.txt pytest "httpx<0.28"
    uvicorn main:app --reload
    pytest

App: https://github.com/atere4ever/mcm-framework-frontend
