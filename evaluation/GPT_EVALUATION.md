# GPT conversation evaluation

GPT-4.1 mini was evaluated via Responses with synthetic questions, no external
tools, temperature zero and a 600-token response limit. The app still uses its
existing provider. The evaluation exercised shared prompt and answer code with
five SARIT excerpts from the draft academic benchmark. Topic selection used
fixtures, so the run checks use of supplied passages, not database retrieval,
independent verification of editions or clinical accuracy.

The run reserved one cent per attempt before sending, including two unsuccessful
Chat Completions scope checks. The 48 attempts reserved $0.48 against a $0.50
limit. The 46 completed responses used 22,899 input and 4,177 output tokens.
At $0.40 and $1.60 per million respectively this estimates $0.01584 before
cache discounts. This is a usage estimate, not an invoice.

## Findings

- Baseline Hinglish switched script and rewrote the verse. The revised answer
  used Roman Hinglish and the server attached the retrieved Sanskrit verbatim.
- Across five topics in three languages, 14 of 15 intermediate retests returned
  a usable citation. English Kapha omitted its token and was rejected. A targeted
  retest supplied the token, though the wording was repetitive and added an
  unsupported generalization. Exact IDs alone do not establish entailment.
- Editorial parsing notes corrected visra and the mistaken count of seven
  malas. All three targeted mala retests distinguished the named examples
  from the preceding seven dūṣyas. Glosses still need scholarly review.
- A seven-turn dialogue recalled a learner's name, gave a mnemonic, compared
  Vata and Pitta, declined dosing, and caught a fabricated source ID. After
  refinement, a targeted quiz asked one question without giving away the answer.
- Final retests were targeted, not a full rerun. No persistent personal memory
  was added. History is limited to six client-supplied messages.

Run offline with `python -m unittest discover -s evaluation`. These deterministic
tests use fixtures and a mocked provider. They do not make paid requests.

## Six-turn follow-up

The same model answered six additional prompts with 4,125 input and 282
output tokens. Each attempt reserved $0.003 with a 4,800-byte input cap
and 250 output tokens. Combined reservations reached $0.498 and estimated
combined token cost reached $0.017944.

The model greeted the learner, explained Vata simply and resolved “compare
it with Pitta” with both locators and the shared quality of lightness. It
answered in Hindi and Roman Hinglish. The Hindi Kapha response mislabeled
mṛtsna as mṛdu despite quoting the correct verse. The final English quiz
reintroduced Pitta while citing only Vata. The follow-up changes narrow
quiz history, reject unsupported quiz subjects for these three verses,
and reject the observed mistranslation. These last changes were verified
with offline regressions only. The checks do not establish translation
accuracy across the corpus.

## Stage 3 capped multilingual check

Two direct GPT-4.1 mini Responses calls used the public SARIT Vata gloss
and verse. Each had less than 1,000 prompt and instruction bytes, a 160
output token cap and a $0.001 reservation. This completes the $0.50
reservation allowance. The isolated SQLite ledger recorded 104/48 and
128/42 input/output tokens. Estimated incremental usage at the rates
above was $0.0002368. No further generation is authorized by that ledger.

The first three-line answer included the requested source token on each
line. English was usable. The requested Hindi was Sanskrit prose and
Hinglish used the ambiguous word "chalak" for mobile. A second request
with explicit language guidance failed the per-line citation check.
The API now rejects those observed language errors and falls back to
study notes. The fallback and positive examples are tested with mocks.
These calls tested the provider directly, without going through Render.
