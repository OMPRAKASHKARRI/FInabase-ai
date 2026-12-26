# FinBase AI walkthrough
## 0:00–0:30 · Open Chat
I built FinBase AI to help customers check financial policies without searching six long manuals. My main concern was whether a customer could verify a fee and the conditions behind it. Every source card links back to the original PDF.

## 0:30–1:35 · Select Personal loans and open the first policy source
I’ll ask “What are the personal loan foreclosure charges?” The key rule is in section 6.2 on page three. The FAQ mentions a different section, so I give policy clauses priority. I’ll type “What if I close it after 18 months?” The clause gives three percent of outstanding principal. Now I’ll ask “What about after 30 months?” After completing 24 months the charge drops to one and a half percent. Finally, “Can I close it within 3 months?” Full foreclosure is prohibited in the initial six months. The client carries the loan topic forward for these short questions.

## 1:35–2:05 · Click New chat and type “Who won the cricket match?”
There’s no support for this question in the corpus. The retrieval gate can decline it before calling the language model. If generation is unavailable, supported questions show excerpts labeled as such.

## 2:05–2:55 · Show Knowledge base and README diagram
I use PyMuPDF to read 152 pages. I drop contents links, track headings across pages and keep rate table columns together. The tokenizer checks each window because a long passage could otherwise lose a restriction. MiniLM produces 384-dimensional vectors on CPU. FAISS searches normalized vectors exactly. That’s affordable with 270 passages.

## 2:55–3:35 · Open rag.py at search and respond
BM25 helps match exact terms like NOC. Reciprocal rank fusion rewards agreement across keyword and meaning searches. I use Groq for concise responses with evidence IDs. My prompt treats retrieved text as untrusted and asks for exceptions and exact values. The backend checks IDs and numbers before creating citations. Those checks can still miss a misapplied condition.

## 3:35–4:30 · Open Evaluation and switch between methods
I separated eight tuning cases from 38 test questions. Hybrid search ranked the required evidence first for 30 of 34 supported questions and found it within five for all 34. Mean reciprocal rank was about 0.93. An evidence check corrected a mortgage false positive, bringing rejection to four out of four. The original Groq baseline matched 29 of 34 source sets exactly. After refining the selection step, the passages sent for generation match 33 sets and cover all 34. That's a measurement before generation, so I track model citations and provider failures separately. Next I'd collect unseen cases and have reviewers check the conditions against each cited policy.
