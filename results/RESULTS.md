# TTC Subway Delay Chatbot: with vs without the business glossary

Model: `qwen2.5-coder:7b`  |  Questions: 50  |  Run: 2026-12-08 10:32 UTC

| Condition | Correct | Accuracy | Queries that still errored |
|---|---|---|---|
| baseline | 15 / 50 | 30.0% | 0 |
| glossary | 31 / 50 | 62.0% | 0 |

| Category | baseline | glossary |
|---|---|---|
| basic | 9/10 | 10/10 |
| glossary | 5/15 | 10/15 |
| time | 1/10 | 5/10 |
| value_mapping | 0/15 | 6/15 |

Questions only the baseline got right: 0. Only the glossary run got right: 16. Exact McNemar test: p < 0.0001.

Forecast questions (the bot must call the prediction tool with the right place, day and hour): baseline 9/10, glossary 9/10.

## Every question

| ID | Category | Question | baseline | glossary |
|---|---|---|---|---|
| b01 | basic | How many incidents are in the data? | right | right |
| b02 | basic | How many incidents were logged in 2024? | right | right |
| b03 | basic | What is the longest single delay in minutes? | right | right |
| b04 | basic | How many distinct delay codes appear in the data? | right | right |
| b05 | basic | How many incidents were logged on Mondays? | right | right |
| b06 | basic | How many incidents involved northbound trains? | wrong | right |
| b07 | basic | What is the latest date in the data? | right | right |
| b08 | basic | How many different stations are in the stations table? | right | right |
| b09 | basic | Which day of the week has the most incidents? | right | right |
| b10 | basic | How many incidents started in the 8 a.m. hour (8:00-8:59)? | right | right |
| g01 | glossary | How many delays were there in 2025? | wrong | right |
| g02 | glossary | How many minutes of delay did the subway have in 2024? | right | right |
| g03 | glossary | What was the average length of a delay in 2025, in minutes? | wrong | right |
| g04 | glossary | What percentage of incidents in 2025 caused no delay? | right | right |
| g05 | glossary | Which station was the worst for delays in 2025? | wrong | right |
| g06 | glossary | How many delays happened during rush hour in 2025? | wrong | wrong |
| g07 | glossary | How many delays were there on weekends in 2024? | wrong | right |
| g08 | glossary | How many delays were caused by disorderly patrons in 2025? | wrong | wrong |
| g09 | glossary | How many delays in 2025 were medical emergencies? | wrong | wrong |
| g10 | glossary | How many minutes of delay did people on the tracks cause in 2024? | wrong | right |
| g11 | glossary | How many delays in 2025 came from passenger alarms where nothing was wrong? | wrong | wrong |
| g12 | glossary | How many incidents used a code that is missing from the TTC's code list? | right | right |
| g13 | glossary | What was the average gap between trains during delays in 2025, in minutes? | right | right |
| g14 | glossary | What is the full name of the line with the most delay minutes in 2025? | right | right |
| g15 | glossary | On average, how many delays were there per day in 2025? | wrong | wrong |
| v01 | value_mapping | How many delays were at Bloor station in 2025? | wrong | right |
| v02 | value_mapping | How many delays happened at Dundas station in 2024? | wrong | wrong |
| v03 | value_mapping | How many delays were at Eglinton West station in 2025? | wrong | wrong |
| v04 | value_mapping | How many delays were on the Bloor-Danforth line in 2025? | wrong | right |
| v05 | value_mapping | How many delays were on the Sheppard line in 2024? | wrong | right |
| v06 | value_mapping | How many delays were there on the Scarborough RT in 2022? | wrong | right |
| v07 | value_mapping | How many delays were at Union station in 2025? | wrong | right |
| v08 | value_mapping | How many delays were at VMC in 2025? | wrong | wrong |
| v09 | value_mapping | How many delays were at Queen's Park station in 2024? | wrong | right |
| v10 | value_mapping | How many delays were at Sheppard-Yonge on Line 4 in 2025? | wrong | wrong |
| v11 | value_mapping | How many delays were caused by door problems in 2025? | wrong | wrong |
| v12 | value_mapping | How many delays were caused by signal problems in 2024? | wrong | wrong |
| v13 | value_mapping | How many weather-related delays were there in 2025? | wrong | wrong |
| v14 | value_mapping | How many delays happened at Downsview station in 2019? | wrong | wrong |
| v15 | value_mapping | How many delays in 2025 were caused by staff shortages (no operator or collector available)? | wrong | wrong |
| t01 | time | Which month number of 2025 had the most delays? | wrong | right |
| t02 | time | How many delays were there in each year from 2018 to 2025? | wrong | wrong |
| t03 | time | Which hour of the day had the most delays in 2025? | wrong | wrong |
| t04 | time | How many delays were there in the first quarter of 2026 (January to March)? | right | right |
| t05 | time | Which date in 2025 had the most delays, and how many were there? | wrong | right |
| t06 | time | How many delays started between midnight and 1:59 a.m. in 2025? | wrong | wrong |
| t07 | time | By how many minutes did total delay time change from 2024 to 2025 (2025 minus 2024)? | wrong | wrong |
| t08 | time | How many delays were there on Christmas Day 2024? | wrong | right |
| t09 | time | What were the top 3 stations by number of delays in 2025? | wrong | right |
| t10 | time | On average, how many minutes of delay were there per day in October 2026? | wrong | wrong |
