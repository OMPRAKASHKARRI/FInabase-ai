# FinBase AI ARTH final audit

**25 December 2026 · Local verification complete with limitations.** The project is ready for a supervised demonstration. Public release and submission are pending. No GitHub push or deployment was performed.

## Changes verified

- Parsed the lockout, rate change and outstanding-principal rates from the complete foreclosure clause on page 3, §6.2. An elapsed duration can be repeated in an answer. Quoting a fee in a question does not authorize that fee. A test changes the source rates and cutoff to verify the parser uses evidence.
- Checked 3, 6, 12, 18, 23, 24 and 30 completed months. During the initial six months full foreclosure is prohibited. From six completed months until 24 completed months the charge is 3% of outstanding principal. From 24 completed months it is 1.5%. Regression tests distinguish the sixth and 24th months from completion.
- Added a passage-level check for co-occurring terms and product modifiers. The mortgage refinance false positive now abstains. Agricultural loan exclusions remain retrievable.
- Kept history scoped to the current conversation, cleared stale context on abstention and separated the latest question from earlier topics. Ambiguous follow-ups without a topic ask for clarification.
- Updated the configurable Groq model to openai/gpt-oss-120b after the prior model returned HTTP 404. The existing local key was preserved. The ZIP contains example configuration only.
- Kept the frontend layout and styling. Updated evaluation labels, mode counts and conversation history handling.

## Local verification

|Check|Result|
|---|---|
|Original corpus and forced ingestion|6 unchanged PDFs, 152 pages, 270 vectors of dimension 384|
|Python compilation|Passed|
|Backend pytest|71 passed, one Starlette TestClient deprecation warning about httpx|
|Frontend tests|4 passed|
|ESLint and Vite production build|Passed|
|Loopback Uvicorn|Swagger, health, stats, document list, metadata, PDF and report endpoints returned 200|
|Chat smoke tests with generation disabled|Correct top clause at all seven durations, unsupported abstention, clarification and empty-input rejection|
|Live Groq evaluation|Completed with generated answers, excerpt fallbacks and abstentions recorded separately|

## Before and after
The same 34 supported and four negative test questions were used. The mortgage case was known in advance. This is a regression comparison with a small negative sample.

|Hybrid metric|Original|Final full run|
|---|---:|---:|
|Hit@1|88.24%|88.24%|
|Hit@3|97.06%|97.06%|
|Hit@5|100%|100%|
|MRR|0.9289|0.9289|
|Negative rejection|75%|100%|
|Answer correctness|Unevaluated|32/34|
|Exact citation match and coverage|Unevaluated|26/34 each|
|Groundedness heuristic|Unevaluated|32/34|
|Numerical correctness|Unevaluated|25/26|
|Policy condition checks|Unevaluated|7/7|
|Safety proxy|Unevaluated|36/38|

The first completed Groq run had 12/34 exact citation matches and 3/5 foreclosure passes. The final full run had 26/34 exact matches and 5/5 foreclosure passes. Both runs returned 32 generated answers, two excerpts and four abstentions. The final run used 41 requests including retries. The seven-condition measure adds two checks to the first run's five. Do not compare those denominators directly.

## Exceptions and follow-up verification

The final full run rejected outputs on cases 2 and 23. Six generated responses used alternative FAQ locations (15, 20, 26, 37, 38 and 40), counted as exact citation failures. Human review found that case 16 needed a fee-table citation for the additional GST detail even though it passed the annotated location check.

Two final changes accept a monetary zero for explicit zero-fee service wording and require supporting evidence for a percentage plus GST, including a matching card tier and fee row when adding a table. Replaying the 32 captured generated answers passed validation and added one supporting source on case 16. A separate three-question Groq retest returned generated answers for 16 and 23. Case 2, the extra senior-citizen FD rate, still returned a labeled excerpt after an invalid output. The exact rejected content was not logged. Do not substitute those retests into the full-run counts.

See [evaluation details](docs/EVALUATION.md), [full run](evaluation/results/generation.json) and [targeted retest](evaluation/results/targeted-retest.json). Reports separate retrieval success from generation. Deterministic checks can miss incorrect associations, unsupported language and omitted conditions. They cannot certify financial correctness.

## Remaining manual steps

1. Start both services using [the README](README.md). Keep the local backend/.env private. In a fresh extraction supply GROQ_API_KEY to enable generation.
2. Check the senior-citizen FD fallback and review alternate FAQ citations against their original pages. Try the loan sequence and a topic switch. Verify desktop and phone layouts, dark mode, history, retry, copy and PDF links.
3. Before a public release, confirm PDF distribution rights, test Docker and hosting memory, and verify provider access, public URLs and CORS. Those environments were not tested here.
4. When publishing is authorized, push the repository, deploy the services, record the five-minute demonstration and submit the repository, live application, API documentation and video links.
