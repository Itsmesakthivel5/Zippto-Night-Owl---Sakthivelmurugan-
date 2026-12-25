import json
from pathlib import Path

import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak


def sql_blocks(path):
    text = path.read_text(encoding="utf-8")
    chunks = [c.strip() for c in text.split(";") if c.strip()]
    return chunks


def main():
    root = Path(__file__).resolve().parents[1]
    d = pd.read_csv(root / "data" / "delivered_orders.csv")
    r = pd.read_csv(root / "data" / "refund_orders.csv")
    e = json.loads((root / "report" / "experiment.json").read_text(encoding="utf-8"))
    audit = json.loads((root / "report" / "audit.json").read_text(encoding="utf-8"))
    u = json.loads((root / "report" / "unit_economics.json").read_text(encoding="utf-8"))
    s = d[d["since_launch"] == True].copy()
    rs = r[r["order_since_launch"] == True].copy()

    net_gmv = (
        s.groupby("city")["gmv"].sum()
        - rs.groupby("order_city")["refund_gmv"].sum().reindex(s.groupby("city")["gmv"].sum().index, fill_value=0)
    ).sort_values(ascending=False)
    night_share = 100 * s["hour_band"].eq("Night").mean()
    aov = s.groupby("hour_band")["gmv"].mean()
    ontime = s.assign(on_time=s["delivered_minutes"] <= s["promised_minutes"]).groupby("hour_band")["on_time"].mean() * 100
    cm = s.groupby("hour_band")["contribution_margin"].mean()
    city_cm = s[s["hour_band"] == "Night"].groupby("city")["contribution_margin"].mean().sort_values()
    night_customers = s[s["hour_band"] == "Night"].groupby("customer_id").size()
    repeat = 100 * night_customers.ge(2).mean()
    refund_rate = (
        rs.groupby("order_hour_band")["refund_gmv"].sum()
        / s.groupby("hour_band")["gmv"].sum()
        * 100
    )

    answers = [
        (1, f"{len(d):,}", "Delivered orders after cleaning across all 16 weeks."),
        (2, "; ".join(f"{city}: INR {value:,.2f}" for city, value in net_gmv.items()), "Net GMV by city since launch, ranked."),
        (3, f"{night_share:.2f}%", "Share of since-launch delivered orders placed at 00:00–04:00 IST."),
        (4, f"Night: INR {aov['Night']:,.2f}; Day: INR {aov['Day']:,.2f}", "Average delivered GMV."),
        (5, f"Night: {ontime['Night']:.2f}%; Day: {ontime['Day']:.2f}%", "Delivered within promised minutes."),
        (6, f"Night: INR {cm['Night']:,.2f}; Day: INR {cm['Day']:,.2f}", "Contribution margin per delivered order since launch."),
        (7, f"{city_cm.index[0]}: INR {city_cm.iloc[0]:,.2f}", "Most negative night contribution margin per order."),
        (8, f"{repeat:.2f}%", "Customers with ≥2 night orders since launch."),
        (9, f"Night: {refund_rate['Night']:.2f}%; Day: {refund_rate['Day']:.2f}%", "Refunded GMV / delivered GMV."),
        (10, f"{audit['total_duplicate_rows_removed']:,}", "Exact duplicates plus remaining duplicate order_id rows removed."),
        (11, f"{audit['utc_stamped_raw_rows']:,}", "Raw rows whose timestamps end in Z."),
        (12,
         f"Free delivery: {e['frequency']['free_delivery']['night_orders_per_assigned_user']:.4f}; "
         f"Control: {e['frequency']['control']['night_orders_per_assigned_user']:.4f}; "
         f"Lift: {e['frequency']['lift_pct']:.2f}%",
         "Night orders per assigned user since launch."),
    ]

    queries = sql_blocks(root / "sql" / "12_questions.sql")
    md = ["# Answers Table: 12 Business Questions", ""]
    md.append("| Q | Answer | Definition / reconciliation |")
    md.append("|---:|---|---|")
    for n, answer, definition in answers:
        md.append(f"| {n} | {answer} | {definition} |")

    md += ["", "## Exact SQL With Every Answer", ""]
    for n, (_, answer, _) in enumerate(answers, start=1):
        md.append(f"### Q{n}")
        md.append(f"**Answer:** {answer}")
        md.append("```sql")
        md.append(queries[n - 1])
        md.append("```")
        md.append("")

    md += [
        "## Data / Edge-Case Flags",
        "",
        f"- Raw rows: {audit['raw_rows']:,}",
        f"- Exact duplicate rows removed: {audit['exact_duplicate_rows_removed']:,}",
        f"- Near duplicate order_id rows removed: {audit['near_duplicate_order_rows_removed']:,}",
        f"- Duplicate order_id groups with status conflicts: {audit['duplicate_order_id_groups_with_status_conflicts']:,}",
        f"- City labels normalized: {audit['raw_city_spelling_variants']:,} raw variants to {audit['normalized_city_spelling_variants']:,} canonical variants.",
        f"- Noncanonical city rows: {audit['city_noncanonical_raw_rows']:,} before normalization; {audit['city_noncanonical_rows_after_normalization']:,} after.",
        f"- Test rows: {audit['test_rows_raw']:,} raw; {audit['test_rows_after_dedup']:,} after deduplication; {audit['test_rows_removed']:,} removed.",
        f"- UTC/Z raw timestamps: {audit['utc_stamped_raw_rows']:,} raw; {audit['utc_stamped_rows_after_test_removal']:,} in the timestamp-converted cleaned set.",
        f"- UTC->IST timestamp conversion: {audit['utc_rows_converted_to_ist']:,} retained UTC rows converted; {audit['timestamp_parse_failures']:,} failures.",
        f"- Refund rows: {audit['refund_rows_raw']:,} raw; {audit['refund_rows_after_exact_dedup']:,} after exact dedup; {audit['refund_rows_after_order_id_dedup']:,} after order dedup; {audit['refund_rows_remaining']:,} retained.",
        f"- Refund rows linked to original delivered order IDs: {audit['refund_rows_linked_to_delivered']:,}",
        f"- Unlinked refund rows: {audit['refund_rows_unlinked_to_delivered']:,}",
        f"- Refund event/order hour-band differences: {audit['refund_event_vs_order_hour_band_differences']:,} (refunds attributed to the original order's band).",
        f"- Night-enabled store-nights with zero orders: {audit['night_store_nights_with_zero_orders']:,}",
        f"- Fixed night-store cost allocated: INR {audit['night_store_cost_allocated_total']:,.2f} of INR {audit['night_store_cost_total']:,.2f}.",
        f"- Delivered customers missing experiment assignment: {e['missing_assignment_delivered_customers']:,}",
        "- Net GMV subtracts refund GMV abs by city; refund rows are not counted as delivered orders.",
        "- Night store cost is 2,300 INR for each night-enabled store-night since 28 September; store-night cost is spread over that store-night's night orders.",
    ]
    (root / "report" / "answers_table.md").write_text("\n".join(md), encoding="utf-8")

    # CFO memo
    night_cm = cm["Night"]
    day_cm = cm["Day"]
    memo = [
        "# M6 — CFO Memo: Zippto Night Owl",
        "",
        "## Decision",
        (
            "**Do not scale the free-delivery night experiment as-is.** Pause rollout expansion until store-night "
            "economics and refund severity are corrected; optimize the offer or coverage rather than funding "
            "a structurally negative night product."
        ),
        "",
        "## Three Quantitative Proofs",
        "1.",
        f"Night contribution margin is **INR {night_cm:,.2f} per order** versus **INR {day_cm:,.2f} per order** during the day.",
        "2.",
        f"The night refund rate is **{refund_rate['Night']:.2f}%** versus **{refund_rate['Day']:.2f}%**.",
        "3.",
        (
            f"The free-delivery experiment yields **{e['frequency']['free_delivery']['night_orders_per_assigned_user']:.4f} night "
            f"orders/assigned user** versus **{e['frequency']['control']['night_orders_per_assigned_user']:.4f}**, "
            f"or **{e['frequency']['lift_pct']:.2f}% lift**."
        ),
        "",
        "## Key Risks",
        "- Night store fixed-cost allocation can erase margin if store utilization stays sparse.",
        "- Negative margin may vary by city and hour; Hyderabad and Gurugram require the closest review.",
        "- Refund rates, duplicate handling, UTC/IST conversion, and test-order removal materially affect unit economics.",
        "- Experiment results can change as weekly novelty fades; use the Week 9–16 readout.",
        "",
        "## M7 AI Judgment",
        "- **Where AI helped:** AI automated schema profiling, duplicate and timestamp classification, SQL generation, statistical calculations, and report assembly.",
        f"- **How verified:** Reconciled {audit['raw_rows']:,} raw rows through {audit['rows_after_exact']:,} after exact deduplication, {audit['rows_after_near_dedup']:,} after order-id deduplication, and {audit['delivered_orders_clean']:,} delivered rows. Confirmed {audit['utc_stamped_raw_rows']:,} raw Z-stamped timestamps, converted all {audit['utc_rows_converted_to_ist']:,} retained UTC rows to IST with {audit['timestamp_parse_failures']:,} parse failures across cleaned rows; linked {audit['refund_rows_linked_to_delivered']:,}/{audit['refund_rows_remaining']:,} refunds to parent orders; counted {audit['night_store_nights_with_zero_orders']:,} zero-order nights among {audit['night_store_nights_since_launch']:,} store-nights and reconciled INR {audit['night_store_cost_allocated_total']:,.2f} allocated against INR {audit['night_store_cost_total']:,.2f} scheduled.",
        f"- **Concrete AI mistake caught:** An early draft treated a refund row's timestamp/hour band as the refunded order's. Refund IDs actually end in `-R`; checking the parent order ID revealed {audit['refund_event_vs_order_hour_band_differences']:,} refunds whose event hour band differed from their original order. I changed attribution to the linked order before finalizing refund rates and margin.",
    ]
    (root / "report" / "cfo_memo.md").write_text("\n".join(memo), encoding="utf-8")

    total = u["since_launch_total"]
    unit_md = [
        "# Unit Economics Since Launch",
        "",
        "## Full Waterfall",
        "",
        f"- GMV: INR {total['gmv']:,.2f}",
        f"- Less discounts: INR {total['discount']:,.2f}",
        f"- GMV net of discount: INR {total['gmv_net_of_discount']:,.2f}",
        f"- Add delivery fees: INR {total['delivery_fee']:,.2f}",
        f"- Net revenue: INR {total['net_revenue']:,.2f}",
        f"- Less rider cost: INR {total['rider_cost']:,.2f}",
        f"- Less packaging cost: INR {total['packaging_cost']:,.2f}",
        f"- Less night store cost: INR {total['night_store_cost']:,.2f}",
        f"- Less refund margin impact: INR {total['refund_margin_impact']:,.2f}",
        f"- Contribution margin: INR {total['contribution_margin']:,.2f}",
        "",
        "## Night vs Day",
        "",
        f"- Night: **INR {cm['Night']:,.2f} contribution margin per order**",
        f"- Day: **INR {cm['Day']:,.2f} contribution margin per order**",
        f"- Night is {'margin-positive' if u['night_positive'] else 'margin-negative'}.",
        "",
        "Charts: `report/charts/waterfall.png`, `report/charts/night_vs_day_cm.png`, "
        "`report/charts/cm_by_hour.png`, `report/charts/cm_by_city.png`.",
    ]
    (root / "report" / "unit_economics.md").write_text("\n".join(unit_md), encoding="utf-8")

    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(root / "report" / "report.pdf"), pagesize=A4)
    story = []
    for line in memo:
        if line.startswith("# "):
            story.append(Paragraph(line[2:], styles["Title"]))
        elif line.startswith("## "):
            story.append(Spacer(1, 10))
            story.append(Paragraph(line[3:], styles["Heading2"]))
        elif line.startswith("- "):
            story.append(
                Paragraph(f"&#8226; {line[2:].replace('**', '')}", styles["BodyText"])
            )
        elif line.strip():
            story.append(Paragraph(line.replace("**", ""), styles["BodyText"]))
        else:
            story.append(Spacer(1, 4))
    doc.build(story)


if __name__ == "__main__":
    main()
