# Citation mismatch analysis

The 26 December baseline is preserved in [pre-targeted](../evaluation/results/pre-targeted/). It contains all 38 held-out questions. Of 34 supported questions, 29 matched exactly and 30 cited every target. These are the five exact-set misses. Each had the expected passage in the original five candidates. Checking the PDF text and stored metadata revealed no incorrect page, section extraction or demonstrably wrong target.

Below, a document number refers to the corresponding sample PDF. Candidate lists follow original rank order. The archived CSV and JSON record the retrieved document and section, but do not include all five retrieved chunk IDs. Repeated FAQ pages in those lists cannot be distinguished from the CSV alone. Cited IDs were joined to the index, and their original page ranges were verified.

### 15 · Annual fee for Luxe?
- Expected sample_3 §1.2, page 2.
- Retrieved sample_3 §§1.2, 1.3, 21 and 23, then sample_4 §21.
- Cited sample_3 §23, Q002, page 10, ID 69c60a1c2d279496.
- The model chose a duplicate FAQ over the first-ranked policy. The FAQ describes the preceding calendar year. The primary clause describes the preceding membership year. This difference matters for a waiver. Prefer the named tier's primary clause for its amount, tax and qualification window.

### 16 · Luxe foreign currency markup?
- Expected sample_3 §1.2, page 2.
- Retrieved sample_3 §§1.2, 23, 1.3, 21 and 23.
- Cited sample_3 §1.2, page 2, ID 164a7a6d6a0a5e09 and §21, page 9, ID 106eb81f26c0d7a2.
- Coverage passed. The rate is in §1.2. The additional GST statement needs the matching tier and service row of §21. The extra source is valid support for a distinct claim. Keep the schedule available when its label, numeric value and tier match. Exact-set scoring still counts both sources as a miss when only §1.2 is annotated. No label was changed.

### 20 · Is the virtual debit card free?
- Expected sample_4 §1, page 1.
- Retrieved sample_3 §1.1, then sample_4 §§21, 1, 23 and 23.
- Cited sample_4 §23, Q008, page 10, ID 98ed12370c0cb0c7.
- A credit card result ranked first despite the debit-card qualifier. The fee schedule and FAQ corroborate the answer. Prefer the primary savings features clause by scoring the phrase and its coverage within a single line. Keep the instant issuance and virtual-card qualifications.

### 26 · Minimum salaried monthly income for a loan?
- Expected sample_5 §2.2, page 2.
- Retrieved sample_5 §§2.2, 3, 23, 2.3 and 6.1.
- Cited sample_5 §23, Q006, page 10, ID fdef82306121cd5c.
- A duplicate FAQ answered the narrow question. The primary employment clause also covers salary credit method and employment history. Select the primary when it covers the same terms, keeping exceptions visible.

### 38 · Can I use PAN photocopies for video KYC?
- Expected sample_6 §3, page 2.
- Retrieved sample_6 §§3, 1, 23, 2 and 4.
- Cited sample_6 §23, Q008, page 9, ID 97ec914ad4c33100.
- The FAQ describes scanned copies and photocopies, while §3 explicitly requires an original. Both can support rejection. Prefer the primary video prerequisites when they already answer the question.

## Verification
The [offline candidate audit](../evaluation/results/evidence-selection.json) records actual retrieved chunk IDs, locations and selected candidates for all 34 questions. Before generation, 33 sets exactly matched and all 34 covered the annotated targets. The extra source in case 16 is intentional. This is candidate selection, not an LLM benchmark. The model must still choose valid IDs, and any provider failure remains a failed generation under the original scoring rules.

The query set was inspected during development. Confirmation on a new sample and review of claim-level support by a human are still needed.

## Observed post-change citations
The partial Groq run selected the expected primary locations for 15 and 20. The refreshed case 16 cited both §1.2 and §21, supporting the markup and its GST qualification. This remains an exact-set mismatch and a coverage success. Cases 26 and 38 passed the pre-generation location audit but were skipped by the provider circuit breaker. Their generated citations still need verification.
