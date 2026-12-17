# Delay forecaster: test results

Trained on 2023-08-01 to 2025-10-31 and tested on 2025-11-01 to 2026-10-31, a year the model never saw.
"Log loss" and "Brier" are standard scores for probability forecasts (lower is better). "Skill" is the
improvement in log loss over always predicting the overall average.

## Whole line (any delay on Line 1, 2 or 4 in a given hour)

At least one delay started in 30.48% of line-hours in the test year
(21,900 line-hours).

| model | test_logloss | test_brier | logloss_skill_vs_global_pct |
|---|---|---|---|
| global | 0.6167 | 0.2127 | 0.0000 |
| line | 0.5200 | 0.1790 | 15.6880 |
| line x hour | 0.5152 | 0.1768 | 16.4586 |
| line x day type x hour | 0.5099 | 0.1742 | 17.3274 |

Calibration of the line x day type x hour model on the test year (predicted vs actual share of hours with a delay):

| predicted | actual | n |
|---|---|---|
| 0.0194 | 0.0361 | 2242 |
| 0.0354 | 0.0430 | 2138 |
| 0.0455 | 0.0533 | 2344 |
| 0.1798 | 0.2084 | 2039 |
| 0.3157 | 0.3891 | 2300 |
| 0.3516 | 0.3958 | 2135 |
| 0.3834 | 0.4485 | 2134 |
| 0.4230 | 0.4425 | 2398 |
| 0.4780 | 0.4692 | 2140 |
| 0.5794 | 0.5867 | 2030 |

## One station (a delay starting at that station in a given hour)

This is much harder. A delay started in only 1.78% of station-hours
(511,000 station-hours, 70 stations on Lines 1, 2 and 4).
The prior strength for the shrunk model (640) was chosen on the last 6 months of
the training window.

| model | test_logloss | test_brier | logloss_skill_vs_global_pct |
|---|---|---|---|
| global | 0.0896 | 0.0175 | 0.0000 |
| station | 0.0860 | 0.0174 | 4.0233 |
| hour | 0.0860 | 0.0174 | 4.0126 |
| shrunk | 0.0854 | 0.0173 | 4.7248 |
| gbm | 0.0853 | 0.0173 | 4.8444 |

Calibration of the shrunk model on the test year:

| predicted | actual | n |
|---|---|---|
| 0.0036 | 0.0055 | 51237 |
| 0.0066 | 0.0077 | 51047 |
| 0.0082 | 0.0090 | 51171 |
| 0.0097 | 0.0117 | 50950 |
| 0.0113 | 0.0125 | 51100 |
| 0.0133 | 0.0140 | 51184 |
| 0.0158 | 0.0173 | 51038 |
| 0.0197 | 0.0200 | 51121 |
| 0.0263 | 0.0277 | 51098 |
| 0.0445 | 0.0530 | 51054 |

## Notes

- Hour of day, day type and line are useful predictors. The line-level forecast is
  17.3% better than a flat average.
- For a single station in a single hour the signal is weak (about
  4.7% better than a flat average),
  so the chatbot tells you how rare a delay is there.
- Delays rose from 24.48 a day in the training window to 27.06
  in the test year, so forecasts fitted on older data run a little low. The chatbot's tables are refitted on
  everything from 2023-08-01 to 2026-10-31.
- Gradient-boosted trees scored about the same as the shrunk table. The table is used because every number
  in it can be explained ("this station, weekdays at 8am, k of n hours had a delay").
