# TTC Subway Delay Chatbot

Text-to-SQL chatbot for the TTC subway delay data, plus a delay forecaster the bot can call as a tool. Runs locally
on Ollama.

```
python -m ttc ask "Which station was worst for delays in 2025?"
python -m ttc ask "How likely is a delay at Bloor-Yonge on a Monday at 8am?"
```

History questions get turned into SQL over the cleaned incident log, which has 191,104 incidents from Jan 2018 to Oct 2026.
Forecast questions go to the prediction model instead.

## Glossary experiment

The main test is whether a business glossary in the prompt helps a small model write better SQL.
`semantic/business_glossary.yaml` has 15 definitions covering delay vs incident, rush hour, what "worst" means,
renamed stations and so on.

Results with qwen2.5-coder:7b on an RTX 3050 Ti laptop, 50 questions with gold SQL:

| category | n | without | with glossary |
|---|---|---|---|
| basic | 10 | 9 | 10 |
| glossary terms | 15 | 5 | 10 |
| dates and time periods | 10 | 1 | 5 |
| station/line/cause names | 15 | 0 | 6 |
| total | 50 | 15 | 31 |

16 questions fixed, none broken, exact McNemar p < 0.0001. 10 separate forecast questions were 9/10 with and without the
glossary. Full output is in [results/RESULTS.md](results/RESULTS.md), run on 8 Dec 2026.

Still failing: station names the data spells differently (Dundas/TMU, VMC, Eglinton West), cause groups like door and
signal problems, and multi-step date questions. Answers from a 7B model also vary a bit between runs.

`scripts/cross_check_gold.py` recomputes 39 of the 50 gold answers in pandas without SQL. All 39 match and none of the
"top N" questions have ties.

## Cleaning

Most of `ttc/clean.py` is station name handling. The raw data has 2,138 spellings that end up as 75 stations (the 70
open today plus 5 Scarborough RT stations that closed in 2023), with 95.4% of rows matched. Names are truncated at 22 characters, some have the line attached ("YONGE BD STATION" is the
Bloor-Yonge Line 2 platform), some are ranges like "UNION TO ST ANDREW", and Dundas, Eglinton West and Downsview were
renamed to TMU, Cedarvale and Sheppard West. There are also 19 delay codes missing from the TTC's code list (2,118
rows), which are kept with a flag.

Of the 191,104 incidents, 72,126 delayed service by a minute or more. In 2025 Bloor-Yonge had the most delay minutes
(3,118), followed by Eglinton (2,854) and Sheppard-Yonge (2,553). The top cause that year was disorderly/assault/police
with 1,891 delays. The worst hour on Line 1 is Sunday 8am, when service starts, with a delay in 75% of those hours.

## Forecaster

Train Aug 2023 to Oct 2025, test Nov 2025 to Oct 2026. Report in [results/PREDICTION_MODEL.md](results/PREDICTION_MODEL.md).

| target | base rate | model | log loss vs flat average |
|---|---|---|---|
| any delay on a line in an hour | 30.5% | line x day type x hour table | 17.3% better |
| delay at one station in an hour | 1.8% | shrunk station table | 4.7% better |

Line forecasts are well calibrated but come in a bit low for the test year, when delays went from 24.5/day to
27.1/day. Station-hour delays mostly can't be predicted from the time, and the bot tells you that along with the
counts behind the number. GBM did about the same as the shrunk table for stations, so the bot uses the table.

```
> python -m ttc predict "Union" --day friday --hour 5pm
UNION, weekdays 17:00-17:59: a delay starts there in about 4.0% of those hours (history: 29 of 849 hours,
2023-08-01 to 2026-10-31)... Anywhere on Line 1 Yonge-University at that time: 62% chance of at least one
delay (about 1.17 delays and 7.5 delay-minutes per hour on average).
```

## Setup

Python 3.10+

```powershell
cd ttc-subway-delay-chatbot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                   # 12 tests, synthetic data, no model needed

python -m ttc build --raw data/raw    # ~30s, builds data/ttc.db
python -m ttc gold
python scripts/cross_check_gold.py
python -m ttc predict "Bloor-Yonge" --day monday --hour 8am
```

Chatbot needs [Ollama](https://ollama.com/download):

```powershell
ollama pull qwen2.5-coder:7b
python -m ttc ask "How likely is a delay on Line 2 on Saturday at 2pm?"
python -m ttc eval                    # full benchmark, 20-40 min on a laptop
```

New data: `python scripts/download_data.py`, then `build` and `gold` again.

## Notes

- Delays are logged by TTC staff and the logging changed over time (fewer zero-minute incidents in 2018-2021).
- "Between stations" incidents are assigned to the first station named.
- Forecasts are historical averages by station, day type and hour. No weather or live service data.

Data: [TTC Subway Delay Data](https://open.toronto.ca/dataset/ttc-subway-delay-data/), City of Toronto, Open
Government Licence - Toronto.
