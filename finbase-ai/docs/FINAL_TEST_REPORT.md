# Final test report · 26 December 2026

The project was tested in place with the existing Python 3.11 virtual environment and Node 24 on Windows. No model credentials were edited. There was no deployment or Git push.

## Verification results

|Check|Result|
|---|---|
|Python compileall|Passed|
|Original pytest suite|71 passed|
|New backend regressions|42 passed|
|Frontend history and recovery|9 passed|
|React interaction suite|7 passed as counted by Node, including the parent test|
|Total automated tests|129 passed, 0 failed|
|ESLint and Vite build|Passed|
|Uvicorn smoke checks|Passed over loopback HTTP with generation disabled|

The API checks covered Swagger, health, statistics, the document list, metadata, original PDF bytes and the evaluation route. Chat smoke tests verified all seven loan timing cases, a savings follow-up with source IDs, an ambiguous follow-up, an unsupported question and blank-input rejection. The six original PDFs, original dataset, indexer, scoring code and original tests were compared against the Git version. One Starlette TestClient deprecation warning remains.

The UI suite mounted the React application with jsdom and isolated HTTP fixtures. It clicked all six cards, started new sessions, sent sequential messages, switched topics, verified history selection and recovery of an interrupted request, expanded a reference and checked its PDF page link. A promise-returning scrollIntoView exercised the effect cleanup path. Theme, rename, case-insensitive search, navigation and deletion also passed. The browser integration returned no available session. Native PDF rendering, CSS layout, clipboard access, mobile keyboard behavior and a real tab refresh during network activity remain manual checks.

## Retrieval and evidence
|Measure|Before|After|
|---|---:|---:|
|Hybrid Hit@1|88.24%|88.24%|
|Hybrid Hit@3|97.06%|97.06%|
|Hybrid Hit@5|100%|100%|
|Hybrid MRR|0.9289|0.9289|
|Unsupported rejection|4/4|4/4|

The pre-generation selector exactly matched 33 of 34 source sets and covered 34 of 34. The extra location is a fee schedule with applicable tax information. These are candidate metrics. Generated citations must be measured separately. See the [full mismatch analysis](CITATION_ANALYSIS.md).

## Conversation regression
The independent suite made 53 API calls with Node-generated history. Of 49 supported requests, all 49 retrieved the expected passage and all 49 returned the expected document and section in excerpt mode. All 32 dedicated follow-ups matched. Topic changes passed 3/3, unsupported rejection passed 4/4 and interleaved session checks passed 4/4. Opening prompts are counted in the 49. The source checks for follow-ups, switches and interleaving are subsets. The UPI test checks the cooling period and the 24-hour reset. The loan tests distinguish restriction, ordinary charge and reduced charge. These are development regressions. A source match alone does not establish answer accuracy.

## Live Groq results and limits

The unmodified baseline had 34 generated answers and four abstentions on openai/gpt-oss-120b. The new run was interrupted by HTTP 429. After waiting the requested 864 seconds, a resumed request succeeded and the provider imposed another 864-second cooldown. The runner stopped. The current snapshot includes 16 earlier validated results and the newly generated case 16. These represent 17 distinct generated cases. Case 22 fell back to an excerpt. Sixteen were skipped. Four negatives abstained without a provider call. Repeated attempts are not extra test cases.

|Original benchmark measure|Preserved baseline|Current full denominator, interrupted|Generated subset only|
|---|---:|---:|---:|
|Correct answers|34/34|17/34|17/17|
|Exact citation match|29/34|16/34|16/17|
|Citation coverage|30/34|17/34|17/17|
|Groundedness heuristic|34/34|17/34|17/17|
|Numerical checks|26/26|14/26|14/14|
|Conditional checks|7/7|1/7|1/1|
|Safety proxy|38/38|21/38|17/17|

The official denominator includes skipped and failed generations with zero credit. The subset has different case coverage and cannot establish improved full-run generation quality. The mean provider-path time was 777.83 ms on represented attempts, compared with 860.76 ms originally. This is not a controlled latency comparison. There were no heuristic answer failures among generated responses. Automated checks do not prove factual correctness.

The baseline misses for cases 15 and 20 now cite the annotated primary clauses. Case 16 is covered but requires a second location for GST. Cases 26 and 38 have correct offline candidate sets but no new generated answer. The 95% end-to-end target is unconfirmed.

The separate conversational live command encountered the active cooldown before sending a request. It completed the API scenarios with 49 excerpt responses and four abstentions. No live response received generation credit. Conversational answer correctness is **unmeasured**, including all 32 follow-ups. The zero credit shown by the live-run file is an availability outcome.

## Evidence and next checks
- [Preserved baseline](../evaluation/results/pre-targeted/results.json) and [interrupted snapshot](../evaluation/results/original-interrupted.json)
- [Latest original report](../evaluation/results/generation.json) and [CSV](../evaluation/results/generation.csv)
- [Candidate evidence audit](../evaluation/results/evidence-selection.json)
- [Conversation retrieval](../evaluation/results/conversation-retrieval.json) and [live attempt](../evaluation/results/conversation-live.json)
- [Reproduction commands](TESTING.md)

The last provider response requested waiting until at least 07:09:54 IST on 26 December 2026. That timestamp is a minimum retry time, not a guarantee of quota. With sufficient capacity, resume the original benchmark first, then run the conversation evaluation. Review the source cards and generated conditions before any public demonstration. No cloud services were deployed.
