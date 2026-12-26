# Architecture and failure modes
The six files span 152 pages. Startup hashes their bytes with the ingestion source. The digest selects a metadata JSON and FAISS file. A missing file or unreadable vector index triggers rebuild. BM25 is reconstructed in memory from stored passages. One process owns the model, so additional workers multiply RAM use.

A heading starts a new block. Blank lines, cover pages and the linked contents are discarded. Subsections take precedence over parent sections. FAQ IDs share the parent directory section. Repeated question templates are collapsed, which may discard case-specific exceptions. Rate tables for deposits and savings receive explicit column separators. Other schedules retain PDF extraction order. Long text uses 24 tokens of overlap with space reserved for category, title and special tokens. Page ranges track the original lines.

Each query runs two ranked searches. The hybrid score sums 1/(20 + rank) across lists, adds a small cosine and heading bonus and discounts FAQs. Only dense candidates survive hybrid filtering. The cosine in the UI measures similarity. After the score gate, a candidate must also match content words together, including product modifiers for loans. Secondary evidence can still be weak. Short paraphrases without lexical overlap can be rejected.

For foreclosure timing questions, facts.py reads both rates, the lockout and the changeover month from the same policy passage. The primary clause is sample_5 §6.2 on page 3. The FAQ cites §4.2 and discusses GST. The server limits the model to the full clause for fee scenarios and validates the returned rate or denial against that clause. Within an initial period and after completing that period have distinct meanings. A changed document layout can fail parsing and cause a labeled excerpt fallback. The validator separates amounts, percentages, elapsed durations and times. It allows user-supplied scenario durations without treating a proposed charge as evidence.

## Conversation and evidence selection

The browser sends at most four user questions with opaque source IDs from the current chat. The server checks IDs before looking up product and section metadata. Lexical overlap, related headings, time units and similarity to a previous passage help resolve the topic. A new product normally starts fresh. No additional Groq request is needed to rewrite a query. See [conversation memory](CONVERSATION_MEMORY.md).

After hybrid search, a rare phrase found in a single primary passage in the leading document can recover a candidate missed by the top five. The retrieval score gate is unchanged. The evidence selector compares passage coverage, phrase proximity, card tiers, question headings and whether an extra source adds another subject. FAQ detection follows the question heading. An exact worked example can be useful even if a policy table contains its inputs. Distinct evidence for an additional service or tax is retained. The prompt receives the original question, a separate topic hint and selected excerpts.

The validator checks structured output, IDs, numerical units and the supported policy conditions. Redundant evidence can be pruned. Only indexed metadata supplies public reference fields. The PDF link chooses a page within the cited range by matching typed values and terms. See [citation analysis](CITATION_ANALYSIS.md).

## Failure handling

Chat makes at most two attempts. Timeouts, malformed output, temporary network failures and recoverable HTTP errors can trigger a retry. Numeric and HTTP-date Retry-After values are honored. Long waits return a labeled excerpt from the most relevant selected passage. Invalid model answers do not become chat history. The API logs timings, mode, selected IDs, retry count and failure category without logging the conversation or credential.

The app keeps one model per worker and has no shared transcript store. Production exposure would require authentication, coordinated provider quotas, distributed rate limits and an explicit browser data retention policy.
