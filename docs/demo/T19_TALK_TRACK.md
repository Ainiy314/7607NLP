# T19 presentation notes (3 minutes)

These notes accompany [the saved demonstration](T19_DEMO.md). They describe observed development outputs; they are not formal experimental results.

## 0:00–0:40 — The problem

A personal assistant must remember updates without retaining every conversation detail. In this example, a user corrects their Cantonese class from Tuesday to Wednesday, changes their diet, and takes a trip with an explicit end date. Show the original correction and the user's acceptance before showing the saved memories.

## 0:40–1:30 — Inspect the memory

Show CurateMem's c1 and final snapshots side by side. The Wednesday schedule and dietary constraints remain. The Shanghai conference is retained before its end date and removed from active memory at the later checkpoint. Point out the preserved subject distinction between the user's diet and the sister's vegan diet. These are inspection examples, not proof that every stored claim is correct.

## 1:30–2:10 — Show the measured trade-off

All three saved short runs answered 8/8 probes correctly. Final memory sizes were 321 tokens for the historical default, 256 for prompt-only and 263 for CurateMem. Calls were 47, 52 and 70 respectively. CurateMem's configured cost was higher than the historical default. State explicitly that the default is an earlier reference rather than a fresh paired benchmark.

## 2:10–2:40 — Show a failure

The prompt-only memory describes Wednesday's dinner as unresolved even though the user accepted the move to fried rice. Show the actual saved text. A perfect probe score can coexist with faulty memory because the probes do not test every claim. CurateMem also retains overlapping quick-dinner requirements, so do not claim zero redundancy.

## 2:40–3:00 — What remains

This is an offline replay of recorded evidence, not a live interactive application. Formal held-out long-history comparisons remain pending. Subsequent T15 work completed20 historical full-run human reviews and accepted the development delivery; those reviews are not a formal multi-system comparison. The evidence bundle permits offline reconstruction without API calls.

Suggested slides: dialogue correction; c1/final memory excerpts; three-system measurement table; one failure and experimental limits. Keep source quotes and numerical values unchanged when shortening slides.
