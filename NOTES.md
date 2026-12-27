# Findings log

## Day 3: "What does Part B cover?" refused
- Answer is on page 32, inside chunk p32-c0.
- Retrieval returned p32-c1 (neighbouring chunk with only the tail of the answer).
- Root cause: fixed-size chunking (1000 chars) mixed a Part A note (3-day hospital stay) with the Part B answer in p32-c0, diluting its embedding.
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
- Added 14 cases by hand: q001 (Part B coverage), 5 unanswerable, 4 tricky, 3 multi-page,and a hearing aids coverage question (page 45) to replace the index-based one.
- Final golden set: 62 human-verified cases.

## Lesson: check the source, not your instinct
- d008 ("I have Medicaid and qualify for Part B; will Medicare pay for Part B services?" -> "No, only Part A") looked wrong, but page 19 says exactly that.
- The fix was adding the missing context to the reference answer (state Medicaid often pays the Part B premiums), not deleting it. Re-added as a tricky case, since the correct answer goes against what most people and LLMs would assume.

  ## Day 5: Retrieval baseline (fixed-size chunks, 1000 chars, 200 overlap, top 5)
- Evaluated 57 answerable golden questions (5 unanswerable skipped).
- First run: Hit@1 0.75 | Hit@3 0.93 | Hit@5 0.98 | MRR 0.85 | Recall@5 0.98
- After fixing one label (below): Hit@1 0.75 | Hit@3 0.95 | Hit@5 1.00 | MRR 0.86 | Recall@5 0.99
- Weakest type: eligibility (Hit@3 0.93, MRR 0.74). The right page is usually found but often ranked 2nd or 3rd; eligibility rules are spread across many similar-sounding pages.
- Small groups (tricky n=5, multi_page n=3) score 1.00, but samples this small are not conclusive.
- The only miss on the first run (q049, "moving outside the plan's service area") was a labelling gap,not a retrieval failure: the golden case listed only the glossary page (122), but search returned page 76, which also answers the question. Added page 76 after checking the source.
- Lesson: check misses against the source before blaming the retriever. Answer keys can be incomplete.
- Known limitation: page-level metrics count a hit even when the wrong chunk from the right page is returned (Day 3, q001 / p32-c1). Answer-level metrics (Days 6-7) will catch these.

  ## Day 6: Answer-level evaluation with an LLM judge
- Bot: gpt-6-luna, top 3 chunks. Judge: gpt-6.1-terra (a stronger model than the bot),
  pass/fail with a one-sentence reason.
- Two judge checks: faithfulness (answer vs retrieved text: did it make anything up?) and correctness (answer vs reference answer: is it right?).
- Refusals are checked by a rule (the exact refusal sentence), not by the judge: free, instant, exact.
- Each case gets a diagnosis combining retrieval and answer results (e.g. refused_but_page_found),so a failure points to the part of the system that caused it.

### Judge v1 was wrong, not the bot
- v1 faithfulness: 0.87 (7 cases "unfaithful"). Reading the judge's reasons showed 6 of 7 were
  false alarms: the faithfulness judge only saw the context and the answer, not the question.
  Answers that correctly applied a rule to the situation described in the question
  (q010, q028, q040, q046) looked like unsupported claims.
- Fix: the judge now sees the question, treats conditions stated in the question as given, and
  leaves completeness to the correctness check.
- v2 faithfulness: 0.98 (1 case "unfaithful").
- v1 results kept in results/answers_judge_v1.json for comparison.

### Answer-key problems found through the judge's reasons
- q026 was ambiguous: page 67 lists two notices (Annual Notice of Change, sent by September 30; Evidence of Coverage, sent by October 15), and the question fit both. Reworded it to ask specifically about the notice listing changes.
- q043 had an incomplete label: page 104 also answers it (fast appeal, BFCC-QIO). Added page 104 and completed the reference answer.

### Final baseline (after fixes)
- Answers: accuracy 0.89 | faithfulness 0.98 | false refusal rate 0.05 | refusal accuracy 1.00
- Retrieval (re-run after label fixes): Hit@1 0.77 | Hit@3 0.96 | Hit@5 1.00 | MRR 0.87 | Recall@5 0.99
- Diagnosis: 56 ok, 2 refused_but_page_found, 2 wrong_but_page_found, 1 unfaithful, 1 refused_page_missed.
- Retrieval Hit@3 is 0.96 but answer accuracy is 0.89: the gap is failures that page-level retrieval metrics cannot see.

### Remaining failures
- q001 and q049: refused although the right page was retrieved. Likely the Day 3 chunking issue (the answer sits in a different chunk of that page than the one returned).
- q026: after the rewording, the bot answered October 15 (Evidence of Coverage) instead of September 30 (Annual Notice of Change). A real error: it confused two similar documents on one page.
- q032: retrieval miss in the top 3 (got neighbouring pages 87, 85, 88 instead of 86). The bot correctly refused instead of guessing.
- q037: incomplete answer; it left out people with full Medicaid coverage and SSI recipients.
- q034: judged wrong because the bot said the plan "may" contact the prescribing doctors and the page says "will". The key fact is right, so I think the judge is too strict. To measure on Day 7.

### Lessons
- Never trust a judge's numbers before reading its reasons.
- A failing case can be a bot error, a judge error, or an answer-key error. Check the source page to tell which.
- Removing ambiguity from a test question can turn a vague failure into a precise one (q026).