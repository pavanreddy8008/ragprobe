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
- v1 faithfulness: 0.87 (7 cases "unfaithful"). Reading the judge's reasons showed 6 of 7 were false alarms: the faithfulness judge only saw the context and the answer, not the question. Answers that correctly applied a rule to the situation described in the question (q010, q028, q040, q046) looked like unsupported claims.
- Fix: the judge now sees the question, treats conditions stated in the question as given, and leaves completeness to the correctness check.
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

## Day 7: Judge calibration (blind human grading + adjudication)
- Graded 30 of the 54 judged answers myself, blind to the judge's verdicts. Stratified sample: all 3 judge failures plus 27 random passes (seed 42).

### Blind result: kappa 0.00
- Faithfulness: agreement 0.97, kappa 0.00. Correctness: agreement 0.90, kappa 0.00.
- Kappa was exactly 0 because I marked all 30 answers PASS. When one grader never says FAIL, kappa is 0 whatever the other does (the same pattern as the "lazy judge" in test_agreement.py).
- High agreement with zero kappa showed the comparison could not measure anything yet.

### Adjudication: checking each disagreement against the source
- q026 (judge right): the question asks for the notice listing changes. Page 67: the Annual Notice of Change is sent by September 30; the bot gave October 15, the date for the Evidence of Coverage.Not correct, and not faithful (it contradicts the retrieved text).
- q037 (judge right): page 97 lists three groups that qualify automatically for Extra Help (full Medicaid, Medicare Savings Programs, SSI); the bot named only one. Faithful, but not correct.
- q034 (I was right): "may contact" vs "will contact" the prescribing doctors is the same key fact. The judge was too strict.

### Adjudicated result
- Faithfulness: agreement 1.00, kappa 1.00 (too lenient 0, too strict 0)
- Correctness: agreement 0.97, kappa 0.78 (too lenient 0, too strict 1)
- Conclusion: the judge is trustworthy for faithfulness and reliable for correctness. It never let a real failure through; its one weakness is marking hedged wording ("may" vs "will") as wrong.

### Lessons
- Report kappa, not just agreement: 97% agreement hid a meaningless comparison (kappa 0).
- Humans are not automatically the gold standard. The judge caught two real errors I missed while grading quickly; most answers were correct, which made it easy to keep pressing "y".
- Settle disagreements with evidence from the source (adjudication), and report both the blind and the adjudicated numbers.
- An answer can be faithful but still incorrect (q037: everything it said was true, but incomplete).
- Limitation: only 3 failing cases in the sample, so kappa is sensitive to single disagreements.
- Files: blind grades in data/labels/human_labels_blind.jsonl and results/judge_agreement_blind.json; adjudicated grades in data/labels/human_labels.jsonl and results/judge_agreement.json.

## Day 8: Cross-check with Ragas
- Ragas version 0.4.4 (metrics.collections API). Metrics: Faithfulness, and FactualCorrectness in recall mode (fraction of the reference answer's claims covered by the bot's answer).
- Same model as the RAGProbe judge (gpt-6.1-terra), so differences come from the method, not the model.
- Ragas returns 0-1 scores; a score of 0.5 or more counts as PASS for comparison.
- All 54 judged answers scored with no errors.

### Results against my adjudicated human grades (30 cases)
| Check        | RAGProbe judge kappa | Ragas kappa | Ragas mean score |
|--------------|----------------------|-------------|------------------|
| Faithfulness | 1.00                 | 0.24        | 0.81             |
| Correctness  | 0.78                 | 0.12        | 0.37             |

### Faithfulness: Ragas has the blind spot I fixed in judge v1
- Ragas scored q010, q028 and q046 at 0.00: the same cases my Day 6 judge v1 wrongly flagged. Their answers apply rules to conditions stated in the question ("If I'm in Oklahoma..."); Ragas checks each claim against the retrieved text only, so those conditions look unsupported.
- 8 disagreements with the RAGProbe judge in total.

### Correctness: Ragas FactualCorrectness gave 0.00 to correct answers
- 25 disagreements with the RAGProbe judge; mean score 0.37 although the bot is about 89% correct.
- Examples scored 0.00 that match the reference almost word for word:
  q002 (December 31, 2027), q011 ($311 or $565), q012 (both Part A and Part B).
