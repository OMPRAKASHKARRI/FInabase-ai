# Conversation memory

## Why the previous turn could be lost
The previous resolver recognized only utterances that consisted entirely of a short list of words. “Will I be charged for maintaining zero balance?” carries new vocabulary and no explicit product. Retrieval on that text alone could miss the savings policy. Appending a full previous question also risked mixing old and new elapsed times.

## Payload and trust boundary
The client reads only the selected chat's localStorage turns, stops at the latest abstention, discards errors and takes at most four successful turns. A current turn supplies a question and up to five distinct chunk IDs. Each ID must be a 16-character hexadecimal string known to the server. Extra fields on a structured turn are rejected. The server reads authoritative metadata from the current index. A valid ID is only a routing hint. It cannot by itself establish that the client previously received that answer.

The endpoint also accepts earlier plain-question arrays. Old chats remain readable without migrating their storage format. If stale IDs fail validation after reindexing, the browser retries once with the previous user questions alone. Pending messages restored after refresh become retryable errors. The request never sends past assistant prose, API keys or document text from the browser.

## Resolution
1. Check the latest question for explicit product and tier changes. A new subject starts a fresh retrieval. General features can still use a matching product context.
2. Locate the latest successful source and derive product, section or tier using indexed metadata. For legacy questions, retrieve an anchor locally. A missing anchor for a bare follow-up or competing products for a vague reference leads to clarification.
3. Compare current terms with the evidence vocabulary, related headings in the same document, elapsed units and MiniLM similarity to the prior passage. Unrelated topics can stand alone. A financial product modifier still needs evidence. The retrieval stage remains open to all six documents.
4. Build a short prefix from the product and relevant heading. Strip old scenario numbers. A clean, short, single-product legacy anchor can be retained for compatibility. Retrieve again from the six PDFs. The model receives the unchanged question and a separate topic field.
5. Validate source IDs, figures and supported policy conditions before returning the response. Conversation resolution adds no model call to Groq.

## Isolation and limits
The UUID is echoed to the caller. The API keeps no shared session transcript. Different browser tabs on the same profile share localStorage. Clear the device history before sharing it. Routing is heuristic. Multi-intent pronouns, new abbreviations, overlapping products and older histories with no usable IDs may still require clarification.

## Reproduction
Run `python conversations.py` in backend with Node on PATH. The script executes the frontend's historyFor function in Node, then sends each turn as a separate FastAPI request. The loan and deposit sessions alternate. The dev set contains 53 requests, including 32 dedicated follow-ups, three product changes, four unsupported prompts and four interleaved follow-ups. The remaining ten are opening prompts.

Run `python conversations.py --generate` only when provider quota is available. The independent results live in evaluation/results/conversation-retrieval.json and conversation-live.json. Source-location matches and model-answer checks have separate fields. An excerpt is never scored as a successful generated answer.
