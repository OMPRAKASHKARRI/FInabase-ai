# Deployment
1. Create an empty GitHub repository under your account. Confirm redistribution permission for the PDFs before making them public. In the project root run the following, replacing the remote with your repository URL.
```powershell
git init
git add .
git status
git commit -m "Build FinBase financial support assistant"
git branch -M main
git remote add origin https://github.com/OMPRAKASHKARRI/finbase-ai.git
git push -u origin main
```
2. In Groq Console create an API key. Keep it in backend/.env locally and in Render secrets remotely. Check the chosen model supports JSON responses.
3. Connect the repository in Render using New Blueprint and render.yaml. Use the root Docker context. Set GROQ_API_KEY and initially set CORS_ORIGINS to http://localhost:5173. Choose a CPU instance with RAM headroom for Torch and MiniLM. Start around 4 GB and measure peak use. Check /api/health and /docs after startup. The image builds the index and caches weights. An optional disk at /service/backend/data/indexes can retain rebuilds. A Docker VM running the same image is an alternative if builds time out or memory is constrained.
4. Import the repository into Vercel. Set root directory frontend, Vite, build npm run build and output dist. Add VITE_API_URL equal to the Render HTTPS origin without /api or a trailing slash. Deploy. Copy the exact Vercel origin into Render CORS_ORIGINS and redeploy the API.
5. Ask about foreclosure. Check mode rag, expand the source, open page 3 and ask an unrelated question. Repeat from a phone. Check /api/stats and the evaluation dashboard.
6. For CORS errors compare scheme and hostname including preview domains. For stale backend URLs rebuild Vercel. For excerpt-only responses check the key, model access, quotas and timeouts. For memory errors keep one worker and increase RAM. Rotate leaked keys. Restrict public API use with an upstream rate limiter before sharing widely. CORS alone cannot prevent abuse.
