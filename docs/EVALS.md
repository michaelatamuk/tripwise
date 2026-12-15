# Offline evaluation benchmark and release gate

TripWise ships a small deterministic benchmark (`services/benchmark_service.py`) that runs with no network and no
database writes. It protects core planning behavior from regressions.

Run it:

```bash
python scripts/eval_benchmark.py --json report.json --csv report.csv \
  --baseline docs/EVAL-BASELINE.json
```

Exit codes: `0` = gate passed, `2` = score below baseline/min-score or a
previously passing case regressed. Use `--min-score` for an explicit threshold.
Update the committed baseline only after an intentional review:

```bash
python scripts/eval_benchmark.py --baseline docs/EVAL-BASELINE.json --update-baseline
```

## What the benchmark checks

| Case | Protects |
| --- | --- |
| `budget_totals` | Budget total / all-in / remaining reconcile |
| `destination_safety` | Barcelona sample hotel rejected for a Budapest trip |
| `replan_rain` | Rain re-plan is deterministic and swaps outdoors indoors |
| `flight_delay_45` | Flight-delay re-plan shifts stops by the saved delay minutes |
| `booking_redaction` | Card number, CVV and password redacted before storage |
| `quote_normalize` | Live quote normalization rejects non-live/estimate data |
| `ics_parse` | Calendar `.ics` parser reads summary and times |
| `offline_pack_schematic` | Offline schematic route draws polylines and no external tile URLs |
| `i18n_locales` | Russian, Hebrew and Chinese catalogs plus RTL scaffold are present |

## User feedback capture

The Trip Tools **Send feedback** button (and Settings/Trip Tools modal) stores
optional rating (`useful` / `not_useful`), comment (max 2000 chars), trip id,
area and minimal context locally in the `user_feedback` table. Feedback is never
sent to an external analytics service. Endpoints:

- `POST /api/feedback` — validate + store feedback, returns local summary
- `GET /api/feedback?tripId=...` — list feedback and counts / useful rate
- `DELETE /api/feedback/{id}` — forget one feedback entry

Deleting a trip keeps its feedback rows but clears the trip reference
(`ON DELETE SET NULL`).
