# Forecaster protocol (per question, <30 min, 3h window)

Run autonomously. NEVER preview/tune on open tournament questions; tuning only
from resolved postmortems + testing area. One forecast per question.

1. READ: full question text, background, resolution criteria, fine print,
   staff comments (author_is_staff=true). Note exact resolution source,
   close time, type, options/range.
2. BLIND BASE RATE: before news, write reference class + P0 with reasoning.
3. RESOLUTION SOURCE FIRST: open the deciding page/file/dataset named in
   criteria; record current value + trajectory. Then targeted news search
   (primary sources > summaries); verify dates/numbers against source pages.
4. DECOMPOSE: 2–4 sub-questions; estimate each; combine explicitly.
5. ENSEMBLE: 3 independent passes (outside view / inside view / balanced),
   each with own probability or percentiles; aggregate by plain mean (binary,
   in probability space) / median percentiles (numeric). Never publish
   outside the ensemble range. No extremizing.
6. CALIBRATE: binary clamp 3–97% (wider only with decisive source evidence,
   max 1–99% hard limits 0.1–99.9). Numeric/discrete: percentiles
   5/10/20/25/30/40/50/60/70/75/80/90/95, strictly non-decreasing, WIDE
   tails (5–95 must cover plausible surprise; narrow = Summer's biggest loss).
   MC: probabilities sum to 100%, floor 0.5% per option.
7. COMMENT (private, required for prize): forecast display + base rate,
   resolution-source reading, key evidence with dates, decomposition math,
   ensemble values + aggregation, main uncertainty. Accurate reflection of
   actual process. English.
8. SUBMIT via submit.py; verify forecast visible on server + comment id;
   log. On failure: re-read server state before any resend (dropped
   connection guard); max 3 attempts; never rerun because forecast
   "looks wrong" — only for technical failure with no forecast landed.
9. BATCHES: up to ~10 concurrent questions — parallel subagents, one per
   question, earliest close first.
