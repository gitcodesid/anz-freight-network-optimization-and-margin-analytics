# ANZ Freight Network Optimization & Margin Analytics

End-to-end freight analytics and linear programming optimization project analyzing 6 months of synthetic ANZ consignment data across 5 lanes (`MEL-SYD`, `SYD-BNE`, `MEL-PER`, `MEL-ADL`, `SYD-AKL`) and 4 carriers (`Toll`, `StarTrack`, `Linfox`, `Mainfreight`).

The project quantifies **two distinct cost-saving levers**:
1. **Freight Audit & Leakage Recovery (SQL):** Identifying cubic-weight billing uplift and ad-hoc carrier surcharges.
2. **Carrier Network Reallocation (Python + PuLP):** Finding the lowest-cost carrier mix per lane without breaching monthly capacity limits.

---

## Key Results (6-Month Window)

| Metric | Amount (AUD) |
| :--- | ---: |
| Baseline Expected Cost (actual weight × contract rate) | $115,220.15 |
| Baseline Actual Billed Cost (cubic weight + surcharges) | $159,161.95 |
| **Total Leakage Identified (Actual − Expected)** | **$43,941.80** |
| Optimized Network Cost (PuLP LP allocation) | $106,660.52 |
| **Savings vs. Expected Cost (Carrier Mix)** | **$8,559.63 (~7.4%)** |
| **Total Opportunity vs. Actual Billed** | **$52,501.43 (~33.0%)** |

---

## Project Structure

```text
anz-freight-network-optimization-and-margin-analytics/
├── data/
│   ├── anz_freight.db           # Local SQLite database (rate_cards + consignments)
│   ├── rate_cards.csv           # Contracted rates, fuel levies, monthly capacities
│   └── consignments.csv         # 1,500 synthetic ANZ shipments (6 months)
├── sql/
│   └── 01_margin_and_leakage.sql # CTE margin leakage & exception triage queries
├── SRC/
│   ├── 01_generate_data.py      # Generates dataset & loads SQLite DB
│   └── 02_optimize_network.py   # PuLP linear programming optimizer & CSV exports
├── outputs/
│   ├── optimized_allocation.csv # Optimal kg allocation & utilization per lane/carrier
│   └── margin_summary.csv       # Lane & carrier margin/leakage roll-up (Power BI ready)
├── .gitignore
└── README.md