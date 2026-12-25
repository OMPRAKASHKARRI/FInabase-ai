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
