"""Measured open-vial wastage by state, in %, for injected liquid vaccines in 10-dose vials.

Source: Minimizing Vaccine Wastage in Nigeria, Vaccines 2024;12(8):900, Table 4 (576 facilities, 2019).
These are childhood vaccines. No COVID-19 wastage rates by state have been found, so they stand in for
the Oxford-AstraZeneca vaccine, which is also an injected liquid in 10-dose vials.
"""
SOURCE = "Vaccines 2024;12(8):900, Table 4"
LINK = "https://pmc.ncbi.nlm.nih.gov/articles/PMC11359352/"
VACCINES = {"ipv": "Polio (injected)", "penta": "Pentavalent", "td": "Tetanus-diphtheria"}
MEASURED = {
    "Lagos": {"ipv": 27.4, "penta": 20.6, "td": 28.3},
    "Kano": {"ipv": 33.6, "penta": 18.1, "td": 21.3},
    "Rivers": {"ipv": 45.5, "penta": 24.5, "td": 28.1},
    "Kaduna": {"ipv": 40.3, "penta": 14.6, "td": 14.0},
    "Borno": {"ipv": 30.0, "penta": 25.7, "td": 36.8},
    "Yobe": {"ipv": 55.3, "penta": 38.3, "td": 19.1},
    "Nasarawa": {"ipv": 33.0, "penta": 22.0, "td": 29.5},
    "Imo": {"ipv": 16.9, "penta": 14.4, "td": 16.6},
}


def measured_wastage(state):
    rates = MEASURED[state]
    mean = sum(rates.values()) / len(rates) / 100
    return {"value": round(mean, 3), "low": round(min(rates.values()) / 100, 3),
            "high": round(max(rates.values()) / 100, 3),
            "doses_to_send_per_100_used": round(100 / (1 - mean)),
            "by_vaccine": [{"vaccine": name, "rate": round(rates[k] / 100, 3)} for k, name in VACCINES.items()],
            "source": SOURCE, "link": LINK}
