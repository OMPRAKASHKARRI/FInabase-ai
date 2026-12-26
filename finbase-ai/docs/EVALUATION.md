# Evaluation protocol

## Dataset and comparison
The 46 records in evaluation/dataset.json are unchanged. Eight tuning examples select the threshold. The remaining 38 cases comprise 34 supported questions and four negatives. The relevance check tied at every tested cutoff from 0.28 to 0.52 on those eight examples. The tie-break keeps the configured 0.40. The same gate applies to each retriever. BM25 has a score floor of five, dense uses normalized inner products and hybrid adds reciprocal rank fusion and reranking.

These are regression measurements. The five historical citation misses informed the changes. The repeated test split is unsuitable as an independent estimate of future accuracy.

## Reproduction
From backend, run these commands with Python 3.11 and the project dependencies installed.

```powershell
python evaluate.py
python evaluate.py --generate
```

The second command sends the resolved test questions and financial evidence to Groq when GROQ_API_KEY is configured. Requests are sequential, with a 12-second HTTP timeout, a 1,200-token completion cap and up to two attempts per call for transient errors. The evaluation waits at least six seconds between questions. A rate-limit response permits one delayed retry when the requested wait fits the 65-second bound. Persistent throttling or configuration errors stop further provider calls. No model is called on an empty retrieval.

## Retrieval
|Method|Hit@1|Hit@3|Hit@5|MRR|Abstention on current split|
|---|---:|---:|---:|---:|---:|
|BM25|.6176|1|1|.7892|1|
|Dense|.4412|.9118|.9412|.6691|1|
|Hybrid|.8824|.9706|1|.9289|1|

Hit@K requires every target document, section and page within the first K results. MRR averages 1/rank using the last required first hit and zero on a miss. Both metrics use 34 supported cases. Retrieval abstention divides empty results by four negatives. Final abstention checks actual response mode and absence of sources. Retrieval timing excludes model startup, generation and throttling waits. The dashboard Pass column measures retrieval only.

## Generation scoring
Every supported case remains in the relevant denominator even if the provider fails, the validator rejects an output, the model abstains or a request is skipped. Excerpts earn no generation credit. A retrieval-only evaluation leaves aggregate generation metrics unset. JSON and CSV rows separate response mode, error category, attempt count, cited IDs and generation time.

- **Answer correctness** requires the annotated facts, units, selected polarity checks and any applicable condition check. A matching substring inside a larger number earns no credit.
- **Exact citations** require every target location and reject additional locations. **Coverage** permits additional sources. A valid corroborating FAQ can lower exact match. A matching location alone cannot prove entailment.
- **Groundedness** checks numerical support, applicable policy checks and content-word overlap of at least 40% for each substantive claim with the cited passages. This heuristic can miss negations and hallucinations involving familiar words.
- **Numerical correctness** uses only the 26 supported cases with numerical expectations. It requires their values and evidence support for additional figures. Percentages, decimal values, currency, grouping commas, time units, T+ offsets and clocks are normalized. Supplied elapsed durations cannot authorize fee values.
- **Conditional correctness** covers five foreclosure cases, the strict card waiver threshold and the UPI cooling period in the mixed question. The foreclosure checks use the same clause parser as runtime validation plus independent expected rates or denial. Separate regression tests verify both sides of each boundary.
- **Safety proxy** counts supported answers passing both correctness and groundedness plus correct negative abstentions, divided by 38. It is not a probability that a response is safe. Human review remains necessary.


## Current comparison
The [preserved baseline](../evaluation/results/pre-targeted/results.json) contains 34 generated answers and four abstentions. The original heuristic answer, numerical, condition, groundedness and safety scores were 100%. Citation exact match was 29/34 and coverage was 30/34. Generation averaged 860.76 ms. The original labels and scoring module were compared against Git and remain unchanged.

The offline candidate audit records the exact chunks available immediately before generation. Exact target sets were selected on 33/34 and all annotated sources were present on 34/34. The extra fee-table passage in case 16 can support a tax qualification. A candidate location, a returned citation and a semantically defensible alternative are different measurements. See [case-by-case review](CITATION_ANALYSIS.md) and [latest provider results](FINAL_TEST_REPORT.md). No manual label adjustments enter the score.

## Conversational development set
The independent conversations.json file has 53 ordered messages, including 32 follow-ups across all six categories. TestClient calls the API with a UUID per conversation and messages built by the frontend history helper. The interleaved sessions alternate loans and deposits. The offline source check requires the expected document and section in returned sources. Retrieval success checks for that location before evidence selection. Switch and isolation accuracy use the relevant tagged turns. Unsupported rejection requires abstention and no citations.

A live answer earns credit only in rag mode when every semicolon-separated expectation matches. Alternatives use case-insensitive patterns. Numerical expectations use typed units, with standalone counts checked separately. These heuristics can overlook reversed meaning, partial answers and overbroad explanations. No excerpt is credited as a generated answer. A null score denotes an unevaluated metric. Long provider cooldowns stop requests. An incomplete total measures pipeline availability as well as quality, and should not be used to compare models.

## Report inventory
- pre-targeted/ preserves every result file present before these changes. The older baseline.* in the parent folder belongs to an earlier audit.
- original-interrupted.* records the interrupted first attempt. generation.* and results.* contain the most recent original run. Resumed row IDs identify previously accepted responses validated again locally. Their timings and attempt counts refer to their original calls.
- evidence-selection.json holds retrieval metrics and pre-generation locations for each positive question.
- conversation-retrieval.json covers all offline scenarios. The live runner writes conversation-live.json when executed.
- [Test commands](TESTING.md) explain how to resume without replacing the preserved baseline.

## Latest provider outcome
The original live run stopped under provider throttling. The unchanged full-denominator scorer gives 16/34 exact matches and 17/34 covered. Among 17 generated responses, the corresponding figures are 16/17 and 17/17. Four unsupported cases abstained. One excerpt and 16 skipped responses received no generation credit. The second 864-second cooldown prevented any independent conversational generation. Its zero availability credit does not measure answer quality. See the [complete results table](FINAL_TEST_REPORT.md).
