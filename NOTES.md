# Findings log

## Day 3: "What does Part B cover?" refused
- Answer is on page 32, inside chunk p32-c0.
- Retrieval returned p32-c1 (neighbouring chunk with only the tail of the answer).
- Root cause: fixed-size chunking (1000 chars) mixed a Part A note (3-day hospital stay)
  with the Part B answer in p32-c0, diluting its embedding.
- Also found: chunks cut mid-word (p32-c3 starts with "yer, retiree").
- Generation behaved correctly: refused instead of hallucinating.
- Fix candidates for Day 11: heading-aware chunking, sentence-boundary splitting,
  top_k=5, hybrid search.

  ## Day 4a: Draft generator picked index and table-of-contents pages
- The 600-character page filter let the index (page 5) and table of contents (page 6) through.
- These produced "which page should I read?" questions, which no real user would ask a chatbot.
- Rejected in review. Possible fix: skip front-matter and index pages when selecting pages.

## Day 4b: Golden dataset reviewed
- Built an interactive review tool: shows each draft beside its full page text; keep, edit, or delete.
- Reviewed all 50 LLM drafts against the source pages; several questions were reworded into everyday language.
- Rejected 3 drafts (kept in rejected.jsonl as an audit trail):
  - d002 and d003: page-number questions from the index and table of contents.
  - d008: answer lacked context (see below).
- Added 14 cases by hand: q001 (Part B coverage), 5 unanswerable, 4 tricky, 3 multi-page,
  and a hearing aids coverage question (page 45) to replace the index-based one.
- Final golden set: 62 human-verified cases.

## Lesson: check the source, not your instinct
- d008 ("I have Medicaid and qualify for Part B; will Medicare pay for Part B services?" -> "No, only Part A")
  looked wrong, but page 19 says exactly that.
- The fix was adding the missing context to the reference answer (state Medicaid often pays the
  Part B premiums), not deleting it. Re-added as a tricky case, since the correct answer goes
  against what most people and LLMs would assume.

  ## Day 5: Retrieval baseline (fixed-size chunks, 1000 chars, 200 overlap, top 5)
- Evaluated 57 answerable golden questions (5 unanswerable skipped).
- First run: Hit@1 0.75 | Hit@3 0.93 | Hit@5 0.98 | MRR 0.85 | Recall@5 0.98
- After fixing one label (below): Hit@1 0.75 | Hit@3 0.95 | Hit@5 1.00 | MRR 0.86 | Recall@5 0.99
- Weakest type: eligibility (Hit@3 0.93, MRR 0.74). The right page is usually found but often
  ranked 2nd or 3rd; eligibility rules are spread across many similar-sounding pages.
- Small groups (tricky n=5, multi_page n=3) score 1.00, but samples this small are not conclusive.
- The only miss on the first run (q049, "moving outside the plan's service area") was a labelling gap,
  not a retrieval failure: the golden case listed only the glossary page (122), but search returned
  page 76, which also answers the question. Added page 76 after checking the source.
- Lesson: check misses against the source before blaming the retriever. Answer keys can be incomplete.
- Known limitation: page-level metrics count a hit even when the wrong chunk from the right page is
  returned (Day 3, q001 / p32-c1). Answer-level metrics (Days 6-7) will catch these.run