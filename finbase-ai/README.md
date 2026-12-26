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
Open the extracted finbase-ai folder in VS Code with Python 3.11 and Node 22.15+ installed. First launch needs network access for model weights.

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
backend/indexer.py removes contents links and groups clauses across page breaks, labels two rate tables, normalizes extracted currency and uses the actual tokenizer to cap overlapping windows. Deterministic IDs link text to PDFs. MiniLM keeps CPU inference practical. FAISS exact inner products on unit vectors avoid approximate search errors at this scale. BM25 preserves literal terms like NOC. backend/rag.py combines ranks, boosts heading matches and prioritizes policy over repeated examples. A low best similarity triggers abstention. The prompt requests JSON, exact restrictions and evidence IDs. Unknown IDs and unsupported figures trigger one bounded retry, then excerpt mode if validation still fails. Only the server constructs source cards.

An evidence check requires content words to appear together and checks loan product modifiers. For foreclosure scenarios the server parses the restriction, rates and time boundaries directly from the primary clause. It separates the current question from the prior topic and checks the applicable outcome before returning a generated answer. Customer-provided durations cannot justify new percentages or fees.

backend/main.py exposes FastAPI. frontend/src contains the React client. History lives in localStorage, with up to four prior topic questions sent per chat. A short follow-up without a topic prompts clarification. evaluation contains hand-written targets and results. No server chat database is required.

## Conversation and evidence
The React client sends bounded prior questions and opaque source IDs. FastAPI validates IDs and resolves the product and topic using indexed metadata, lexical evidence and local semantic similarity. The original user question is passed separately to Groq. Source selection favors specific policy clauses, recognizes FAQ headings and preserves additional evidence for separate claims. Multi-page sources link to the best matching page.

## Evidence from testing
The original 46-case dataset and scoring criteria are unchanged. On the original split, hybrid Hit@1 was 88.24%, Hit@3 was 97.06%, Hit@5 was 100%, MRR was 0.9289 and 4/4 unsupported cases abstained. Before generation, selected passages matched 33/34 exact source sets and covered 34/34. This measures the selector alone.

The independent conversation suite sent 53 requests using the actual frontend history helper. Offline retrieval included the expected policy for all 49 supported requests. All four unsupported requests abstained. These are regression cases, not unseen generalization.

The latest live Groq run was rate-limited. Of 34 supported cases, 17 produced generated answers, one returned an excerpt and 16 were skipped. The generated subset covered 17/17 expected locations and matched 16/17 exact source sets. Conversational generation remains unmeasured. Do not compare this subset with a complete benchmark.

113 backend tests and 16 frontend tests passed. See [live generation results and limitations](docs/FINAL_TEST_REPORT.md), the [archived baseline](evaluation/results/pre-targeted/results.json), [citation review](docs/CITATION_ANALYSIS.md), [conversation memory](docs/CONVERSATION_MEMORY.md), [audit](FINAL_AUDIT.md) and [verification commands](docs/TESTING.md).

## Limits and next steps
The unsupported mortgage refinance question now abstains. Four negative examples provide limited evidence of generalization. Repeated FAQs can conflict with primary clauses. Numeric and lexical checks cannot prove semantic correctness. Add more unseen questions, human claim review and a cross-encoder before relying on this for customer decisions. History is readable on a shared device. Clear it after demos. Never enter sensitive information.

[Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Deployment](docs/DEPLOYMENT.md) · [Video](docs/VIDEO_SCRIPT.md) · [Interview](docs/INTERVIEW_PREPARATION.md) · [Submission](docs/SUBMISSION_CHECKLIST.md)
