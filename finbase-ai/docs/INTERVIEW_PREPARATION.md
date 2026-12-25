# Explaining FinBase AI
Follow a request in frontend/src/main.jsx. The send function collects prior topics using historyFor, then Axios posts a question and UUID. FastAPI checks Chat, calls resolve and search, then calls respond. The server selects source metadata and returns Reply. React renders Markdown and expands Evidence cards.

1. **What is RAG?** Retrieval finds passages and generation uses those passages to compose a response.
2. **Why use it here?** Fees change and customers need traceable sources.
3. **What is a chunk?** A passage small enough for the embedding encoder.
4. **Why split by section?** A rule and its exceptions often share a heading.
5. **Why overlap?** Repeating 24 tokens gives adjacent windows some common context.
6. **What is a token?** A unit of text produced by the model tokenizer, often part of a word.
7. **What is an embedding?** A numeric representation that places similar meanings near each other.
8. **Why MiniLM?** Its small 384-value vectors and CPU support suit this corpus.
9. **What does normalization do?** It scales each vector to length one.
10. **How is cosine computed?** Divide the dot product by both lengths. Normalized vectors need only the dot product.
11. **What is FAISS?** A library for fast vector comparisons.
12. **Why IndexFlatIP?** It checks every inner product, practical for 270 vectors.
13. **Where is metadata stored?** A JSON array matches the insertion order in FAISS.
14. **How does persistence work?** A content digest names the cache directory.
15. **What is BM25?** A lexical ranking formula rewarding uncommon terms and accounting for passage length.
16. **Why hybrid search?** Keywords catch abbreviations while embeddings capture paraphrases.
17. **What is RRF?** Add reciprocal ranks with an offset so different score scales can be combined.
18. **Why rerank?** Heading matches and primary clauses help distinguish repeated examples.
19. **What is top K?** The maximum number of evidence passages returned.
20. **Is cosine confidence?** No. Similar topics can have different answers.
21. **Why tune separately?** Choosing a cutoff on test questions biases reported performance.
22. **What is Hit@5?** The fraction of supported cases with all required evidence among five results.
23. **What is MRR?** Mean reciprocal rank rewards earlier matches.
24. **What is abstention?** Declining a question when evidence is missing.
25. **What is hallucination?** A claim unsupported by the source, including a real percentage assigned to the wrong period.
26. **How does prompting help?** It specifies evidence boundaries, exceptions and a JSON contract.
27. **Why Groq?** Hosted inference avoids serving a large generator on the API machine.
28. **How are citations checked?** The validator looks up returned IDs in the retrieved set.
29. **What remains risky?** A valid ID may point to text that does not support the claim.
30. **How does FastAPI validate input?** Pydantic checks UUID, text length and history size.
31. **Why keep history client-side?** It avoids shared server memory and database setup.
32. **How does React update chat?** State changes trigger rendering and an effect saves chats locally.
33. **What does Axios do?** It sends JSON requests and exposes responses or errors.
34. **What is CORS?** Browser enforcement of which origins can read API responses.
35. **Where do secrets live?** Only in the backend environment.
36. **What if Groq fails?** Transient errors get bounded retries and the user can inspect source text.
37. **How is the app deployed?** Vercel serves compiled assets and Render runs Uvicorn in Docker.
38. **Why one worker?** Each process loads a model, increasing memory use.
39. **How would you scale?** Batch embeddings, separate ingestion and use shared rate limits and versioned indexes.
40. **How would you improve evaluation?** Add more unsupported near-matches and blind human review of numerical conditions.
