# Experiment Readout: Free Delivery vs Control

**Assigned users:** 42000
- Control: 20,902
- Free delivery: 21,098
- SRM chi-square p-value: 0.338879
- City balance chi-square p-value: 0.492489

## Primary Metrics

| Metric | Control | Free delivery | Difference / Lift | Welch p | 95% bootstrap CI |
|---|---:|---:|---:|---:|---:|
| Night-order conversion | 21.18% | 21.53% | 1.67% | 0.377278 | [-0.40 pp, 1.13 pp] |
| Night orders / assigned user | 0.6501 | 0.7467 | 14.85% | 1.66098e-10 | [0.0688, 0.1264] |
| Night AOV | INR 474.54 | INR 475.54 | 0.21% | 0.707181 | [INR -4.07, INR 6.09] |
| Night contribution margin / order | INR -11.17 | INR -35.74 | INR -24.57 | 6.70094e-290 | [INR -25.87, INR -23.27] |

## Weekly Novelty (Weeks 9–16)

| Week | Control night orders/user | Free-delivery night orders/user | Control CM/order | Free CM/order |
|---:|---:|---:|---:|---:|
| 9 | 0.0794 | 0.1084 | INR -7.42 | INR -31.61 |
| 10 | 0.0789 | 0.1003 | INR -8.22 | INR -33.53 |
| 11 | 0.0851 | 0.0954 | INR -8.62 | INR -33.93 |
| 12 | 0.0790 | 0.0904 | INR -14.21 | INR -37.74 |
| 13 | 0.0801 | 0.0883 | INR -13.13 | INR -38.84 |
| 14 | 0.0815 | 0.0917 | INR -11.63 | INR -35.47 |
| 15 | 0.0819 | 0.0880 | INR -13.81 | INR -38.19 |
| 16 | 0.0843 | 0.0842 | INR -12.32 | INR -38.09 |

## Bonus: Cannibalization vs Halo

Night users place **3.4391 day orders/user**; non-night users place **3.4373 day orders/user**, a **0.05% lift** (Welch p=0.960211).