import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats


def welch_ci(values_a, values_b, bootstrap=3000, seed=20260928):
    a = np.asarray(values_a, dtype=float)
    b = np.asarray(values_b, dtype=float)
    diff = float(np.mean(b) - np.mean(a))
    t = stats.ttest_ind(a, b, equal_var=False)
    se = float(np.sqrt(np.var(a, ddof=1) / len(a) + np.var(b, ddof=1) / len(b)))
    ci = (diff - 1.96 * se, diff + 1.96 * se)

    rng = np.random.default_rng(seed)
    boot = []
    for _ in range(bootstrap):
        boot_a = rng.choice(a, size=len(a), replace=True)
        boot_b = rng.choice(b, size=len(b), replace=True)
        boot.append(np.mean(boot_b) - np.mean(boot_a))
    boot_ci = (float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975)))
    return {
        "difference_free_minus_control": diff,
        "welch_p_value": float(t.pvalue),
        "welch_95_ci": [float(ci[0]), float(ci[1])],
        "bootstrap_95_ci": [boot_ci[0], boot_ci[1]],
    }


def main():
    root = Path(__file__).resolve().parents[1]
    d = pd.read_csv(root / "data" / "delivered_orders.csv")
    c = pd.read_csv(root / "customers.csv")
    assignment = pd.read_csv(root / "experiment_assignment.csv")
    since = d[d["since_launch"] == True].copy()

    assigned = assignment.merge(c, on="customer_id", how="left")
    missing = int(assigned["customer_id"].isna().sum())
    assigned_users = assigned["customer_id"].nunique()
    night_counts = (
        since[since["hour_band"] == "Night"]
        .groupby("customer_id")
        .size()
        .rename("night_orders")
    )
    night_user = since.loc[
        since["hour_band"] == "Night", "customer_id"
    ].drop_duplicates()

    user = assigned.set_index("customer_id").copy()
    user["night_orders"] = night_counts.reindex(user.index).fillna(0)
    user["has_night_order"] = (user["night_orders"] > 0).astype(int)
    user = user.reset_index()

    counts = user["experiment_group"].value_counts().sort_index()
    expected = assigned_users / 2
    srm = stats.chisquare(counts.reindex(["control", "free_delivery"], fill_value=0))

    covariates = {}
    signup = pd.to_datetime(c["signup_date"], errors="coerce")
    cov = assigned.copy()
    cov["signup_days"] = (pd.Timestamp("2026-09-28") - pd.to_datetime(cov["signup_date"])).dt.days
    for group in ["control", "free_delivery"]:
        covariates[group] = {
            "signup_days_mean": float(cov.loc[cov["experiment_group"] == group, "signup_days"].mean()),
            "city_counts": cov.loc[cov["experiment_group"] == group, "city"].value_counts().to_dict(),
        }
    city_ct = pd.crosstab(cov["experiment_group"], cov["city"])
    city_chi = stats.chi2_contingency(city_ct, correction=False)

    control = user[user["experiment_group"] == "control"]
    free = user[user["experiment_group"] == "free_delivery"]

    frequency = {
        "control": {
            "night_orders_per_assigned_user": float(control["night_orders"].mean()),
            "conversion_pct": float(control["has_night_order"].mean() * 100),
        },
        "free_delivery": {
            "night_orders_per_assigned_user": float(free["night_orders"].mean()),
            "conversion_pct": float(free["has_night_order"].mean() * 100),
        },
    }
    frequency["lift_pct"] = (
        100 * (frequency["free_delivery"]["night_orders_per_assigned_user"]
               / frequency["control"]["night_orders_per_assigned_user"] - 1)
        if frequency["control"]["night_orders_per_assigned_user"] else None
    )
    freq_test = welch_ci(control["night_orders"], free["night_orders"])
    conv_test = welch_ci(control["has_night_order"], free["has_night_order"])

    night = since[since["hour_band"] == "Night"].merge(
        assignment, on="customer_id", how="left"
    )
    control_night = night[night["experiment_group"] == "control"]
    free_night = night[night["experiment_group"] == "free_delivery"]
    aov_control = control_night["gmv"]
    aov_free = free_night["gmv"]
    cm_control = control_night["contribution_margin"]
    cm_free = free_night["contribution_margin"]

    weekly = []
    for week in range(9, 17):
        wc = night[night["week"] == week]
        row = {"week": week}
        for group in ["control", "free_delivery"]:
            wg = wc[wc["experiment_group"] == group]
            assigned_count = len(user[user["experiment_group"] == group])
            row[group] = {
                "night_orders_per_assigned_user": float(len(wg) / assigned_count),
                "aov": float(wg["gmv"].mean()) if len(wg) else None,
                "contribution_margin_per_order": float(wg["contribution_margin"].mean()) if len(wg) else None,
            }
        weekly.append(row)

    day_counts = (
        since[since["hour_band"] == "Day"]
        .groupby("customer_id")
        .size()
        .rename("day_orders")
    )
    user["day_orders"] = day_counts.reindex(user["customer_id"]).fillna(0).to_numpy()
    night_users = set(night_user)
    user["night_user"] = user["customer_id"].isin(night_users).astype(int)
    halo_yes = user.loc[user["night_user"] == 1, "day_orders"]
    halo_no = user.loc[user["night_user"] == 0, "day_orders"]
    halo_test = welch_ci(halo_no, halo_yes)
    halo = {
        "night_users_day_orders_per_user": float(halo_yes.mean()),
        "non_night_users_day_orders_per_user": float(halo_no.mean()),
        "lift_pct": float(100 * (halo_yes.mean() / halo_no.mean() - 1)) if halo_no.mean() else None,
        **halo_test,
    }

    result = {
        "assigned_users": assigned_users,
        "assignment_counts": counts.to_dict(),
        "srm": {
            "chi_square": float(srm.statistic),
            "p_value": float(srm.pvalue),
        },
        "covariate_balance": {
            "signup_days": covariates,
            "city_chi_square": float(city_chi[0]),
            "city_p_value": float(city_chi[1]),
        },
        "conversion": {
            "control_pct": frequency["control"]["conversion_pct"],
            "free_delivery_pct": frequency["free_delivery"]["conversion_pct"],
            "lift_pct": float(
                100 * (frequency["free_delivery"]["conversion_pct"]
                       / frequency["control"]["conversion_pct"] - 1)
            ) if frequency["control"]["conversion_pct"] else None,
            **conv_test,
        },
        "frequency": {
            **frequency,
            "test": freq_test,
        },
        "aov": {
            "control": float(aov_control.mean()),
            "free_delivery": float(aov_free.mean()),
            "lift_pct": float(100 * (aov_free.mean() / aov_control.mean() - 1)),
            **welch_ci(aov_control, aov_free),
        },
        "contribution_margin": {
            "control_per_night_order": float(cm_control.mean()),
            "free_delivery_per_night_order": float(cm_free.mean()),
            "lift_difference": float(cm_free.mean() - cm_control.mean()),
            **welch_ci(cm_control, cm_free),
        },
        "weekly_novelty": weekly,
        "bonus_night_vs_day": halo,
        "missing_assignment_delivered_customers": int(
            len(set(since["customer_id"]) - set(assignment["customer_id"]))
        ),
    }

    report_dir = root / "report"
    report_dir.mkdir(exist_ok=True)
    with open(report_dir / "experiment.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))

    md = ["# Experiment Readout: Free Delivery vs Control",
           "",
           f"**Assigned users:** {assigned_users}",
           f"- Control: {counts.get('control', 0):,}",
           f"- Free delivery: {counts.get('free_delivery', 0):,}",
           f"- SRM chi-square p-value: {result['srm']['p_value']:.6g}",
           f"- City balance chi-square p-value: {result['covariate_balance']['city_p_value']:.6g}",
           "",
           "## Primary Metrics",
           "",
           "| Metric | Control | Free delivery | Difference / Lift | Welch p | 95% bootstrap CI |",
           "|---|---:|---:|---:|---:|---:|"]
    conversion = result["conversion"]
    md.append(
        f"| Night-order conversion | {conversion['control_pct']:.2f}% | "
        f"{conversion['free_delivery_pct']:.2f}% | {conversion['lift_pct']:.2f}% | "
        f"{conversion['welch_p_value']:.6g} | "
        f"[{conversion['bootstrap_95_ci'][0]*100:.2f} pp, {conversion['bootstrap_95_ci'][1]*100:.2f} pp] |"
    )
    freq = result["frequency"]
    md.append(
        f"| Night orders / assigned user | {freq['control']['night_orders_per_assigned_user']:.4f} | "
        f"{freq['free_delivery']['night_orders_per_assigned_user']:.4f} | "
        f"{freq['lift_pct']:.2f}% | {freq['test']['welch_p_value']:.6g} | "
        f"[{freq['test']['bootstrap_95_ci'][0]:.4f}, {freq['test']['bootstrap_95_ci'][1]:.4f}] |"
    )
    aov = result["aov"]
    md.append(
        f"| Night AOV | INR {aov['control']:,.2f} | INR {aov['free_delivery']:,.2f} | "
        f"{aov['lift_pct']:.2f}% | {aov['welch_p_value']:.6g} | "
        f"[INR {aov['bootstrap_95_ci'][0]:,.2f}, INR {aov['bootstrap_95_ci'][1]:,.2f}] |"
    )
    cm = result["contribution_margin"]
    md.append(
        f"| Night contribution margin / order | INR {cm['control_per_night_order']:,.2f} | "
        f"INR {cm['free_delivery_per_night_order']:,.2f} | "
        f"INR {cm['lift_difference']:,.2f} | {cm['welch_p_value']:.6g} | "
        f"[INR {cm['bootstrap_95_ci'][0]:,.2f}, INR {cm['bootstrap_95_ci'][1]:,.2f}] |"
    )
    md += ["", "## Weekly Novelty (Weeks 9–16)", "",
           "| Week | Control night orders/user | Free-delivery night orders/user | Control CM/order | Free CM/order |",
           "|---:|---:|---:|---:|---:|"]
    for w in result["weekly_novelty"]:
        cmc = w["control"]["contribution_margin_per_order"]
        cmf = w["free_delivery"]["contribution_margin_per_order"]
        md.append(
            f"| {w['week']} | {w['control']['night_orders_per_assigned_user']:.4f} | "
            f"{w['free_delivery']['night_orders_per_assigned_user']:.4f} | "
            f"{'N/A' if cmc is None else f'INR {cmc:,.2f}'} | "
            f"{'N/A' if cmf is None else f'INR {cmf:,.2f}'} |"
        )
    halo = result["bonus_night_vs_day"]
    md += ["", "## Bonus: Cannibalization vs Halo",
           "",
           f"Night users place **{halo['night_users_day_orders_per_user']:.4f} day orders/user**; "
           f"non-night users place **{halo['non_night_users_day_orders_per_user']:.4f} day orders/user**, "
           f"a **{halo['lift_pct']:.2f}% lift** "
           f"(Welch p={halo['welch_p_value']:.6g})."]
    (report_dir / "experiment.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    main()
