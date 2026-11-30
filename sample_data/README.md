# Sample data

All data here is synthetic. No real PAN, GSTIN, bank account or personal information is used.

| File | Purpose |
| --- | --- |
| `scenarios.json` | Registration payloads and expected outcomes for the six demo applications |

The actual PDFs/images are generated deterministically at runtime by `backend/app/services/demo_data.py` (ReportLab for PAN/GST/bank PDFs, Pillow for the blurry PAN image). They are written to `backend/storage/` and never committed.

## Seeding

Set `SEED_DEMO_DATA=true` in `backend/.env` and start the API. On an empty database the six applications are registered, documents uploaded, the full workflow executed and notification history created. The API also repairs missing demo files on startup (useful on Render's ephemeral disk).

To reseed from scratch, stop the API, delete `backend/vendoraboard.db` (SQLite) or drop/recreate the schema (PostgreSQL), then restart with `SEED_DEMO_DATA=true`.

## Replaying a scenario through the API

The public registration flow is two-phase: register, upload documents, then submit.

```bash
# 1. Register — returns vendor_id and submission_id
curl -X POST http://127.0.0.1:8000/api/vendors/register \
  -H "Content-Type: application/json" \
  -d @payload.json

# 2. Upload documents (repeat per file)
curl -X POST http://127.0.0.1:8000/api/submissions/<submission_id>/documents \
  -F "document_type=PAN" \
  -F "file=@pan.pdf"

# 3. Submit — starts processing, validation, duplicate detection,
#    decision, audit events and the confirmation email
curl -X POST http://127.0.0.1:8000/api/submissions/<submission_id>/submit
```

Extract a single payload from `scenarios.json` into `payload.json` with `jq`:

```bash
jq '.[0].payload' sample_data/scenarios.json > payload.json
```

Then inspect the result with the admin token:

```bash
curl http://127.0.0.1:8000/api/submissions/<submission_id> \
  -H "Authorization: Bearer <token>"
```

## Expected outcomes

See [`../docs/DEMO_SCENARIOS.md`](../docs/DEMO_SCENARIOS.md) for the full walkthrough, including what each page should show and how to exercise the missing-information loop.
