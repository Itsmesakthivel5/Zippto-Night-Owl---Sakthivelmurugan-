import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def main():
    root = Path(__file__).resolve().parents[1]
    d = pd.read_csv(root / "data" / "delivered_orders.csv")
    r = pd.read_csv(root / "data" / "refund_orders.csv")
    with open(root / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost = json.load(f)

    since = d[d["since_launch"] == True].copy()
    since_refunds = r[r["order_since_launch"] == True].copy()

    total = {
        "gmv": float(since["gmv"].sum()),
        "discount": float(since["discount"].fillna(0).sum()),
        "delivery_fee": float(since["delivery_fee"].fillna(0).sum()),
        "net_revenue": float(since["net_revenue"].sum()),
        "rider_cost": float(since["rider_cost"].sum()),
        "packaging_cost": float(since["packaging_cost"].sum()),
        "night_store_cost": float(since["night_store_cost"].sum()),
        "refund_margin_impact": float(since["refund_impact_allocated"].sum()),
        "contribution_margin": float(since["contribution_margin"].sum()),
    }
    total["gmv_net_of_discount"] = total["gmv"] - total["discount"]

    by_band = since.groupby("hour_band").agg(
        orders=("order_id", "count"),
        gmv_per_order=("gmv", "mean"),
        net_revenue_per_order=("net_revenue", "mean"),
        rider_cost_per_order=("rider_cost", "mean"),
        packaging_cost_per_order=("packaging_cost", "mean"),
        night_store_cost_per_order=("night_store_cost", "mean"),
        refund_margin_impact_per_order=("refund_impact_allocated", "mean"),
        contribution_margin_per_order=("contribution_margin", "mean"),
    ).reset_index()

    by_hour = since.groupby("hour").agg(
        orders=("order_id", "count"),
        contribution_margin_per_order=("contribution_margin", "mean"),
    ).reset_index()

    by_city = since.groupby("city").agg(
        orders=("order_id", "count"),
        contribution_margin_per_order=("contribution_margin", "mean"),
    ).reset_index().sort_values("contribution_margin_per_order")

    charts = root / "report" / "charts"
    charts.mkdir(parents=True, exist_ok=True)

    net_gmv = total["gmv_net_of_discount"]
    goods_margin = cost["gross_margin_on_goods"] * net_gmv
    stages = [
        ("GMV", total["gmv"], "total"),
        ("Discount", -total["discount"], "delta"),
        ("Net GMV", net_gmv, "total"),
        ("Other 78% of net GMV", goods_margin - net_gmv, "delta"),
        ("Delivery fee", total["delivery_fee"], "delta"),
        ("Net Revenue", total["net_revenue"], "total"),
        ("Rider", -total["rider_cost"], "delta"),
        ("Packaging", -total["packaging_cost"], "delta"),
        ("Night store", -total["night_store_cost"], "delta"),
        ("Refund margin impact", -total["refund_margin_impact"], "delta"),
        ("Contribution Margin", total["contribution_margin"], "total"),
    ]
    labels = [x[0] for x in stages]
    fig, ax = plt.subplots(figsize=(11, 6))
    running = 0.0
    for i, (label, value, kind) in enumerate(stages):
        if kind == "total":
            ax.bar(i, value, color="#4C78A8")
            running = value
        else:
            next_value = running + value
            ax.bar(
                i,
                abs(value),
                bottom=min(running, next_value),
                color="#54A24B" if value >= 0 else "#E45756",
            )
            running += value
    ax.set_xticks(range(len(labels)), labels, rotation=35, ha="right")
    ax.set_ylabel("INR")
    ax.set_title("Since-Launch Unit Economics Waterfall")
    fig.tight_layout()
    fig.savefig(charts / "waterfall.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(by_band["hour_band"], by_band["contribution_margin_per_order"], color=["#E45756", "#54A24B"])
    ax.axhline(0, color="black", linewidth=1)
    ax.set_ylabel("INR per order")
    ax.set_title("Contribution Margin: Night vs Day")
    fig.tight_layout()
    fig.savefig(charts / "night_vs_day_cm.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(by_hour["hour"], by_hour["contribution_margin_per_order"], marker="o")
    ax.axhline(0, color="black", linewidth=1)
    ax.set_xlabel("IST hour")
    ax.set_ylabel("INR per order")
    ax.set_title("Contribution Margin by Hour")
    fig.tight_layout()
    fig.savefig(charts / "cm_by_hour.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(by_city["city"], by_city["contribution_margin_per_order"], color="#4C78A8")
    ax.axhline(0, color="black", linewidth=1)
    ax.set_ylabel("INR per order")
    ax.set_title("Contribution Margin by City")
    fig.tight_layout()
    fig.savefig(charts / "cm_by_city.png", dpi=150)
    plt.close(fig)

    output = {
        "gross_margin_on_goods": cost["gross_margin_on_goods"],
        "since_launch_total": total,
        "by_hour_band": by_band.to_dict(orient="records"),
        "by_hour": by_hour.to_dict(orient="records"),
        "by_city": by_city.to_dict(orient="records"),
        "night_positive": bool((by_band.set_index("hour_band").loc["Night", "contribution_margin_per_order"] > 0)),
        "refund_gmv_total": float(since_refunds["refund_gmv"].sum()),
    }
    with open(root / "report" / "unit_economics.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
