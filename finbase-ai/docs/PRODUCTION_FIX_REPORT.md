# FinBase production fixes

## Findings and changes

The original validator collected typed values into a set across the entire answer. A rejected 25% and an asserted 25% looked identical. With the FD table selected, `supported_numbers` returned false, `validate` raised ValueError, and `respond` retried once before returning an excerpt. Both failures were logged as `invalid_output`. This path was reproduced locally. The historical logs do not establish the exact wording of the production completion.

- **backend/facts.py** checks individual occurrences in clauses, normalizes common written numbers, and distinguishes elapsed time from financial thresholds. A repeated unsupported figure needs a matching user value, a narrowly scoped denial and contradictory policy evidence. FD maxima come from the rate columns. The initial UPI ceiling comes from the PIN reset restriction. The foreclosure schedule and surcharge checks still apply.
- **backend/evidence.py and backend/rag.py** address a ranking reversal. For the Sunday midnight question, hybrid retrieval originally placed the Video KYC section first at 0.6904. The lexical shortlist favored dormancy at 0.3176. The revised search expands timing and prerequisite intent, checks the heading and policy body, and rejects a dormancy-only candidate for verification hours. The global similarity cutoff stays unchanged.
- **backend/rag.py** prompts for corrections without repeating false figures. The provider path now separates response parsing, schema, citation, numerical, condition, transport and provider failures. A process-local lock protects a monotonic cooldown. Retry-After supports seconds, fractions and HTTP dates. Repeated throttling increases jittered backoff. At most one retry occurs per generation, with no inline cooldown wait over three seconds. A missing or invalid delay defaults to 60 seconds.
- **backend/main.py** adds optional retry timing and ordered source IDs to the existing response. Logs include a random request ID, stage timings, evidence IDs, failure, mode, retries and cooldown. Distinct questions previously shared one search. Up to four parts now get independent searches and numbered, deduplicated excerpts, with a missing-source marker for each unsupported part. This route uses zero generation calls. Excessive or detected ambiguous combinations ask for separate questions.
- **backend/evaluate.py and backend/conversations.py** recognize the revised failure categories and preserve stopping behavior. Scoring formulas and denominators are unchanged.
- **frontend/src/main.jsx** labels document excerpts, shows the availability notice for generation failures, preserves bullet lines, renders pipe-delimited tables, and keeps a PDF link without repeating the excerpt. The retry deadline persists with the turn. The latest single-question retry is disabled during cooldown.

## Source checks

| Original document | Verified rule |
| --- | --- |
| sample_1.pdf, p. 1 | Highest listed senior FD rate is 8.00% for one year to less than two years. |
| sample_2.pdf, p. 1 | Initial cumulative outward UPI limit is ₹5,000 for 24 hours after PIN reset. |
| sample_5.pdf, p. 3 | Full foreclosure is barred in the first six months. Paying 3% cannot override the restriction. |
| sample_6.pdf, p. 2 | Video KYC operates Monday through Saturday, 9 AM to 8 PM IST, excluding national holidays. |

## Regression tests and results

Added **backend/test_production.py** and **backend/conftest.py** for policy, retrieval, mixed question, failure classification, expiry and concurrent cooldown tests. Each test starts with independent cooldown state. **frontend/app.test.js** adds fallback, table, PDF, countdown, retry and repeated-source coverage.

| Check | Final result |
| --- | --- |
| Python virtual environment, `python -m compileall -q .` | Passed |
| `python -m pytest -v` | 160 passed, including all 113 existing tests. One Starlette TestClient deprecation warning about httpx. |
| `python audit_evidence.py` | Hybrid Hit@1 88.24%, Hit@3 97.06%, Hit@5 100%, MRR 0.9289. Pre-generation exact selection 97.06%, coverage 100%. |
| `python conversations.py` | 53 turns. Retrieval and source checks 100%, including follow-up, switch, isolation and unsupported checks. |
| Offline replay of saved generated answers against current retrieval | 33 of 33 accepted. No new generation metrics. |
| `node --test history.test.js` and `node --test app.test.js` | 9 and 9 passed |
| `npm.cmd run lint` and `npm.cmd run build` | Passed |

The initial runs exposed a missing fallback reference and a React label outside its turn scope. Offline replay also caught a valid scenario rejected because a separate clause contained a policy threshold. All three were fixed and retested. The Vite build required access outside the sandbox to resolve its configuration. Both report-writing Python checks ran in temporary project copies. No existing evaluation reports, PDFs, indexes, deployment configuration or dependencies were changed.

## Limits and manual verification

The denial rules deliberately cover a limited set of expressions. Unrecognized unsupported claims trigger reformulation or document fallback. The validator cannot prove every natural-language claim. Implicit document and GPS questions assume video verification when there is no stronger product context. Splitting is heuristic, and multipart evidence is limited to one primary passage per question and 12,000 characters in total. Cooldown state is shared within one Python process and resets on restart. No live provider run, deployment or Render memory measurement was performed.

From the workspace root, after cooldown, use PowerShell with the existing backend environment. This copies the saved generation report and writes the resumed evaluation into a new directory. Confirm the configured provider key is available before starting. The command can consume Groq quota.

```powershell
Set-Location finbase-ai/backend
$py = '../../.venv/Scripts/python.exe'
& $py -c "import evaluate as e, shutil, tempfile, pathlib; old=e.OUT; e.OUT=pathlib.Path(tempfile.mkdtemp(dir=old,prefix='manual-')); print(e.OUT); shutil.copy2(old/'generation.json',e.OUT); e.run()" --generate --resume
```

For a fresh full live run use the following command in the same directory instead.

```powershell
& $py -c "import evaluate as e, tempfile, pathlib; e.OUT=pathlib.Path(tempfile.mkdtemp(dir=e.OUT,prefix='manual-')); print(e.OUT); e.run()" --generate
```

For a local interactive check start `& $py -m uvicorn main:app` and run `npm.cmd run dev` in the frontend directory with the local API URL. Ask the FD, foreclosure, PIN reset and Sunday questions individually, then together. Check the citations against the table above. During a naturally occurring cooldown verify the countdown and PDF links without repeatedly calling the provider.
