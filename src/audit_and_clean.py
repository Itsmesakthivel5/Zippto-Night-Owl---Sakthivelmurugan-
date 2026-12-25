import argparse
import json
import sqlite3
from pathlib import Path

import pandas as pd


CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def normalize_city(value):
    if pd.isna(value):
        return value
    key = str(value).strip().lower()
    return CITY_MAP.get(key, str(value).strip().title())


def parse_ist(created_at, source_system):
    text = str(created_at).strip()
    try:
        if text.endswith("Z") or str(source_system).lower() == "legacy_pos":
            ts = pd.Timestamp(text)
            if ts.tzinfo is None:
                ts = ts.tz_localize("UTC")
            return ts.tz_convert("Asia/Kolkata").tz_localize(None)
        ts = pd.Timestamp(text)
        if ts.tzinfo is not None:
            return ts.tz_convert("Asia/Kolkata").tz_localize(None)
        return ts
    except Exception:
        return pd.NaT


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = parser.parse_args()
    root = Path(args.root)
    data = root / "data"
    report = root / "report"
    data.mkdir(parents=True, exist_ok=True)
    report.mkdir(parents=True, exist_ok=True)

    orders = pd.read_csv(root / "orders.csv")
    customers = pd.read_csv(root / "customers.csv")
    stores = pd.read_csv(root / "stores.csv")
    riders = pd.read_csv(root / "riders.csv")
    assignment = pd.read_csv(root / "experiment_assignment.csv")
    with open(root / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)
    rider_cost = pd.read_csv(root / "cost_rider_by_hour.csv")

    audit = {}
    audit["raw_rows"] = len(orders)
    audit["utc_stamped_raw_rows"] = int(orders["created_at"].astype(str).str.endswith("Z").sum())
    audit["utc_stamped_rows_after_exact_dedup"] = int(
        orders.drop_duplicates()["created_at"].astype(str).str.endswith("Z").sum()
    )
    audit["raw_city_spelling_variants"] = int(orders["city"].nunique(dropna=True))
    audit["normalized_city_spelling_variants"] = int(
        orders["city"].map(normalize_city).nunique(dropna=True)
    )
    audit["legacy_pos_raw_rows"] = int(orders["source_system"].eq("legacy_pos").sum())
    audit["test_rows_raw"] = int(orders["is_test"].fillna(False).sum())
    audit["city_spelling_changes_raw"] = int(
        orders["city"].map(normalize_city).ne(orders["city"]).fillna(False).sum()
    )
    audit["city_noncanonical_raw_rows"] = audit["city_spelling_changes_raw"]

    before_exact = len(orders)
    exact_duplicate_count = int(orders.duplicated().sum())
    exact_deduped = orders.drop_duplicates().copy()
    audit["exact_duplicate_rows_removed"] = exact_duplicate_count

    exact_deduped["_city_normalized"] = exact_deduped["city"].map(normalize_city)
    before_near = len(exact_deduped)
    duplicate_id_rows = exact_deduped[exact_deduped["order_id"].duplicated(False)]
    audit["duplicate_order_id_groups"] = int(duplicate_id_rows["order_id"].nunique())
    audit["duplicate_order_id_groups_with_status_conflicts"] = int(
        (duplicate_id_rows.groupby("order_id")["status"].nunique() > 1).sum()
    )
    duplicate_order_mask = exact_deduped["order_id"].duplicated(keep="first")
    near_duplicate_count = int(duplicate_order_mask.sum())
    deduped = exact_deduped.loc[~duplicate_order_mask].copy()
    audit["utc_stamped_rows_after_order_id_dedup"] = int(
        deduped["created_at"].astype(str).str.endswith("Z").sum()
    )
    audit["near_duplicate_order_rows_removed"] = near_duplicate_count
    audit["total_duplicate_rows_removed"] = exact_duplicate_count + near_duplicate_count

    deduped["city"] = deduped["_city_normalized"]
    deduped.drop(columns="_city_normalized", inplace=True)
    audit["city_spelling_changes_after_dedup"] = int(
        deduped["city"].ne(deduped["city"].map(normalize_city)).fillna(False).sum()
    )
    audit["city_noncanonical_rows_after_normalization"] = audit[
        "city_spelling_changes_after_dedup"
    ]

    test_count = int(deduped["is_test"].fillna(False).sum())
    audit["test_rows_after_dedup"] = test_count
    without_test = deduped.loc[~deduped["is_test"].fillna(False)].copy()
    audit["test_rows_removed"] = test_count
    audit["refund_rows_after_exact_dedup"] = int(
        exact_deduped["status"].eq("REFUNDED").sum()
    )
    audit["refund_rows_after_order_id_dedup"] = int(
        deduped["status"].eq("REFUNDED").sum()
    )
    audit["refund_rows_after_test_removal"] = int(
        without_test["status"].eq("REFUNDED").sum()
    )

    without_test["created_at_ist"] = [
        parse_ist(ts, source)
        for ts, source in zip(without_test["created_at"], without_test["source_system"])
    ]
    audit["timestamp_rows_converted"] = int(without_test["created_at_ist"].notna().sum())
    audit["timestamp_parse_failures"] = int(without_test["created_at_ist"].isna().sum())
    audit["utc_stamped_rows_after_test_removal"] = int(
        without_test["created_at"].astype(str).str.endswith("Z").sum()
    )
    audit["utc_rows_converted_to_ist"] = int(
        without_test["created_at"].astype(str).str.endswith("Z")
        .mul(without_test["created_at_ist"].notna()).sum()
    )
    audit["rows_with_ist_naive_source_timestamps"] = int(
        (~without_test["created_at"].astype(str).str.endswith("Z")).sum()
    )

    without_test["hour"] = without_test["created_at_ist"].dt.hour
    without_test["order_date"] = without_test["created_at_ist"].dt.normalize()
    without_test["week"] = ((without_test["order_date"] - pd.Timestamp("2026-08-03").normalize()).dt.days // 7 + 1).clip(1, 16)
    without_test["hour_band"] = without_test["hour"].lt(4).map({True: "Night", False: "Day"})

    refund_rows = without_test.loc[without_test["status"].eq("REFUNDED")].copy()
    refund_rows["refund_gmv"] = refund_rows["gmv"].abs()
    refund_rows["refund_count"] = 1

    delivered = without_test.loc[
        without_test["status"].eq("DELIVERED")
    ].copy()
    since_launch = pd.Timestamp("2026-09-28").tz_localize(None)
    delivered["since_launch"] = delivered["created_at_ist"].ge(since_launch)
    delivered_by_id = delivered.set_index("order_id")
    refund_rows["parent_order_id"] = refund_rows["order_id"].astype(str).str.replace(
        r"-R$", "", regex=True
    )
    refund_rows["linked_order_id"] = refund_rows["parent_order_id"]
    refund_rows["order_created_at_ist"] = refund_rows["parent_order_id"].map(
        delivered_by_id["created_at_ist"]
    )
    refund_rows["order_city"] = refund_rows["parent_order_id"].map(delivered_by_id["city"])
    refund_rows["order_hour"] = refund_rows["parent_order_id"].map(delivered_by_id["hour"])
    refund_rows["order_hour_band"] = refund_rows["parent_order_id"].map(
        delivered_by_id["hour_band"]
    )
    refund_rows["order_since_launch"] = refund_rows["parent_order_id"].map(
        delivered_by_id["created_at_ist"]
    ).ge(since_launch)
    refund_rows["order_week"] = refund_rows["parent_order_id"].map(delivered_by_id["week"])
    refund_rows["linked_order_gmv"] = refund_rows["parent_order_id"].map(delivered_by_id["gmv"])
    audit["refund_rows_remaining"] = len(refund_rows)
    audit["refund_rows_raw"] = int(orders["status"].eq("REFUNDED").sum())
    audit["refund_negative_gmv_rows"] = int(refund_rows["gmv"].lt(0).sum())
    audit["refund_gmv_abs"] = float(refund_rows["refund_gmv"].sum())
    audit["refund_rows_linked_to_delivered"] = int(
        refund_rows["order_created_at_ist"].notna().sum()
    )
    audit["refund_rows_unlinked_to_delivered"] = int(
        refund_rows["order_created_at_ist"].isna().sum()
    )
    audit["refund_order_city_mismatches"] = int(
        refund_rows["city"].ne(refund_rows["order_city"]).sum()
    )
    audit["refund_event_vs_order_hour_band_differences"] = int(
        refund_rows["hour_band"].ne(refund_rows["order_hour_band"]).sum()
    )
    audit["refund_event_vs_order_launch_scope_differences"] = int(
        refund_rows["created_at_ist"].ge(since_launch).ne(refund_rows["order_since_launch"]).sum()
    )

    audit["rows_after_exact"] = before_exact - exact_duplicate_count
    audit["rows_after_near_dedup"] = before_near - near_duplicate_count
    audit["rows_after_test_removal"] = len(without_test)
    audit["delivered_orders_clean"] = len(delivered)
    audit["cancelled_rows_clean_excluded"] = int(without_test["status"].eq("CANCELLED").sum())

    store_lookup = stores.set_index("store_id")
    delivered["night_enabled"] = delivered["store_id"].map(store_lookup["night_enabled"]).fillna(False)
    refund_rows["night_enabled"] = refund_rows["store_id"].map(store_lookup["night_enabled"]).fillna(False)

    customers_out = customers.copy()
    customers_out["signup_date"] = pd.to_datetime(customers_out["signup_date"], errors="coerce")
    stores_out = stores.copy()
    riders_out = riders.copy()
    assignment_out = assignment.copy()
    assignment_out["assigned_at"] = pd.to_datetime(assignment_out["assigned_at"], errors="coerce")

    rider_cost_lookup = rider_cost.set_index("hour")["rider_cost_per_order"]
    delivered["rider_cost"] = delivered["hour"].map(rider_cost_lookup).fillna(0.0)
    delivered["packaging_cost"] = float(cost_sheet["packaging_cost_per_order"])
    delivered["net_revenue"] = (
        float(cost_sheet["gross_margin_on_goods"]) * (delivered["gmv"] - delivered["discount"].fillna(0))
        + delivered["delivery_fee"].fillna(0)
    )

    night_stores = stores.loc[stores["night_enabled"].fillna(False)]
    night_start = pd.Timestamp("2026-09-28").normalize()
    max_date = pd.Timestamp(delivered["created_at_ist"].max()).normalize()
    night_dates = pd.date_range(night_start, max_date, freq="D")
    total_night_store_cost = float(
        cost_sheet["night_store_cost_per_store_per_night_inr"]
        * len(night_stores)
        * len(night_dates)
    )
    audit["night_store_count"] = int(len(night_stores))
    audit["night_store_nights_since_launch"] = int(len(night_dates))
    audit["night_store_cost_total"] = total_night_store_cost
    night_count_since_launch = int(
        len(delivered.loc[delivered["since_launch"] & delivered["hour_band"].eq("Night")])
    )
    audit["night_store_cost_per_night_order"] = float(
        total_night_store_cost / night_count_since_launch
        if night_count_since_launch else 0.0
    )

    delivered["night_store_cost"] = 0.0
    store_night_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    night_since = delivered.loc[
        delivered["since_launch"] & delivered["hour_band"].eq("Night")
    ]
    store_night_order_counts = night_since.groupby(["store_id", "order_date"]).size()
    all_store_night_count = len(night_stores) * len(night_dates)
    audit["night_store_nights_with_orders"] = int(len(store_night_order_counts))
    audit["night_store_nights_with_zero_orders"] = int(
        all_store_night_count - len(store_night_order_counts)
    )
    zero_order_store_cost = (
        audit["night_store_nights_with_zero_orders"] * store_night_cost
    )
    audit["night_store_cost_for_zero_order_nights"] = float(zero_order_store_cost)
    for store_id in night_stores["store_id"]:
        for night_date in night_dates:
            night_order_index = night_since.index[
                night_since["store_id"].eq(store_id)
                & night_since["order_date"].eq(night_date)
            ]
            if len(night_order_index):
                delivered.loc[night_order_index, "night_store_cost"] = (
                    store_night_cost / len(night_order_index)
                )
    if night_count_since_launch:
        delivered.loc[night_since.index, "night_store_cost"] += (
            zero_order_store_cost / night_count_since_launch
        )
    audit["night_store_cost_allocated_total"] = float(
        delivered["night_store_cost"].sum()
    )

    # Attach each refund's margin impact to its original delivered order.
    refund_margin_rate = float(cost_sheet["gross_margin_on_goods"])
    refund_impact = refund_margin_rate * refund_rows.loc[
        refund_rows["order_since_launch"], "refund_gmv"
    ].sum()
    audit["refund_margin_impact_since_launch"] = float(refund_impact)
    audit["refund_margin_impact_all_periods"] = float(
        refund_margin_rate * refund_rows["refund_gmv"].sum()
    )

    refund_impact_by_order = (
        refund_rows.groupby("parent_order_id")["refund_gmv"].sum() * refund_margin_rate
    )
    delivered["refund_impact_allocated"] = (
        delivered["order_id"].map(refund_impact_by_order).fillna(0.0)
    )

    delivered["contribution_margin"] = (
        delivered["net_revenue"]
        - delivered["rider_cost"]
        - delivered["packaging_cost"]
        - delivered["night_store_cost"]
        - delivered["refund_impact_allocated"]
    )

    db_path = data / "zippto.db"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    delivered.to_sql("delivered_orders", conn, index=False)
    refund_rows.to_sql("refund_orders", conn, index=False)
    orders.to_sql("raw_orders", conn, index=False)
    customers_out.to_sql("customers", conn, index=False)
    stores_out.to_sql("stores", conn, index=False)
    riders_out.to_sql("riders", conn, index=False)
    assignment_out.to_sql("experiment_assignment", conn, index=False)
    rider_cost.to_sql("rider_cost_by_hour", conn, index=False)
    pd.DataFrame([cost_sheet]).to_sql("cost_sheet", conn, index=False)
    conn.close()

    delivered.to_csv(data / "delivered_orders.csv", index=False)
    refund_rows.to_csv(data / "refund_orders.csv", index=False)
    delivered.to_parquet(data / "delivered_orders.parquet", index=False)
    refund_rows.to_parquet(data / "refund_orders.parquet", index=False)

    with open(report / "audit.json", "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)
    with open(data / "audit.json", "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)

    print(json.dumps(audit, indent=2))
    print("Wrote", db_path)
    print("Ambiguity flags:")
    print("- refund rows linked to delivered orders:", audit["refund_rows_linked_to_delivered"])
    print("- refund rows without delivered-order link:", audit["refund_rows_unlinked_to_delivered"])
    print("- customers missing assignment:",
          len(set(delivered["customer_id"]) - set(assignment["customer_id"])))
    print("- night-enabled stores:", audit["night_store_count"])


if __name__ == "__main__":
    main()
