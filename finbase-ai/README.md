# FinBase AI
### Intelligent Financial Support Assistant

Omprakash Karri · [GitHub](https://github.com/OMPRAKASHKARRI) · [LinkedIn](https://www.linkedin.com/in/omprakash-karri/)

FinBase customers need policy answers they can check. Ask a question, follow up with a different repayment period, and expand evidence to open the original page. The six included financial PDFs are the entire corpus. Without a Groq key the app displays labeled excerpts.

```mermaid
flowchart LR
 PDFs --> PyMuPDF --> Sections
 Sections --> MiniLM --> FAISS
 Sections --> BM25
 React --> FastAPI --> Rewrite
 Rewrite --> FAISS
 Rewrite --> BM25
 FAISS --> Fusion
 BM25 --> Fusion
 Fusion --> Gate
 Gate -->|weak| Abstain
 Gate -->|evidence| Groq --> Validation --> React
 Gate -->|key absent| Excerpts --> React
```

## Windows quick start
Open the extracted finbase-ai folder in VS Code with Python 3.11 and Node 22.12+ installed. First launch needs network access for model weights.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if (!(Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
code backend\.env
Set-Location backend
..\.venv\Scripts\python.exe indexer.py
..\.venv\Scripts\python.exe -m uvicorn main:app --port 8000
```

In a second terminal at the project root run

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open http://localhost:5173 and http://localhost:8000/docs. For Docker Desktop copy the backend environment file as above and run `docker compose up --build` from the root instead. Compose runs the Vite development server for local use.

## Configuration
Only backend/.env receives GROQ_API_KEY. GROQ_MODEL defaults to openai/gpt-oss-120b, the model used for the live audit. Existing installations using an unavailable Llama model should update this setting and restart Uvicorn. Check [Groq model migrations](https://console.groq.com/docs/deprecations) for alternatives. CORS_ORIGINS lists exact comma-separated browser origins. CANDIDATES controls depth per retriever, RRF_K dampens rank differences, TOP_K limits passages and MIN_SCORE gates the best dense similarity. EVAL_INTERVAL_SECONDS sets the delay between live evaluation questions, with a minimum of six seconds. For a remote API set VITE_API_URL in frontend/.env to the backend origin without a trailing slash and rebuild.

## Engineering choices
backend/indexer.py removes contents links and groups clauses across page breaks, labels two rate tables, normalizes extracted currency and uses the actual tokenizer to cap overlapping windows. Deterministic IDs link text to PDFs. MiniLM keeps CPU inference practical. FAISS exact inner products on unit vectors avoid approximate search errors at this scale. BM25 preserves literal terms like NOC. backend/rag.py combines ranks, boosts heading matches and prioritizes policy over repeated examples. A low best similarity triggers abstention. The prompt requests JSON, exact restrictions and evidence IDs. Unknown IDs and unsupported numbers trigger excerpt mode. Only the server constructs source cards.

An evidence check requires content words to appear together and checks loan product modifiers. For foreclosure scenarios the server parses the restriction, rates and time boundaries directly from the primary clause. It separates the current question from the prior topic and checks the applicable outcome before returning a generated answer. Customer-provided durations cannot justify new percentages or fees.

backend/main.py exposes FastAPI. frontend/src contains the React client. History lives in localStorage, with up to four prior topic questions sent per chat. A short follow-up without a topic prompts clarification. evaluation contains hand-written targets and results. No server chat database is required.

## Evidence from testing
Hybrid retrieval held Hit@1 at 88.24%, Hit@3 at 97.06%, Hit@5 at 100% and MRR at 0.9289 on 34 supported cases. Negative rejection improved from 3/4 to 4/4 on the same split.

The final full Groq run returned 32 generated answers, two excerpt fallbacks and four abstentions. Automated checks scored answer correctness and groundedness at 32/34, exact citation match at 26/34, numerical correctness at 25/26 and policy conditions at 7/7. These are heuristics. The full run predates two final validator refinements. The separate targeted retest does not replace those scores.

71 backend and four frontend tests passed. See the [final audit](FINAL_AUDIT.md), [evaluation methodology](docs/EVALUATION.md), [raw report](evaluation/results/generation.json) and [test commands](docs/TESTING.md).

## Limits and next steps
The unsupported mortgage refinance question now abstains. Four negative examples provide limited evidence of generalization. Repeated FAQs can conflict with primary clauses. Numeric and lexical checks cannot prove semantic correctness. Add more unseen questions, human claim review and a cross-encoder before relying on this for customer decisions. History is readable on a shared device. Clear it after demos. Never enter sensitive information.

[Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Deployment](docs/DEPLOYMENT.md) · [Video](docs/VIDEO_SCRIPT.md) · [Interview](docs/INTERVIEW_PREPARATION.md) · [Submission](docs/SUBMISSION_CHECKLIST.md)
