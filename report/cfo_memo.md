# M6 — CFO Memo: Zippto Night Owl

## Decision
**Do not scale the free-delivery night experiment as-is.** Pause rollout expansion until store-night economics and refund severity are corrected; optimize the offer or coverage rather than funding a structurally negative night product.

## Three Quantitative Proofs
1.
Night contribution margin is **INR -24.36 per order** versus **INR 94.88 per order** during the day.
2.
The night refund rate is **2.72%** versus **1.81%**.
3.
The free-delivery experiment yields **0.7467 night orders/assigned user** versus **0.6501**, or **14.85% lift**.

## Key Risks
- Night store fixed-cost allocation can erase margin if store utilization stays sparse.
- Negative margin may vary by city and hour; Hyderabad and Gurugram require the closest review.
- Refund rates, duplicate handling, UTC/IST conversion, and test-order removal materially affect unit economics.
- Experiment results can change as weekly novelty fades; use the Week 9–16 readout.

## M7 AI Judgment
- **Where AI helped:** AI automated schema profiling, duplicate and timestamp classification, SQL generation, statistical calculations, and report assembly.
- **How verified:** Reconciled 340,249 raw rows through 339,116 after exact deduplication, 336,547 after order-id deduplication, and 316,981 delivered rows. Confirmed 102,224 raw Z-stamped timestamps, converted all 100,886 retained UTC rows to IST with 0 parse failures across cleaned rows; linked 10,005/10,005 refunds to parent orders; counted 0 zero-order nights among 56 store-nights and reconciled INR 2,060,800.00 allocated against INR 2,060,800.00 scheduled.
- **Concrete AI mistake caught:** An early draft treated a refund row's timestamp/hour band as the refunded order's. Refund IDs actually end in `-R`; checking the parent order ID revealed 4,303 refunds whose event hour band differed from their original order. I changed attribution to the linked order before finalizing refund rates and margin.