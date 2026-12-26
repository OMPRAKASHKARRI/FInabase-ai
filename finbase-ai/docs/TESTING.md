# Test and verification guide

Run from the workspace folder that contains both .venv and finbase-ai. The backend uses the existing Python 3.11 environment. Run the interaction tests with Node 22.15+ or Node 24. The test-only module hook needs a Node release with registerHooks support.

~~~powershell
Set-Location .\finbase-ai\backend
$python = (Resolve-Path ..\..\.venv\Scripts\python.exe).Path
& $python -m compileall -q .
& $python -m pytest -v
& $python audit_evidence.py
& $python conversations.py
Set-Location ..\frontend
node --test history.test.js
node --test app.test.js
npm.cmd run lint
npm.cmd run build
~~~

For a fresh checkout, install backend/requirements.txt and run npm.cmd ci in frontend with development dependencies. The API conversation tests invoke Node directly to execute frontend/src/history.js. They only need Node and the checkout. The React interaction suite uses jsdom, React act, the local JSX transformer and isolated Axios fixtures. It executes the actual main component and supplies a promise-returning scrollIntoView, which exercises the original cleanup error.

## Provider checks
From backend with GROQ_API_KEY configured in backend/.env, run the two evaluations separately when quota permits.

~~~powershell
& $python evaluate.py --generate
& $python conversations.py --generate
~~~

The original evaluation writes the dashboard and generation snapshots. Before rerunning a benchmark, archive any reports you need to preserve. To continue an interrupted run using the same model, dataset, prompt and code, run the command below in place of a new original evaluation. Do not first overwrite the generation snapshot.

~~~powershell
& $python evaluate.py --generate --resume
~~~

The resume option checks the question, context and evidence IDs, then revalidates previous generated answers against the selected passages. It retries incomplete rows. A fresh run is needed for an independent comparison or changed prompt. The runner records long provider cooldowns. Wait for those to expire before additional remote calls. A circuit-open response is never a successful generation.

## Manual check
Start the two services as shown in the README. On desktop and mobile, open Chat, choose Savings accounts and ask “Will I be charged for maintaining zero balance?” Expand the source, confirm the savings policy and open its PDF. Try the UPI cooling-period and KYC holiday questions. Change topics within a conversation, then compare with a new chat. Refresh while a request is running, retry the interrupted turn and confirm the restored messages. Try search, rename, delete, theme, clipboard and evaluation navigation. Verify actual PDF viewer anchors, layout, keyboard focus and scroll behavior. DOM emulation does not check native browser behavior.
