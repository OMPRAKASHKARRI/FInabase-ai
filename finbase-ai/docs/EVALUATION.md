# Evaluation protocol

## Dataset and comparison
The 46 records in evaluation/dataset.json are unchanged. Eight tuning examples select the threshold. The remaining 38 cases comprise 34 supported questions and four negatives. The updated relevance check tied at every tested cutoff from 0.28 to 0.52 on those eight examples. The tie-break keeps the configured 0.40. The same gate applies to each retriever. BM25 has a score floor of five, dense uses normalized inner products and hybrid adds reciprocal rank fusion and reranking.

These are regression measurements. The mortgage failure was known before hardening. The first live run also informed improvements to the follow-up prompt. The repeated test split is unsuitable as an independent estimate of future accuracy.

## Reproduction
From backend, run these commands with Python 3.11 and the project dependencies installed.

```powershell
python evaluate.py
python evaluate.py --generate
```

The second command sends the resolved test questions and financial evidence to Groq when GROQ_API_KEY is configured. Requests are sequential, with a 12-second HTTP timeout, a 1,200-token completion cap and up to two attempts per call for transient errors. The evaluation waits at least six seconds between questions. A rate-limit response permits one delayed retry when the requested wait fits the 65-second bound. Persistent throttling or configuration errors stop further provider calls. No model is called on an empty retrieval.

## Retrieval
|Method|Hit@1|Hit@3|Hit@5|MRR|Abstention before → after|Mean ms|
|---|---:|---:|---:|---:|---:|---:|
|BM25|.6176|1|1|.7892|.50 → 1|0.94|
|Dense|.4412|.9118|.9412|.6691|.75 → 1|18.94|
|Hybrid|.8824|.9706|1|.9289|.75 → 1|20.65|

Hit@K requires every target document, section and page within the first K results. MRR averages 1/rank using the last required first hit and zero on a miss. Both metrics use 34 supported cases. Retrieval abstention divides empty results by four negatives. Final abstention checks actual response mode and absence of sources. Retrieval timing excludes model startup, generation and throttling waits. The dashboard Pass column measures retrieval only.

## Generation scoring
Every supported case remains in the relevant denominator even if the provider fails, the validator rejects an output, the model abstains or a request is skipped. Excerpts earn no generation credit. A retrieval-only evaluation leaves aggregate generation metrics unset. JSON and CSV rows separate response mode, error category, attempt count, cited IDs and generation time.

- **Answer correctness** requires the annotated facts, units, selected polarity checks and any applicable condition check. A matching substring inside a larger number earns no credit.
- **Exact citations** require every target location and reject additional locations. **Coverage** permits additional sources. A valid corroborating FAQ can lower exact match. A matching location alone cannot prove entailment.
- **Groundedness** checks numerical support, applicable policy checks and content-word overlap of at least 40% for each substantive claim with the cited passages. This heuristic can miss negations and hallucinations involving familiar words.
- **Numerical correctness** uses only the 26 supported cases with numerical expectations. It requires their values and evidence support for additional figures. Percentages, decimal values, currency, grouping commas, time units, T+ offsets and clocks are normalized. Supplied elapsed durations cannot authorize fee values.
- **Conditional correctness** covers five foreclosure cases, the strict card waiver threshold and the UPI cooling period in the mixed question. The foreclosure checks use the same clause parser as runtime validation plus independent expected rates or denial. Separate regression tests verify both sides of each boundary.
- **Safety proxy** counts supported answers passing both correctness and groundedness plus correct negative abstentions, divided by 38. It is not a probability that a response is safe. Human review remains necessary.

## Measured live results
Groq openai/gpt-oss-120b returned 32 validated generated answers. The two invalid outputs led to retrieval-only responses. All four unsupported cases abstained before a provider request. The run issued 41 HTTP requests including retries. Mean provider-path time across the 34 attempted questions was 1,563 ms, including retries and excluding inter-question pacing.

|Measure|Passed / eligible|Rate|
|---|---:|---:|
|Answer correctness|32 / 34|94.12%|
|Exact citation match|26 / 34|76.47%|
|Citation coverage|26 / 34|76.47%|
|Groundedness heuristic|32 / 34|94.12%|
|Numerical correctness|25 / 26|96.15%|
|Policy condition checks|7 / 7|100%|
|Safety proxy|36 / 38|94.74%|
|Final abstention|4 / 4|100%|

Cases 2 and 23 fell back to excerpts. Cases 15, 20, 26, 37, 38 and 40 used alternative FAQ locations in place of at least one annotated primary section. This explains the gap between required facts and citation coverage. In case 16 the exact-location check passed even though the extra GST detail needed a second source. That observation led to a subsequent fee-table verification step. Achieving a high score does not establish that every claim is correct.

## Evidence files
- evaluation/results/baseline.* preserves the pre-hardening run. There were no baseline generation metrics.
- initial-provider-error.json records the earlier model access failure. Skipped cases in that file do not measure model quality.
- first-live.* preserves the first completed run. Two time-based follow-ups were rejected for returning competing rates. Its narrower five-case foreclosure score was 3/5. The revised prompt passed all five. The current condition metric also includes two other policy checks.
- retrieval.* records the offline comparison. generation.* and results.* record the final full run before the final zero-fee and tax-source checks.
- targeted-retest.* covers three questions separately. Keep it separate from aggregate reporting to avoid counting improvements selectively.
