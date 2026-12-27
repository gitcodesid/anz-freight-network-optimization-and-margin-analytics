import sqlite3
from pathlib import Path
import pandas as pd
import pulp

# 1. Paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUTS_DIR = BASE_DIR / "outputs"
OUTPUTS_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "anz_freight.db"

# 2. Load data from SQLite
with sqlite3.connect(DB_PATH) as conn:
    rate_cards = pd.read_sql("SELECT * FROM rate_cards", conn)
    consignments = pd.read_sql("SELECT * FROM consignments", conn)

# Calculate effective rate per kg (base rate + fuel levy)
rate_cards["effective_rate_per_kg"] = (
    rate_cards["contract_rate_per_kg"] * (1 + rate_cards["fuel_levy_pct"])
)

# Scale monthly capacity x 6 to match 6-month consignment demand
months = 6
rate_cards["total_capacity_kg"] = rate_cards["monthly_capacity_kg"] * months
lane_demand = consignments.groupby("lane")["actual_weight_kg"].sum().to_dict()

# Baseline spend for savings comparison
baseline_expected_cost = consignments["expected_cost_aud"].sum()
baseline_billed_cost = consignments["actual_billed_cost_aud"].sum()

# 3. Build Linear Program (Minimize total freight cost)
prob = pulp.LpProblem("ANZ_Freight_Network_Optimization", pulp.LpMinimize)

pairs = list(zip(rate_cards["lane"], rate_cards["carrier"]))
rate_lookup = dict(zip(pairs, rate_cards["effective_rate_per_kg"]))
cap_lookup = dict(zip(pairs, rate_cards["total_capacity_kg"]))

ship_kg = {
    p: pulp.LpVariable(f"ship_kg_{p[0]}_{p[1]}", lowBound=0, cat="Continuous")
    for p in pairs
}

# Objective: minimize sum(rate * kg)
prob += pulp.lpSum(rate_lookup[p] * ship_kg[p] for p in pairs), "Total_Freight_Cost"

# Constraint 1: Meet 100% of demand on every lane
for lane, demand_kg in lane_demand.items():
    lane_carriers = [p for p in pairs if p[0] == lane]
    prob += pulp.lpSum(ship_kg[p] for p in lane_carriers) == demand_kg, f"Demand_{lane}"

# Constraint 2: Do not exceed carrier capacity on each lane
for p in pairs:
    prob += ship_kg[p] <= cap_lookup[p], f"Cap_{p[0]}_{p[1]}"

# 4. Solve
status = prob.solve(pulp.PULP_CBC_CMD(msg=False))
print(f"Solver Status: {pulp.LpStatus[status]}")

if pulp.LpStatus[status] != "Optimal":
    raise RuntimeError("Optimization did not find an optimal solution.")

# 5. Export results to outputs/ for Power BI
opt_rows = []
for lane, carrier in pairs:
    allocated_kg = ship_kg[(lane, carrier)].varValue or 0.0
    eff_rate = rate_lookup[(lane, carrier)]
    opt_rows.append(
        {
            "lane": lane,
            "carrier": carrier,
            "allocated_kg": round(allocated_kg, 1),
            "capacity_kg_6m": cap_lookup[(lane, carrier)],
            "utilization_pct": round(100.0 * allocated_kg / cap_lookup[(lane, carrier)], 1),
            "effective_rate_per_kg": round(eff_rate, 3),
            "optimized_cost_aud": round(allocated_kg * eff_rate, 2),
        }
    )

opt_df = pd.DataFrame(opt_rows)
total_opt_cost = opt_df["optimized_cost_aud"].sum()
opt_df.to_csv(OUTPUTS_DIR / "optimized_allocation.csv", index=False)

margin_summary = (
    consignments.groupby(["lane", "carrier"], as_index=False)
    .agg(
        shipments=("consignment_id", "count"),
        actual_weight_kg=("actual_weight_kg", "sum"),
        revenue_aud=("customer_revenue_aud", "sum"),
        expected_cost_aud=("expected_cost_aud", "sum"),
        actual_billed_cost_aud=("actual_billed_cost_aud", "sum"),
        surcharge_aud=("surcharge_aud", "sum"),
    )
)
margin_summary["gross_margin_aud"] = (
    margin_summary["revenue_aud"] - margin_summary["actual_billed_cost_aud"]
).round(2)
margin_summary["leakage_aud"] = (
    margin_summary["actual_billed_cost_aud"] - margin_summary["expected_cost_aud"]
).round(2)
margin_summary.to_csv(OUTPUTS_DIR / "margin_summary.csv", index=False)

print(f"\nBaseline Expected Cost (6m): ${baseline_expected_cost:,.2f} AUD")
print(f"Baseline Actual Billed (6m): ${baseline_billed_cost:,.2f} AUD")
print(f"Optimized Network Cost (6m): ${total_opt_cost:,.2f} AUD")
print(f"Savings vs Expected Cost:    ${baseline_expected_cost - total_opt_cost:,.2f} AUD")
print(f"Savings vs Actual Billed:    ${baseline_billed_cost - total_opt_cost:,.2f} AUD")
print(f"\nSaved CSVs to: {OUTPUTS_DIR}")