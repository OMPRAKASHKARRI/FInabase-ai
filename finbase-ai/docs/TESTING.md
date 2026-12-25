# Verification
From the root in PowerShell with the virtual environment installed

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m compileall -q .
..\.venv\Scripts\python.exe indexer.py --force
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe evaluate.py
..\.venv\Scripts\python.exe evaluate.py --generate
Set-Location ../frontend
node --test history.test.js
npm.cmd run lint
npm.cmd run build
```

The generation command uses the configured Groq key and sends test questions and evidence to the provider. Omit it for offline checks. It refreshes the dashboard report. The retrieval-only command writes its own snapshot and switches the dashboard to retrieval-only results.

The backend suite uses real PDF and vector data with simulated provider failures. FastAPI TestClient emitted an httpx deprecation warning. A running Uvicorn smoke check returned 270 chunks and the loan clause on page 3. Manual browser checks remain for layout, dark mode, clipboard permissions, rename/delete, reload, retry and PDF anchors. Verify the deployed provider connection separately before a public demo.