- Diagnosis: scored q012 with two models (gpt-6.1-terra, gpt-6-luna) x three modes
  (recall, precision, f1): 0.0 in all six. Not caused by the model or the mode; the problem is in the FactualCorrectness metric in Ragas 0.4.4 on these inputs.
- Conclusion: FactualCorrectness is not usable here as configured.

### Known cases
- q026 (wrong date, real error): Ragas faithfulness 0.00, correctness 0.33 -> caught
- q037 (incomplete answer, real error): Ragas correctness 0.00 -> caught
- q034 ("may" vs "will", graded correct by me): Ragas correctness 0.00 -> too strict
- Ragas also "caught" the real errors, but it fails so many good answers that a low score tells you little on its own.

### Takeaways
- Validate every evaluator against human grades, including popular third-party ones. Taken at face value, Ragas would have suggested about 63% of answers were wrong instead of about 11%.
- Claim-based faithfulness (Ragas) misses conditions stated in the question; RAGProbe's judge handles them because it sees the question.
- Ragas strengths: graded 0-1 scores, claim-level checks, widely adopted. RAGProbe strengths: pass/fail with reasons, refusal handling, failure diagnosis, and calibration against human grades.
- Limitations: few failing cases in the human-graded sample; the 0.5 threshold is a choice.

## Day 9: Regression testing (quality gate)
- New `ragprobe` CLI (Typer): `ragprobe retrieval`, `ragprobe answers [--top-k N]`,
  `ragprobe compare BASELINE CURRENT`.
- `compare` checks a new run against a saved baseline using rules in regression.toml:
  - tolerance 0.02 (about one question in 57: normal run-to-run noise)
  - minimums: hit@3 0.90, answer_accuracy 0.85, faithfulness 0.95, refusal_accuracy 1.0
  - maximum: false_refusal_rate 0.10
