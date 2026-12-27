import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

# 1. Setup folders and paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "anz_freight.db"

np.random.seed(42)

# 2. Define ANZ Lanes & Carrier Rate Cards
lanes = ["MEL-SYD", "SYD-BNE", "MEL-PER", "MEL-ADL", "SYD-AKL"]
carriers = ["Toll", "StarTrack", "Linfox", "Mainfreight"]

rate_rows = []
for lane in lanes:
    base_lane_rate = {
        "MEL-SYD": 0.45,
        "SYD-BNE": 0.50,
        "MEL-PER": 1.15,
        "MEL-ADL": 0.40,
        "SYD-AKL": 1.85,
    }[lane]

    for carrier in carriers:
        multiplier = {
            "Toll": 1.00,
            "StarTrack": 1.08,
            "Linfox": 0.94,
            "Mainfreight": 1.04,
        }[carrier]

        fuel_levy_pct = round(np.random.uniform(0.14, 0.22), 3)
        monthly_cap_kg = int(np.random.choice([25000, 35000, 50000, 60000]))

        rate_rows.append(
            {
                "lane": lane,
                "carrier": carrier,
                "contract_rate_per_kg": round(base_lane_rate * multiplier, 3),
                "fuel_levy_pct": fuel_levy_pct,
                "monthly_capacity_kg": monthly_cap_kg,
            }
        )

rate_cards = pd.DataFrame(rate_rows)

# 3. Generate ~1,500 Consignments (6 months of data)
n_rows = 1500
dates = pd.date_range("2026-07-01", "2026-12-20", freq="D")

chosen_lanes = np.random.choice(lanes, size=n_rows, p=[0.30, 0.25, 0.15, 0.18, 0.12])
chosen_carriers = np.random.choice(carriers, size=n_rows)

consignments = pd.DataFrame(
    {
        "consignment_id": [f"CN{100000 + i}" for i in range(n_rows)],
        "ship_date": np.random.choice(dates, size=n_rows),
        "lane": chosen_lanes,
        "carrier": chosen_carriers,
        "actual_weight_kg": np.round(np.random.lognormal(mean=4.2, sigma=0.75, size=n_rows), 1),
    }
)

# Add cubic weight (some bulky/light loads trigger cubic-weight billing)
cubic_factor = np.random.choice([0.85, 1.0, 1.35, 1.85], size=n_rows, p=[0.35, 0.35, 0.20, 0.10])
consignments["cubic_weight_kg"] = np.round(consignments["actual_weight_kg"] * cubic_factor, 1)
consignments["billed_weight_kg"] = np.maximum(
    consignments["actual_weight_kg"], consignments["cubic_weight_kg"]
)

# Join contract rates to calculate expected vs actual billed cost
consignments = consignments.merge(rate_cards, on=["lane", "carrier"], how="left")

consignments["expected_cost_aud"] = np.round(
    consignments["actual_weight_kg"]
    * consignments["contract_rate_per_kg"]
    * (1 + consignments["fuel_levy_pct"]),
    2,
)

# Inject realistic carrier overcharges / cubic surcharges on ~18% of shipments
surcharge_flag = np.random.random(n_rows) < 0.18
surcharge_aud = np.where(
    surcharge_flag, np.round(np.random.uniform(25, 180, size=n_rows), 2), 0.0
)

consignments["surcharge_aud"] = surcharge_aud
consignments["actual_billed_cost_aud"] = np.round(
    consignments["billed_weight_kg"]
    * consignments["contract_rate_per_kg"]
    * (1 + consignments["fuel_levy_pct"])
    + consignments["surcharge_aud"],
    2,
)

# Freight revenue charged to customer (some lanes/shipments will have tight or negative margin)
margin_mult = np.random.uniform(0.95, 1.38, size=n_rows)
consignments["customer_revenue_aud"] = np.round(consignments["expected_cost_aud"] * margin_mult, 2)

# Keep clean columns for the consignments table
consignments["ship_date"] = pd.to_datetime(consignments["ship_date"]).dt.strftime("%Y-%m-%d")
consignments = consignments[
    [
        "consignment_id",
        "ship_date",
        "lane",
        "carrier",
        "actual_weight_kg",
        "cubic_weight_kg",
        "billed_weight_kg",
        "expected_cost_aud",
        "surcharge_aud",
        "actual_billed_cost_aud",
        "customer_revenue_aud",
    ]
]

# 4. Save CSV backups and load into SQLite database
rate_cards.to_csv(DATA_DIR / "rate_cards.csv", index=False)
consignments.to_csv(DATA_DIR / "consignments.csv", index=False)

with sqlite3.connect(DB_PATH) as conn:
    rate_cards.to_sql("rate_cards", conn, if_exists="replace", index=False)
    consignments.to_sql("consignments", conn, if_exists="replace", index=False)

print(f"Created SQLite DB: {DB_PATH}")
print(f"Loaded {len(rate_cards)} rate_card rows and {len(consignments)} consignment rows.")
