# AI-use log
AI tools (Muse) were used throughout, as the brief allows. Judgement, metric definitions and
verification stayed with me; every number below was produced by running the SQL/Python in this repo.

| Date | Used for | How I checked it |
|---|---|---|
| 21 Dec | Round 2 planning, data-profiling script | Ran it on sample data; read the rules page myself |
| 24 Dec | Decomposition/chart script | Tested on synthetic data with a planted drop; it isolated the driving segment |
| 25 Dec | Live-link page template | Verified it references the exact chart filenames |
| 26 Dec | Dataset profiling (dupes, aliases, pre-launch clicks, budget overruns) | Cross-checked counts in pandas and DuckDB |
| 26 Dec | 15-question SQL, DiD incrementality, Kolkata diagnosis | Reproduced sales' 3x (3.12x) to identify their attribution definition; placebo DiD; sessions vs payment-failure decomposition |
| 26 Dec | FastAPI dashboard + /api/ask analyst, readout PDF | Tested the endpoint locally incl. refusal and ambiguity cases; PDF is exactly 2 pages |