- Exits with code 1 when quality drops, so CI can block the change (Day 10).
- Also lists newly failing and newly passing questions, so a drop points to specific cases.
- New runs save to results/*_latest.json (ignored by Git), so baselines are never overwritten by accident.

### Gate verified three ways
| Test | Change | Result | Exit code |
|------|--------|--------|-----------|
| Retrieval re-run | none | every metric +0.00 -> PASS | 0 |
| Answers with top_k 3 -> 1 | deliberately degraded | 3 metrics regressed -> FAIL | 1 |
| Answers re-run | none | +/-0.02 noise -> PASS | 0 |

### Deliberate regression: top_k 3 -> 1
- answer_accuracy 0.89 -> 0.72 (below minimum 0.85)
- faithfulness 0.98 -> 0.94 (below minimum 0.95)
- false_refusal_rate 0.05 -> 0.16 (above maximum 0.10)
- refusal_accuracy stayed 1.00: even with less information, the bot never answered an unanswerable question.
- 13 newly failing questions. Most common diagnosis: refused_page_missed (6). With one chunk the right page often was not retrieved, and the bot refused instead of guessing. The diagnosis pointed at retrieval.
- Expected from Day 5: Hit@1 is only 0.77, so about 1 in 4 questions lose the right page with a single chunk.

### Run-to-run noise (unchanged system re-run)
- answer_accuracy 0.89 -> 0.91 (q034 flipped to pass); faithfulness 0.98 -> 0.96 (q010 flipped to fail).
- Both flips are borderline cases already known from calibration: q034 ("may" vs "will", judge too strict) and q010 (conditions stated in the question). The noise comes from the judge wavering on borderline cases.
- Each flip moved a metric by about 0.02, inside the tolerance, so the gate correctly passed.
- Caveat: measured noise sits at the edge of the tolerance. If two borderline cases flip at once, the gate could raise a false alarm. If that starts happening, measure over several re-runs or raise the tolerance to 0.04.

### Why
- LLM systems change without code changes: model retirements, library updates (e.g. Ragas 0.4.4), prompt edits, settings. A baseline plus a gate catches silent quality drops before users do.
- Refusal accuracy has zero tolerance: answering unanswerable questions is the most dangerous failure for a medical-information bot.
- Future work: monitoring live traffic, and statistical significance tests for small differences.

## Day 10: Continuous integration with GitHub Actions
- Workflow: .github/workflows/ci.yml, two jobs.
- Unit tests (57, free, no API calls): run on every push to main and every pull request.
- Evaluation and regression gate (paid, about $0.30-0.50 and 10 minutes): runs only on demand (Run workflow button with a checkbox). Rebuilds the vector database from the PDF, runs retrieval and answer evaluation, and compares both against the committed baselines. compare's exit code 1 fails the job on a regression. Results are uploaded as a downloadable artifact even when a gate fails.
- Why the evaluation is on demand: API cost, run time, and run-to-run noise (Day 9) would make it slow, expensive and occasionally flaky on every push. Common practice: fast checks on every change, LLM evaluation on demand or on a schedule.
- The OpenAI key is stored as a GitHub secret: never in the repo, masked in logs, not available to forks.
- Committed the Medicare PDF (3.5 MB, public domain): the golden set's page numbers depend on this exact edition, so pinning it keeps the evaluation reproducible. The vector database stays ignored and is rebuilt in CI (415 chunks).
- Dependencies installed with `uv sync --locked`, so CI uses exactly the versions in uv.lock.

### Results
- First CI run: unit tests passed on GitHub in 16 seconds.
- First evaluation run failed after 20 seconds: "Illegal header value" when calling OpenAI. Cause: the API key secret was saved with an extra character (a line break or space) around the key. python-dotenv trims .env values on my laptop, but GitHub stores a secret exactly as pasted.
Fix: re-saved the secret with only the key. Lesson: a fast failure in a slow job points at setup, not at the system being tested.
- Second evaluation run (fresh Linux machine, built entirely from the repo): both gates PASS.
  - Retrieval: every metric identical to the baseline (Hit@1 0.77, Hit@3 0.96, Hit@5 1.00, MRR 0.87,
    Recall@5 0.99). Retrieval is reproducible across machines and operating systems.
  - Answers: accuracy 0.89 -> 0.88, faithfulness 0.98 -> 0.96 (one question each, within the 0.02
    tolerance); false refusal rate 0.05 and refusal accuracy 1.00 unchanged.
  - Newly failing: q010 and q043, both known borderline cases (q010 also flipped in the Day 9 noise test;
    q043's answer key was completed on Day 6). Newly passing: none.
- Added a CI status badge to the README.
- Warnings seen: "Node.js 20 is deprecated" for checkout, setup-uv and upload-artifact. Harmless notices; GitHub runs them on Node.js 24. Updating the action versions is a small follow-up.

## Day 11: Experiments (chunking and top-k)
- Goal: fix the Day 3 q001 bug (refused although page 32 was retrieved) and improve the bot, with evidence.
- Method: one change per experiment, same 62 questions, same judge, same prompt. Each chunking experiment used its own Qdrant collection, so the baseline index was untouched.
- Decision rule, set before running: adopt only if answer accuracy improves by 0.04 or more (2+ questions), the regression gate passes, and refusal accuracy stays 1.00.

### Results
| ID | Setting | Chunks | Context per answer | Hit@1 | Hit@3 | Hit@5 | MRR | Accuracy | Faithfulness | False refusals | Gate |
|----|---------|--------|--------------------|-------|-------|-------|-----|----------|--------------|----------------|------|
| E0 | fixed 1000/200, k=3 (baseline) | 415 | ~3,000 chars | 0.77 | 0.96 | 1.00 | 0.87 | 0.89 | 0.98 | 0.05 | - |
| E1 | fixed 1000/200, k=5 | 415 | ~5,000 chars | same index | | | | 0.89 | 0.96 | 0.04 | PASS |
| E2 | sentence 1000/200, k=3 | 412 | ~3,000 chars | 0.74 | 0.95 | 0.95 | 0.83 | 0.82 | 0.94 | 0.11 | FAIL |
| E3 | sentence 500/100, k=3 | 799 | ~1,500 chars | 0.82 | 0.95 | 0.96 | 0.89 | 0.84 | 0.96 | 0.05 | FAIL |
| E4 | sentence 500/100, k=6 | 799 | ~3,000 chars | 0.82 | 0.95 | 0.96 | 0.89 | 0.89 | 0.95 | 0.02 | FAIL |

Refusal accuracy stayed 1.00 in every experiment. E4 uses the same index as E3, so its retrieval metrics are E3's.

### Decision: keep the baseline
- No experiment met the rule. E1 and E4 matched the baseline's accuracy (+0.00) but did not beat it; E2, E3 and E4 failed the regression gate. "No change helped" is a valid result.

### What each experiment showed
- Noise first: q010, q026, q034, q036 and q043 flip between runs with no change; flips in those are not signal.
- E1 (k=5): no net change. q001 went from refusing to a partial wrong answer (more loosely related chunks, not the right one). Costs about 66% more context tokens per question for no gain.
- E2 (sentence 1000): worse on retrieval and answers; refusals more than doubled. Hypothesis (not yet verified): the splitter cuts after . ! ?, but lists, tables and phone directories have none, so whole lists become one "sentence" and chunks become uneven. New failures q046 and q047 are both on directory pages.
- E3 (sentence 500, k=3): fixed q001 (the target bug) and q032, and improved precision (Hit@1 0.77 -> 0.82, MRR 0.87 -> 0.89). But accuracy fell to 0.84: 3 new refusals (q006, q031, q062) and incomplete answers (q019, q037, q049). E3 changed two things at once: smaller chunks and half the context.
- E4 (sentence 500, k=6): separated those two causes by restoring the context to ~3,000 characters.
  - Accuracy recovered to 0.89, so E3's losses came mainly from too little context, not small chunks.
  - Precision gains held: q001, q032 and q037 fixed; false refusals fell to 0.02 (1 of 57), the lowest of any run.
  - But faithfulness fell to 0.95, below the floor, so the gate failed. New unsupported claims: q024 mixed two preventive visits (said the "Welcome to Medicare" visit is covered every 12 months, which is the yearly Wellness visit rule); q062 overstated a multi-part rule. More, smaller chunks from more places gave the model more ways to blend facts.
  - Trade-off: E4 swaps safe failures (refusals) for risky ones (confident unsupported claims). For a medical-information bot, a refusal is safer than a wrong claim, which is why faithfulness has a floor.

### Lessons
- Fixing the target bug is not enough: E3 fixed q001 but broke 9 other questions. Only the full golden set and the regression gate caught it.
- Change one cause at a time: E3 mixed chunk size with context size; E4 separated them and showed context was the main cause of E3's losses.
- Smaller chunks are more precise but carry less context, and many small chunks can make the model blend facts.
- The kind of failure matters, not just the count: E4 matched the baseline's accuracy but replaced refusals with unsupported claims, and the faithfulness floor rejected it.
- A method that sounds better (sentence-aware chunking) can be worse on real documents with lists and tables.
- Limitation: choosing among settings using the same 62 questions risks overfitting to the test set; only a few pre-planned experiments were run to keep that risk low.
- Possible next steps (not done): a chunker that also splits on list items and line breaks; a prompt rule telling the model not to combine facts from different sections; hybrid keyword search.

## Day 12: HTML report and GitHub Pages
- New command: `ragprobe report` (free, no API calls). Reads the saved results and writes docs/index.html plus 4 charts in docs/charts/.
- Charts, one message each:
  1. Retrieval quality by question type (Hit@3 and MRR, with n per type)
  2. Why the failing answers failed (count per diagnosis)
  3. Which grader agrees with careful human grading (Cohen's kappa: RAGProbe judge vs Ragas)
  4. Experiments vs the baseline, with the regression gate's floors drawn as dashed lines
- Chart rules followed: bars start at zero; dots instead of bars where differences are small, with the axis start stated; values labelled; sample sizes shown; same colour = same meaning.
- The experiments decision sentence is calculated from the data (did any experiment beat E0 by 0.04), so the report stays correct if new experiments are added.
- All text taken from data is HTML-escaped, so questions or judge reasons can never break the page.
- Published with GitHub Pages from the docs/ folder: https://pavanreddy8008.github.io/ragprobe/
- Tests: 66 passing.

## Day 13: README
- Rewrote the README in the order readers need it: what it is, proof (results table,
  chart, live report link), then findings, quickstart, layout, limitations.
- Key findings section: judge v1 couldn't see the question (0.87 -> 0.98); kappa 0.00 from passing everything; Ragas blind spots; experiments where fixing one bug broke 9 others.
- Added a Mermaid architecture diagram (GitHub draws it from text).
- Added .env.example (settings without the secret key) and an MIT LICENSE.
- Fact-checked every README number against the generated report.
- Filled in the repo's About box: description, Pages website, topics.