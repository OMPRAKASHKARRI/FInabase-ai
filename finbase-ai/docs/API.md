# API
Swagger is at /docs. The OpenAPI schema is at /openapi.json.

|Method and path|Purpose|
|---|---|
|GET /api/health|Loaded model, index readiness and key presence|
|GET /api/stats|Page, document, dimension and vector counts|
|GET /api/documents|Indexed titles and categories|
|GET /api/documents/sample_5|Metadata. Append ?pdf=true#page=3 to preview|
|GET /api/evaluation/results|Saved report or empty object|
|POST /api/chat|Question, optional UUID session_id and history array of prior user topics|

```powershell
Invoke-RestMethod http://localhost:8000/api/chat -Method Post -ContentType application/json -Body '{"question":"What about after 30 months?","history":["Personal loan foreclosure charges"]}'
```

Return fields include answer, sources, grounded, mode, response_time_ms and session_id. Modes are rag, retrieval, clarification and abstention. Clarification asks the user to identify a missing topic. Grounded indicates attached evidence only. Sources include chunk ID, document ID, title, filename, section, page range, excerpt and cosine. Requests require Content-Length, up to 16 KiB, four history entries and 1–800 characters per question. Expect 404 for unknown IDs, 413 for size, 422 for validation and 429 above 30 POSTs per client per minute per process.

Each history item can be a legacy question string or an object containing question and chunk_ids. Pass one to five distinct IDs from the preceding answer. The API resolves these against indexed metadata. Stale or invented IDs return 422. Each source now includes preview_page for the best matching page within its original page_number to page_end range. An invalid provider response can trigger one retry and then a single, labeled source excerpt.
