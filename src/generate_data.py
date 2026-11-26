import os
import random
from datetime import datetime, timedelta
import numpy as np
import pandas as pd

# Ensure reproducibility
np.random.seed(42)
random.seed(42)

RAW_DIR = os.path.join("data", "raw")
os.makedirs(RAW_DIR, exist_ok=True)


def generate_suppliers(n_suppliers: int = 35) -> pd.DataFrame:
    categories = [
        ("Raw Materials - Metals", "Direct"),
        ("Electronic Components", "Direct"),
        ("Precision Machining", "Direct"),
        ("Packaging & Logistics", "Direct"),
        ("IT Hardware & Software", "Indirect"),
        ("MRO & Facility Services", "Indirect"),
        ("Professional Services", "Indirect"),
    ]
    countries = ["Germany", "Poland", "Czech Republic", "Netherlands", "Italy", "USA", "China"]
    payment_terms_pool = ["Net 30", "Net 45", "Net 60", "2% 10 Net 30"]

    suppliers = []
    for i in range(1, n_suppliers + 1):
        cat, spend_type = random.choice(categories)
        country = np.random.choice(countries, p=[0.40, 0.15, 0.12, 0.10, 0.08, 0.08, 0.07])
        suppliers.append({
            "Supplier_ID": f"SUP-{1000 + i}",
            "Supplier_Name": f"{cat.split()[0]}_Partner_{i:02d} GmbH" if country == "Germany" else f"{cat.split()[0]}_Global_{i:02d}",
            "Category": cat,
            "Spend_Type": spend_type,
            "Country": country,
            "Payment_Terms": np.random.choice(payment_terms_pool, p=[0.45, 0.25, 0.20, 0.10]),
            "Contract_Status": np.random.choice(["Preferred", "Approved", "Spot"], p=[0.45, 0.35, 0.20]),
            "Risk_Score": np.random.randint(15, 92)
        })
    return pd.DataFrame(suppliers)


def generate_materials(n_materials: int = 120) -> pd.DataFrame:
    categories = [
        ("Raw Materials - Metals", "Direct", (15.0, 250.0)),
        ("Electronic Components", "Direct", (2.5, 180.0)),
        ("Precision Machining", "Direct", (45.0, 650.0)),
        ("Packaging & Logistics", "Direct", (0.8, 35.0)),
        ("IT Hardware & Software", "Indirect", (120.0, 2400.0)),
        ("MRO & Facility Services", "Indirect", (10.0, 400.0)),
        ("Professional Services", "Indirect", (500.0, 5000.0)),
    ]

    materials = []
    for i in range(1, n_materials + 1):
        cat, spend_type, (low, high) = random.choice(categories)
        std_cost = round(np.random.uniform(low, high), 2)
        materials.append({
            "Material_ID": f"MAT-{5000 + i}",
            "Material_Desc": f"{cat[:12].strip()}_Item_{i:03d}",
            "Category": cat,
            "Spend_Type": spend_type,
            "Standard_Unit_Cost_EUR": std_cost,
            "Lead_Time_Days": int(np.random.choice([7, 14, 21, 30, 45], p=[0.20, 0.35, 0.25, 0.15, 0.05]))
        })
    return pd.DataFrame(materials)


