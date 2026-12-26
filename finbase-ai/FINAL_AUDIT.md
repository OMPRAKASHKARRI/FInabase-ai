# Final audit · FinBase AI

**Ready for a supervised local demonstration with limitations.** The working tree retains the original architecture, visual layout, six source documents, annotated benchmark and scoring rules. Git ignores the local credential file. No credentials were changed, no files were published and no remote deployment was started.

## What changed

- **Context.** A restricted word-list test lost product context when a follow-up introduced new wording. The frontend now sends bounded user turns with opaque source IDs. FastAPI checks those IDs, looks up the authoritative metadata, then combines product, lexical, semantic and time-unit signals. A new subject can stand alone. A vague question with no usable anchor requests clarification. Old chat history is still readable.
- **Citations.** Four baseline misses involved FAQs. A fifth involved valid evidence for a tax qualification. A separate evidence selector checks product names, tier, single-line overlap and unique claims. It preserves supplemental evidence and worked examples. The source preview chooses the best matching page in the verified range.
- **Reliability.** Strict JSON schema and numerical validation, short bounded retries, Retry-After handling, narrow source fallback and content-free structured diagnostics protect the response path. Provider failures and skipped cases receive no generation credit. Interrupted evaluations can resume while rechecking stored citations.
- **Frontend.** The block-bodied scroll effect and interrupted-turn recovery are preserved. A DOM test exercises a promise-returning scroll method, all six categories, local history, topic changes and PDF anchors. No visual redesign was made.

## Verification
129 automated tests passed and none failed. All original 71 backend tests remain. Hybrid MRR was 0.9289 and Hit@5 was 100%. The separate conversation suite returned the expected evidence for 49/49 supported messages and rejected 4/4 unsupported messages. The provider-independent candidate check matched 33/34 exact citation sets and covered all target locations. This does not certify 95% end-to-end generated citation accuracy.

See [test report](docs/FINAL_TEST_REPORT.md), [methodology](docs/EVALUATION.md), [conversation behavior](docs/CONVERSATION_MEMORY.md), [citation cases](docs/CITATION_ANALYSIS.md) and [commands](docs/TESTING.md).

## Remaining limitations
- The live Groq comparison is incomplete. Seventeen original supported cases generated answers, one returned an excerpt and sixteen were skipped after provider throttling. The four unsupported cases abstained. The separate conversational evaluation had no available generation quota. Do not quote the candidate score as production citation accuracy.
- Case 16 includes a valid extra source for GST. Sixteen of the seventeen generated answers exactly matched the targets. All seventeen covered the expected locations. The subset is too small and incomplete for comparison with the full original run.
- Browser automation was unavailable. DOM tests passed the blank-screen regression including all six category cards. Check native browser rendering, clipboard, mobile layout and PDF navigation manually.
- Topic routing, claim support, source selection and automatic grading remain heuristic. The local browser history is not confidential on a shared device. Before scaling, add access control, distributed rate limits and quota monitoring.

## Handoff
1. Follow [the local commands](docs/TESTING.md). Keep the existing private backend environment file.
2. When provider quota allows, run the original evaluation with --generate --resume, then the separate conversation evaluation with --generate. For an independent run after a prompt or dataset change, archive results and rerun without --resume.
3. Confirm all source exceptions and native UI checks before any release. Publishing, cloud testing, recording and submission were outside this run.
