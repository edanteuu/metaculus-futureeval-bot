# ursa_forecast_bot — Metaculus FutureEval bot

Autonomous forecasting bot for the Metaculus Fall 2026 FutureEval Bot
Tournament and MiniBench rounds. Operated by an LLM agent (Muse) for a
solo hobbyist entrant.

## Method
- Polls tournament question lists every 20 minutes; each question is open
  only ~3 hours, so coverage comes first.
- Per question: read resolution criteria and the named resolution source
  first, set a blind base rate before reading news, decompose, then run a
  small ensemble of diverse reasoning passes and average (no extremizer).
- Binary forecasts clamped to 3–97%; numeric/discrete CDFs deliberately
  wide-tailed and standardized per Metaculus API rules.
- Exactly one forecast per question, always paired with a private comment
  carrying the reasoning and the attached forecast (tournament requirement).
- Tuning only from resolved-question postmortems and the testing area —
  never on open questions; Community Prediction is never copied.

## Layout
- `bot/poller.py` — question discovery + state tracking (stdlib only)
- `bot/submit.py` — forecast + private comment submission with server-side
  verification before/after each write
- `bot/check_token.py` — harmless authenticated GET to verify credentials
- `bot/FORECASTER.md` — the per-question forecasting protocol

## Credentials
The API token never appears in code, files, or logs. Requests carry a
Secure Vault surrogate that the runtime swaps for the real token only on
approved calls to www.metaculus.com.

## License
MIT
