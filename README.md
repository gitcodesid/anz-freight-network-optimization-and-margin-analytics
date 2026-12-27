# ANZ Freight Network Optimization & Margin Analytics

A small portfolio project looking at 6 months of synthetic ANZ freight data across 5 lanes (`MEL-SYD`, `SYD-BNE`, `MEL-PER`, `MEL-ADL`, `SYD-AKL`) and 4 carriers (`Toll`, `StarTrack`, `Linfox`, `Mainfreight`). 

I wanted to model two things that come up constantly in freight auditing:
1. Finding where money is leaking out of invoices (cubic-weight billing and random surcharges) using SQL.
2. Figuring out the cheapest carrier split per lane without blowing past capacity limits, using Python and PuLP.

## Numbers (6-month window)

| Metric | AUD |
| :--- | ---: |
| Expected cost (actual weight × contract rate) | $115,220.15 |
| Actual billed cost (cubic weight + surcharges) | $159,161.95 |
| Total leakage (actual − expected) | $43,941.80 |
| Optimized cost (PuLP allocation) | $106,660.52 |
| Carrier reallocation savings (vs expected) | $8,559.63 (~7.4%) |
| Total gap vs actual billed | $52,501.43 (~33.0%) |

The main takeaway is that shifting volume to cheaper carriers saves about $8.6k, but the much bigger number ($43.9k) is just invoice leakage sitting between expected contract rates and what actually got billed.

## Repo layout

```text
anz-freight-network-optimization-and-margin-analytics/
├── data/
│   ├── anz_freight.db            # SQLite DB with rate_cards and consignments
│   ├── rate_cards.csv
│   └── consignments.csv          # 1,500 synthetic shipments
├── sql/
│   └── 01_margin_and_leakage.sql
├── SRC/
│   ├── 01_generate_data.py
│   └── 02_optimize_network.py
├── outputs/
│   ├── optimized_allocation.csv
│   └── margin_summary.csv
├── .gitignore
└── README.md
```

## How the SQL queries catch leakage

Every row in `consignments` has three cost columns: `expected_cost_aud` (based on actual weight, contract rate, and fuel levy), `surcharge_aud` (extra handling/redelivery fees added to ~18% of shipments), and `actual_billed_cost_aud` (billed on whichever is higher between actual and cubic weight, plus surcharges). The difference between actual billed and expected gives you the total leakage.

In `sql/01_margin_and_leakage.sql`, there are two queries:
- **Query 1 (lane/carrier roll-up):** Uses a `shipment_metrics` CTE first to calculate gross margin, leakage, and a `1/0` flag for cubic-billed shipments at the row level. From there it groups down to the 20 lane/carrier pairs so you can see total margin %, how many shipments got hit with cubic weight, and how much of the leakage is flat surcharges vs cubic uplift. Used `100.0` and `NULLIF(..., 0)` on the margin percentage so it doesn't do integer division or throw divide-by-zero errors.
- **Query 2 (exception queue):** No grouping, just pulls the top 15 worst individual consignments by `leakage_aud` so you have actual IDs to audit or push back on with the carrier.

## How the optimizer works

`SRC/02_optimize_network.py` uses linear programming in PuLP (pinned to `<3.0` because of breaking API changes in 3.x) to minimize total freight cost over the 6 months.

It loads each carrier's effective rate (`contract_rate_per_kg * (1 + fuel_levy_pct)`), scales monthly capacity up to 6 months, and sums total actual weight per lane. It creates 20 `ship_kg` decision variables (one per lane/carrier pair) and minimizes `effective_rate * ship_kg` under two constraints:
- Total kg assigned across carriers on a lane has to match 100% of that lane's demand.
- No carrier can go over its 6-month capacity limit on a lane.

In practice, it fills the cheapest carrier on a lane until it hits capacity, then spills the rest to the next cheapest option. At the end it writes out `outputs/optimized_allocation.csv` and `outputs/margin_summary.csv` so they're ready to drop into Power BI.

## Running it locally

```powershell
pip install pandas numpy "pulp<3.0"
python SRC/01_generate_data.py
python SRC/02_optimize_network.py
```

To run the SQL queries interactively in VS Code, just open `data/anz_freight.db` with the SQLite extension and run the statements in `sql/01_margin_and_leakage.sql`.

## Next steps
- Hook the two CSVs in `outputs/` into a Power BI dashboard.
- Add a quick AI agent workflow to pull the top leakage records from SQLite and draft carrier dispute emails.