def generate_procurement_transactions(
    suppliers_df: pd.DataFrame,
    materials_df: pd.DataFrame,
    n_pos: int = 2500
):
    start_date = datetime(2025, 1, 1)
    end_date = datetime(2026, 11, 15)
    total_days = (end_date - start_date).days

    plants = ["DE01 - Munich", "DE02 - Regensburg", "PL01 - Wroclaw"]
    buyers = ["A. Weber", "M. Lindner", "S. Kowalski", "J. Becker", "K. Hoffmann"]

    po_records = []
    gr_records = []
    inv_records = []

    for i in range(1, n_pos + 1):
        po_id = f"4500{10000 + i}"
        mat = materials_df.sample(1).iloc[0]

        # Match supplier to category (with 10% cross-category maverick buying)
        matching_sups = suppliers_df[suppliers_df["Category"] == mat["Category"]]
        if len(matching_sups) > 0 and np.random.rand() > 0.10:
            sup = matching_sups.sample(1).iloc[0]
        else:
            sup = suppliers_df.sample(1).iloc[0]

        pr_date = start_date + timedelta(days=int(np.random.randint(0, total_days)))
        pr_to_po_days = int(np.random.exponential(scale=4.5)) + 1
        po_date = pr_date + timedelta(days=pr_to_po_days)

        req_delivery_date = po_date + timedelta(days=int(mat["Lead_Time_Days"]))
        order_qty = int(np.random.choice([10, 25, 50, 100, 250, 500, 1000], p=[0.20, 0.25, 0.20, 0.15, 0.10, 0.06, 0.04]))

        # Contract vs Maverick flag
        is_contract = (sup["Contract_Status"] in ["Preferred", "Approved"]) and (np.random.rand() > 0.14)

        # Price negotiation & variance logic
        std_price = mat["Standard_Unit_Cost_EUR"]
        if is_contract:
            # Negotiated savings of 1% to 9% below standard cost
            price_factor = np.random.uniform(0.91, 0.99)
        else:
            # Maverick/Spot spend often 0% to 15% above standard cost
            price_factor = np.random.uniform(1.00, 1.15)

        po_unit_price = round(std_price * price_factor, 2)
        po_net_value = round(po_unit_price * order_qty, 2)

        po_records.append({
            "PO_Number": po_id,
            "PR_Date": pr_date.strftime("%Y-%m-%d"),
            "PO_Date": po_date.strftime("%Y-%m-%d"),
            "Req_Delivery_Date": req_delivery_date.strftime("%Y-%m-%d"),
            "Supplier_ID": sup["Supplier_ID"],
            "Material_ID": mat["Material_ID"],
            "Plant": np.random.choice(plants, p=[0.50, 0.30, 0.20]),
            "Buyer": np.random.choice(buyers),
            "Order_Qty": order_qty,
            "PO_Unit_Price_EUR": po_unit_price,
            "PO_Net_Value_EUR": po_net_value,
            "Contract_PO": "Yes" if is_contract else "No"
        })

        # Simulate Goods Receipt (96% of POs delivered; 4% still open/in-transit)
        if np.random.rand() < 0.96:
            delay_days = int(np.random.normal(loc=0.5, scale=4.2))
            if sup["Risk_Score"] > 75:
                delay_days += np.random.randint(2, 8)
            gr_date = req_delivery_date + timedelta(days=delay_days)

            # Quantity fulfillment (92% full, 8% short-shipped)
            if np.random.rand() < 0.92:
                gr_qty = order_qty
            else:
                gr_qty = max(1, int(order_qty * np.random.uniform(0.80, 0.98)))

            gr_records.append({
                "GR_Number": f"5000{10000 + i}",
                "PO_Number": po_id,
                "GR_Date": gr_date.strftime("%Y-%m-%d"),
                "Received_Qty": gr_qty
            })

            # Simulate Invoice Posting (95% of delivered POs invoiced)
            if np.random.rand() < 0.95:
                inv_date = gr_date + timedelta(days=int(np.random.randint(1, 12)))
                # 7% chance of invoice price discrepancy (PPV)
                if np.random.rand() < 0.07:
                    inv_unit_price = round(po_unit_price * np.random.uniform(1.02, 1.08), 2)
                else:
                    inv_unit_price = po_unit_price

                inv_amount = round(inv_unit_price * gr_qty, 2)
                inv_records.append({
                    "Invoice_Number": f"5100{10000 + i}",
                    "PO_Number": po_id,
                    "Invoice_Date": inv_date.strftime("%Y-%m-%d"),
                    "Invoiced_Qty": gr_qty,
                    "Invoice_Unit_Price_EUR": inv_unit_price,
                    "Invoice_Amount_EUR": inv_amount
                })

    return pd.DataFrame(po_records), pd.DataFrame(gr_records), pd.DataFrame(inv_records)


if __name__ == "__main__":
    print("Generating synthetic SAP MM procurement datasets...")
    suppliers = generate_suppliers(35)
    materials = generate_materials(120)
    pos, grs, invs = generate_procurement_transactions(suppliers, materials, n_pos=2500)

    suppliers.to_csv(os.path.join(RAW_DIR, "suppliers_lfa1.csv"), index=False)
    materials.to_csv(os.path.join(RAW_DIR, "materials_mara.csv"), index=False)
    pos.to_csv(os.path.join(RAW_DIR, "purchase_orders_ekko_ekpo.csv"), index=False)
    grs.to_csv(os.path.join(RAW_DIR, "goods_receipts_mseg.csv"), index=False)
    invs.to_csv(os.path.join(RAW_DIR, "invoices_rbkp.csv"), index=False)

    print(f"Saved {len(suppliers)} suppliers, {len(materials)} materials, {len(pos)} POs, {len(grs)} GRs, {len(invs)} Invoices to {RAW_DIR}/")