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