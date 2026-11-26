# Strategic Purchasing KPI Cockpit

An end-to-end **Procurement & Supply Chain Analytics** pipeline that simulates SAP MM (Materials Management) data extraction, automated 3-way invoice matching, and KPI consolidation for executive decision-making in Power BI and Excel.

---

## Business Problem & Objectives

Strategic purchasing teams often lack a consolidated view across Purchase Orders (`EKKO`/`EKPO`), Goods Receipts (`MSEG`), and Supplier Invoices (`RBKP`). This project consolidates the raw procurement tables into a star-schema-ready analytical model that answers four executive questions:

1. **Spend Compliance:** What share of total spend is covered by preferred/approved contracts (**Spend Under Management %**), and how much is uncontrolled **maverick spend**?
2. **Value Creation & Leakage:** How much **net negotiated savings** are captured against standard material costs, and how much is lost to **Invoice Purchase Price Variance (PPV)**?
3. **Supplier Reliability:** Which high-spend suppliers drive **On-Time In-Full (OTIF %)** failures and supply risk?
4. **Process Velocity:** Where do bottlenecks occur in the **Procure-to-Pay (P2P)** lifecycle (`PR → PO → GR → Invoice`)?

---

## Executive Insights

> All figures are derived from a reproducible synthetic SAP MM dataset (2025–2026; 2,500 POs, 35 suppliers, 120 materials) built to model realistic procurement friction.

| KPI | Result | Takeaway |
|---|---|---|
| **Spend Under Management** | **75.6%** of €244.4M | €59.6M flows through uncontracted spot/maverick channels, the largest opportunity for framework-agreement consolidation. |
| **Net Negotiated Savings vs. Invoice PPV** | €1.58M vs. €818.2K | 51.8% of negotiated savings are eroded at invoicing by unit-price discrepancies, the leakage an automated 3-way match can intercept before payment release. |
| **Overall OTIF** | **41.2%** | Delivery reliability is lowest among high-risk suppliers (`Risk_Score > 75`), which supports dual-sourcing or SLA penalties for critical direct materials. |

Interactive breakdowns are available in the Power BI cockpit and in `data/processed/Strategic_Purchasing_KPI_Summary.xlsx`.

---

## Dashboard Preview


![Executive Spend & Savings](dashboard/01_executive_spend_overview.png)
![Supplier Risk & OTIF Matrix](dashboard/02_supplier_scorecard.png)


![P2P Cycle Time Diagnostics](dashboard/03_p2p_diagnostics.png)

---

## Repository Structure

```text
strategic-purchasing-kpi-cockpit/
├── data/
│   ├── raw/                  # Simulated SAP MM tables (LFA1, MARA, EKKO/EKPO, MSEG, RBKP)
│   └── processed/            # Consolidated fact table (.csv) and multi-tab Excel KPI summary (.xlsx)
├── src/
│   ├── generate_data.py      # Reproducible synthetic SAP MM data generator
│   └── build_kpis.py         # ETL, 3-way match engine, and KPI aggregation
├── dashboard/                # Power BI (.pbix) file and dashboard screenshots
├── requirements.txt
└── README.md
```

---

## Quickstart

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Generate the simulated SAP MM raw datasets
python src/generate_data.py

# 3. Run ETL, 3-way matching, and KPI consolidation
python src/build_kpis.py
```

## Dashboard Blueprint (Power BI / Excel)

The cockpit consists of three report pages, each answering one of the executive questions above.

| Page | Business question | Key visuals |
|---|---|---|
| **1. Executive Spend & Savings Cockpit** | How much spend is controlled, and how much value is created? | KPI scorecards; monthly spend vs. savings trend; direct vs. indirect category breakdown; contract vs. maverick spend split |
| **2. Supplier Scorecard & Risk Matrix** | Which suppliers drive delivery risk and price leakage? | Scatter plot of `Total Spend` vs. `OTIF %`, sized by order volume and colored by `Risk_Score`; 3-way match exception table (`Price Variance Blocked`) |
| **3. P2P Cycle Time Diagnostics** | Where do bottlenecks occur in the procure-to-pay process? | Stage-by-stage cycle times (`PR-to-PO`, `PO-to-GR`, `GR-to-Invoice`), sliced by plant (`DE01`, `DE02`, `PL01`) and buyer |

Screenshots for each page are stored in `dashboard/`.

---

## Power BI DAX Measures

Import `data/processed/fact_strategic_purchasing.csv` into Power BI Desktop and rename the table to `FactPurchasing`. Then create a dedicated `_Measures` table (**Home → Enter Data**, empty table) and add the following measures.

```dax
// 1. Spend & Compliance
Total PO Spend EUR = SUM(FactPurchasing[PO_Net_Value_EUR])

Spend Under Management EUR = SUM(FactPurchasing[Spend_Under_Management_EUR])

Maverick Spend EUR = SUM(FactPurchasing[Maverick_Spend_EUR])

Spend Under Mgmt % = DIVIDE([Spend Under Management EUR], [Total PO Spend EUR])

// 2. Savings & 3-Way Match Leakage
Net Negotiated Savings EUR = SUM(FactPurchasing[Negotiated_Savings_EUR])

Savings % =
DIVIDE(
    [Net Negotiated Savings EUR],
    SUM(FactPurchasing[Baseline_Standard_Spend_EUR])
)

Invoice PPV Leak EUR = SUM(FactPurchasing[Invoice_PPV_EUR])

PPV Erosion % = DIVIDE([Invoice PPV Leak EUR], [Net Negotiated Savings EUR])

Blocked Invoice Lines =
CALCULATE(
    COUNTROWS(FactPurchasing),
    FactPurchasing[Three_Way_Match_Status] = "Price Variance Blocked"
)

// 3. Supplier Delivery & P2P Velocity
OTIF % = AVERAGE(FactPurchasing[OTIF_Flag])

On-Time Delivery % = AVERAGE(FactPurchasing[On_Time_Flag])

In-Full Delivery % = AVERAGE(FactPurchasing[In_Full_Flag])

Avg P2P Cycle Days = AVERAGE(FactPurchasing[Total_P2P_Days])
```

**Notes**
- Spend Under Management (SUM) is the share of total PO spend covered by preferred or approved contracts.
- The delivery KPIs are averages of 0/1 flags per row, so they are line-based, not value-weighted.
- Set the format of the `%` measures to *Percentage* (**Measure tools → Format**).