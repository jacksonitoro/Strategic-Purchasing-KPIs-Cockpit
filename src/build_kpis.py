import os
import numpy as np
import pandas as pd

RAW_DIR = os.path.join("data", "raw")
PROCESSED_DIR = os.path.join("data", "processed")
os.makedirs(PROCESSED_DIR, exist_ok=True)


def run_kpi_pipeline():
    # 1. Load Raw Tables
    suppliers = pd.read_csv(os.path.join(RAW_DIR, "suppliers_lfa1.csv"))
    materials = pd.read_csv(os.path.join(RAW_DIR, "materials_mara.csv"))
    pos = pd.read_csv(os.path.join(RAW_DIR, "purchase_orders_ekko_ekpo.csv"))
    grs = pd.read_csv(os.path.join(RAW_DIR, "goods_receipts_mseg.csv"))
    invs = pd.read_csv(os.path.join(RAW_DIR, "invoices_rbkp.csv"))

    # 2. Parse Dates
    for col in ["PR_Date", "PO_Date", "Req_Delivery_Date"]:
        pos[col] = pd.to_datetime(pos[col])
    grs["GR_Date"] = pd.to_datetime(grs["GR_Date"])
    invs["Invoice_Date"] = pd.to_datetime(invs["Invoice_Date"])

    # 3. Consolidate Fact Table (PO + Master Data + GR + Invoice)
    df = (
        pos.merge(suppliers, on="Supplier_ID", how="left")
           .merge(materials, on=["Material_ID", "Category", "Spend_Type"], how="left")
           .merge(grs, on="PO_Number", how="left")
           .merge(invs, on="PO_Number", how="left")
    )

    # 4. Calculate Core Strategic Purchasing Metrics
    # A. Baseline Spend & Negotiated Savings / Price Variance
    df["Baseline_Standard_Spend_EUR"] = np.round(df["Standard_Unit_Cost_EUR"] * df["Order_Qty"], 2)
    df["Negotiated_Savings_EUR"] = np.round(df["Baseline_Standard_Spend_EUR"] - df["PO_Net_Value_EUR"], 2)
    df["Savings_Pct"] = np.round((df["Negotiated_Savings_EUR"] / df["Baseline_Standard_Spend_EUR"]) * 100, 2)

    # B. Spend Under Management (SUM) & Maverick Spend
    df["Spend_Under_Management_EUR"] = np.where(df["Contract_PO"] == "Yes", df["PO_Net_Value_EUR"], 0.0)
    df["Maverick_Spend_EUR"] = np.where(df["Contract_PO"] == "No", df["PO_Net_Value_EUR"], 0.0)

    # C. Supplier Delivery Performance (OTIF: On-Time In-Full)
    df["Delivery_Status"] = np.where(df["GR_Date"].isna(), "Open", "Delivered")
    df["Days_Variance"] = (df["GR_Date"] - df["Req_Delivery_Date"]).dt.days
    df["On_Time_Flag"] = np.where(df["Delivery_Status"] == "Delivered", (df["Days_Variance"] <= 0).astype(int), np.nan)
    df["In_Full_Flag"] = np.where(df["Delivery_Status"] == "Delivered", (df["Received_Qty"] >= df["Order_Qty"]).astype(int), np.nan)
    df["OTIF_Flag"] = np.where(
        df["Delivery_Status"] == "Delivered",
        ((df["On_Time_Flag"] == 1) & (df["In_Full_Flag"] == 1)).astype(int),
        np.nan
    )

    # D. 3-Way Match & Purchase Price Variance (PPV)
    df["Invoice_PPV_EUR"] = np.where(
        df["Invoice_Amount_EUR"].notna(),
        np.round(df["Invoice_Amount_EUR"] - (df["PO_Unit_Price_EUR"] * df["Invoiced_Qty"]), 2),
        0.0
    )
    df["Three_Way_Match_Status"] = np.select(
        [
            df["GR_Date"].isna(),
            df["Invoice_Date"].isna(),
            df["Invoice_PPV_EUR"].abs() > 0.01,
        ],
        [
            "Pending GR",
            "Pending Invoice",
            "Price Variance Blocked"
        ],
        default="Matched"
    )

    # E. Procure-to-Pay (P2P) Cycle Times (Days)
    df["PR_to_PO_Days"] = (df["PO_Date"] - df["PR_Date"]).dt.days
    df["PO_to_GR_Days"] = (df["GR_Date"] - df["PO_Date"]).dt.days
    df["GR_to_Inv_Days"] = (df["Invoice_Date"] - df["GR_Date"]).dt.days
    df["Total_P2P_Days"] = (df["Invoice_Date"] - df["PR_Date"]).dt.days

    # Time Intelligence Columns
    df["PO_Year"] = df["PO_Date"].dt.year
    df["PO_Month"] = df["PO_Date"].dt.to_period("M").astype(str)
    df["PO_Quarter"] = df["PO_Date"].dt.to_period("Q").astype(str)

    # 5. Export Consolidated Fact Table for Power BI
    fact_path = os.path.join(PROCESSED_DIR, "fact_strategic_purchasing.csv")
    df.to_csv(fact_path, index=False)

    # 6. Build Executive Summary Aggregations (for Excel / Quick Validation)
    category_summary = df.groupby(["Category", "Spend_Type"], as_index=False).agg(
        Total_PO_Spend_EUR=("PO_Net_Value_EUR", "sum"),
        SUM_Spend_EUR=("Spend_Under_Management_EUR", "sum"),
        Maverick_Spend_EUR=("Maverick_Spend_EUR", "sum"),
        Net_Savings_EUR=("Negotiated_Savings_EUR", "sum"),
        Invoice_PPV_EUR=("Invoice_PPV_EUR", "sum"),
        PO_Count=("PO_Number", "count"),
        OTIF_Pct=("OTIF_Flag", lambda x: round(x.mean() * 100, 1)),
        Avg_P2P_Days=("Total_P2P_Days", lambda x: round(x.mean(), 1))
    )
    category_summary["SUM_Pct"] = np.round((category_summary["SUM_Spend_EUR"] / category_summary["Total_PO_Spend_EUR"]) * 100, 1)

    supplier_scorecard = df.groupby(["Supplier_ID", "Supplier_Name", "Category", "Country", "Contract_Status", "Risk_Score"], as_index=False).agg(
        Total_Spend_EUR=("PO_Net_Value_EUR", "sum"),
        Order_Count=("PO_Number", "count"),
        OTIF_Pct=("OTIF_Flag", lambda x: round(x.mean() * 100, 1)),
        Avg_Delay_Days=("Days_Variance", lambda x: round(x.mean(), 1)),
        Total_PPV_EUR=("Invoice_PPV_EUR", "sum")
    ).sort_values("Total_Spend_EUR", ascending=False)

    monthly_trends = df.groupby(["PO_Month", "Spend_Type"], as_index=False).agg(
        Monthly_Spend_EUR=("PO_Net_Value_EUR", "sum"),
        Monthly_Savings_EUR=("Negotiated_Savings_EUR", "sum"),
        SUM_Pct=("Spend_Under_Management_EUR", lambda x: round((x.sum() / df.loc[x.index, "PO_Net_Value_EUR"].sum()) * 100, 1)),
        OTIF_Pct=("OTIF_Flag", lambda x: round(x.mean() * 100, 1))
    )

    excel_path = os.path.join(PROCESSED_DIR, "Strategic_Purchasing_KPI_Summary.xlsx")
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        category_summary.to_excel(writer, sheet_name="Category_KPIs", index=False)
        supplier_scorecard.to_excel(writer, sheet_name="Supplier_Scorecard", index=False)
        monthly_trends.to_excel(writer, sheet_name="Monthly_Trends", index=False)
        df.head(500).to_excel(writer, sheet_name="Sample_Fact_Data", index=False)

    # Print Executive Console Snapshot
    total_spend = df["PO_Net_Value_EUR"].sum()
    sum_pct = (df["Spend_Under_Management_EUR"].sum() / total_spend) * 100
    net_savings = df["Negotiated_Savings_EUR"].sum()
    otif_overall = df["OTIF_Flag"].mean() * 100
    ppv_total = df["Invoice_PPV_EUR"].sum()

    print("\n=== EXECUTIVE PURCHASING KPI SNAPSHOT ===")
    print(f"Total PO Spend:           EUR {total_spend:,.2f}")
    print(f"Spend Under Management:   {sum_pct:.1f}%")
    print(f"Net Negotiated Savings:   EUR {net_savings:,.2f}")
    print(f"Overall Supplier OTIF:    {otif_overall:.1f}%")
    print(f"Total Invoice PPV Leak:   EUR {ppv_total:,.2f}")
    print(f"\nOutputs saved to:\n - {fact_path}\n - {excel_path}")


if __name__ == "__main__":
    run_kpi_pipeline()