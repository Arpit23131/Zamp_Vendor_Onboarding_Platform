# VendorAboard

**AI-assisted vendor onboarding, document verification and approval automation.**

VendorAboard is a working full-stack platform — not a dashboard mockup. Vendors register and upload real documents; the backend parses PDFs, runs Tesseract OCR, extracts structured fields, validates them deterministically, detects duplicates, produces an explainable decision, records an audit trail and sends status emails. Reviewers can inspect every result, correct fields, request missing information and override decisions with a mandatory justification.

- **Frontend:** React 18 + Vite + Tailwind CSS + React Router + Axios + Recharts + React Hook Form + Zod
- **Backend:** Python 3 + FastAPI + Pydantic + SQLAlchemy 2 + Alembic
- **Database:** PostgreSQL in production, SQLite for zero-setup local development
- **Documents:** PyMuPDF, pdfplumber, Tesseract OCR, Pillow, RapidFuzz, regex validation, optional LLM assistance
- **Email:** Resend or SMTP, with a safe `dev` provider that captures emails in the notification history
- **Deployment:** Render (FastAPI Docker service + managed PostgreSQL) and Vercel (React SPA)

---

## Live deployment

| | |
| --- | --- |
| **Application** | <https://vendoraboard.vercel.app> |
| **API** | <https://vendoraboard-api.onrender.com> |
| **API docs** | <https://vendoraboard-api.onrender.com/docs> |
| **Health** | <https://vendoraboard-api.onrender.com/api/health> |
| **Admin sign-in** | `admin@vendoraboard.com` / `VendorAboard@2026!` |

The live instance runs on Render's free tier: the Postgres database is provisioned for 30 days (expires **2026-12-30**) and the web service sleeps after inactivity, so the first request may take 30–60 seconds. Uploaded files live on Render's ephemeral disk; the six synthetic demo documents are regenerated on startup with `SEED_DEMO_DATA=true`. Live email is **real**: the service runs `EMAIL_PROVIDER=resend` and delivers through the Resend API (message IDs and `delivered` events are visible in Resend's dashboard). Because the account has no verified sending domain yet, `EMAIL_FROM` is Resend's sandbox sender `onboarding@resend.dev`, which can only deliver to the address on the Resend account. To mail arbitrary vendors:

1. Add your domain at <https://resend.com/domains> and publish the DKIM/SPF records.
2. Set `EMAIL_FROM` to `VendorAboard <no-reply@yourdomain.com>` in the Render environment and redeploy.

The six public demo vendors use reserved `.example` addresses that can never receive mail, so their notifications stay in notification history. Register a vendor with a real address to see live delivery. Switching to `EMAIL_PROVIDER=smtp` (with `SMTP_*` variables) or back to `dev` requires only an env change and a redeploy; failed sends are recorded with the provider error and can be replayed from **Notifications → Retry failed**.

---

## 1. What actually works

| Area | Implemented behaviour |
| --- | --- |
| Public registration | 5-step form, client + server validation, file type/size checks, upload progress, replacement before submit |
| Application ID | Generated server-side (`VA-YYYY-NNNN`), stored in PostgreSQL |
| Document pipeline | PDF text layer → pdfplumber fallback → Tesseract OCR; classification, field extraction, per-field confidence, unreadable detection |
| Validation engine | PAN/GSTIN/IFSC/email/phone/account formats, required documents, required fields, cross-document matching, fuzzy name matching, extraction confidence |
| Duplicate detection | Keyed PAN/GSTIN fingerprints, normalized names, email and bank-account fingerprints |
| Decision engine | Deterministic `APPROVED` / `PENDING` / `REJECTED` / `REQUIRES_REVIEW` with stored reasons, failed checks, warnings and next action |
| Human review | Approve, reject, request information, correct extracted fields, comments, re-run processing/validation, manual override with justification |
| Missing information | Vendor receives a tokenised tracking link and can upload the missing document without creating a new application |
| Vendor tracking | Time-limited hashed token, no cross-vendor access, safe public projection of data |
| Audit | Every important action recorded with actor, event type, old/new values and metadata; read-only API |
| Notifications | Event-key dedupe, notification history, provider message ID, failure isolation, templates, resend |
| Dashboard | All KPIs, charts and activity feeds are computed from live database rows |
| Security | bcrypt passwords, JWT auth, RBAC, rate limiting, encrypted identifiers at rest, keyed fingerprints, masked PAN/account numbers, authenticated document retrieval |

The optional LLM only fills extraction gaps at capped confidence. It never decides an outcome, and the whole workflow runs when no LLM key is configured.

---

## 2. Repository layout

```
.
├── backend/
│   ├── app/
│   │   ├── api/routes/            # auth, users, vendors, submissions, processing,
│   │   │                          # review, audit, notifications, dashboard, settings
│   │   ├── core/                  # config, security, constants
│   │   ├── database/              # session, init_db + demo seed
│   │   ├── models/                # SQLAlchemy entities
│   │   ├── schemas/               # Pydantic request/response models
│   │   ├── services/
│   │   │   ├── document_processing/   # text extraction, classification, fields
│   │   │   ├── extraction/            # optional LLM assist
│   │   │   ├── validation/            # deterministic rule engine
│   │   │   ├── decision/              # explainable status engine
│   │   │   ├── duplicate_detection/   # duplicate vendor detector
│   │   │   ├── email/                 # providers + HTML templates
│   │   │   ├── audit/                 # append-only audit service
│   │   │   ├── storage/               # local + S3 backends
│   │   │   └── workflow/              # orchestrator
│   │   ├── utils/
│   │   └── main.py
│   ├── migrations/                # Alembic
│   ├── tests/                     # pytest end-to-end + unit tests
│   ├── Dockerfile
│   ├── alembic.ini
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/            # UI kit, layout pieces
│   │   ├── context/               # auth + toast providers
│   │   ├── layouts/               # public + admin shells
│   │   ├── lib/                   # axios client, formatting helpers
│   │   └── pages/                 # 20 pages
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── vercel.json
│   └── .env.example
├── sample_data/                   # demo payloads + scenario documentation
├── docs/                          # architecture and demo scenario notes
├── docker-compose.yml
├── render.yaml
├── .env.example
└── README.md
```

---

## 3. Quick start (local, SQLite)

### Prerequisites

- Python 3.11+ (tested on 3.13)
- Node.js 18+ (tested on 22)
- Tesseract OCR (optional but required for scanned/image documents)
  - Windows: `winget install UB-Mannheim.TesseractOCR`
  - macOS: `brew install tesseract`
  - Debian/Ubuntu: `sudo apt-get install tesseract-ocr`

The code auto-detects `C:\Program Files\Tesseract-OCR\tesseract.exe`, `/usr/bin/tesseract` and `/usr/local/bin/tesseract`. You can override with `TESSERACT_CMD`.

### Backend

```bash
cd backend
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

Edit `backend/.env` and set at minimum:

```env
SECRET_KEY=<long random string>
JWT_SECRET=<another long random string>
SEED_DEMO_DATA=true
```

Then:

```bash
python -m uvicorn app.main:app --reload --port 8000
```

- API: <http://127.0.0.1:8000>
- Interactive docs: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/api/health>

On first start the app creates the schema, bootstraps the admin account and (when `SEED_DEMO_DATA=true`) seeds six synthetic applications with real generated PDFs/images.

### Frontend

```bash
cd frontend
npm install
cp .env.example .env        # Windows: copy .env.example .env
npm run dev
```

Open <http://127.0.0.1:5173>. During development, leaving `VITE_API_URL` empty uses the Vite proxy to `http://127.0.0.1:8000`.

### Default local credentials

| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@vendoraboard.com` | `Admin@12345` |

The live deployment uses a different bootstrap password (see the live deployment table above). Change these with `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` before any public deployment. Additional reviewers can be created in **Settings → User management**.

---

## 4. Environment variables

A complete template lives in [`backend/.env.example`](backend/.env.example) and the root [`.env.example`](.env.example). Only variables the code reads are listed.

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | SQLAlchemy URL. Defaults to SQLite; Render injects PostgreSQL |
| `SECRET_KEY`, `JWT_SECRET` | Signing secrets — always replace in production |
| `ENCRYPTION_KEY` | Fernet key for PAN/GSTIN/account numbers at rest (derived from `SECRET_KEY` if empty) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Staff JWT lifetime (default 480) |
| `TRACKING_TOKEN_TTL_HOURS` | Vendor tracking link lifetime (default 720 h) |
| `FRONTEND_URL`, `BACKEND_URL`, `CORS_ORIGINS` | Public URLs and allowed origins |
| `STORAGE_PROVIDER` | `local` or `s3` |
| `STORAGE_DIR` | Local file directory (default `backend/storage`) |
| `STORAGE_BUCKET`, `S3_*` | S3-compatible object storage settings |
| `MAX_UPLOAD_BYTES` | Upload limit (default 15 MB) |
| `OCR_ENABLED`, `TESSERACT_CMD`, `OCR_MIN_TEXT_CHARS` | OCR behaviour |
| `LOW_CONFIDENCE_THRESHOLD` | Field/OCR confidence threshold (default 0.55) |
| `FUZZY_MATCH_THRESHOLD` | Name similarity threshold (default 88) |
| `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` | Optional extraction assistance |
| `EMAIL_PROVIDER` | `dev`, `resend` or `smtp` |
| `EMAIL_FROM`, `SUPPORT_EMAIL` | Sender and support contact |
| `RESEND_API_KEY` / `SMTP_*` | Provider credentials |
| `PROCESS_INLINE` | Run the workflow inside the submit request (default `true`) |
| `BOOTSTRAP_ADMIN_*` | First admin account |
| `SEED_DEMO_DATA` | Seed synthetic demo applications on startup |

Generate secrets:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

---

## 5. Database migrations

SQLite development databases are created automatically on startup. For PostgreSQL, Alembic owns the schema:

```bash
cd backend
alembic upgrade head
```

Create a new revision after model changes:

```bash
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

The initial migration is `backend/migrations/versions/f8ba514dd008_initial_schema.py`.

---

## 6. Email configuration

`EMAIL_PROVIDER=dev` (default) renders the real HTML template, stores the notification with `delivery_status=SENT_DEV` and exposes a preview endpoint — nothing leaves the machine. This is what the demo uses.

**Resend**

```env
EMAIL_PROVIDER=resend
RESEND_API_KEY=re_...
EMAIL_FROM=VendorAboard <no-reply@yourdomain.com>
```

**SMTP**

```env
EMAIL_PROVIDER=smtp
SMTP_HOST=smtp.yourprovider.com
SMTP_PORT=587
SMTP_USERNAME=...
SMTP_PASSWORD=...
SMTP_USE_TLS=true
```

Emails are triggered by real workflow events: submitted, approved, pending/additional information required, rejected, under review, information received and reprocessed. Each event key is unique per submission/transition, so retries and reprocessing do not spam vendors. Delivery failures are persisted and never roll back validation or decisions.

---

## 7. The workflow

1. Vendor registers (`POST /api/vendors/register`) → vendor + submission in `AWAITING_DOCUMENTS`.
2. Vendor uploads documents (`POST /api/submissions/{id}/documents`).
3. Vendor submits (`POST /api/submissions/{id}/submit`) → application ID + confirmation email.
4. Orchestrator processes every current document: classify → extract text → structured fields → confidence.
5. Validation engine runs required-document, required-field, format, cross-document, fuzzy-name and confidence rules.
6. Duplicate detector compares keyed identifiers and normalised names against other vendors.
7. Decision engine applies precedence `REJECTED > REQUIRES_REVIEW > PENDING > APPROVED` and stores an explanation.
8. Audit events and the status email are written; failures are isolated.
9. Reviewers act in the review panel; every action re-runs the relevant stage and is audited.
10. Vendors supply missing documents through their tracking token; the submission is reprocessed and re-decided.

Status rules in brief:

- **APPROVED** — all mandatory documents/fields present, all critical rules pass, no open duplicate or low-confidence flag.
- **PENDING** — missing documents or fields; the response lists exactly what is missing.
- **REJECTED** — a definitive format/structure rule failed on reliable extracted data (e.g. malformed GSTIN/PAN structure). Uncertain OCR never causes rejection.
- **REQUIRES_REVIEW** — cross-document conflicts, potential duplicates, unreadable/low-confidence documents or other ambiguity.

---

## 8. Demo scenarios

`SEED_DEMO_DATA=true` creates six synthetic applications (one extra rejection scenario beyond the required five). See [`docs/DEMO_SCENARIOS.md`](docs/DEMO_SCENARIOS.md) and [`sample_data/`](sample_data/).

| Application | Company | Scenario | Expected |
| --- | --- | --- | --- |
| VA-2026-0001 | ABC Technologies Pvt Ltd | Fully valid | APPROVED |
| VA-2026-0002 | Nova Supplies Pvt Ltd | Bank proof missing | PENDING |
| VA-2026-0003 | Sunrise Logistics Pvt Ltd | PAN holder name differs from form | REQUIRES_REVIEW |
| VA-2026-0004 | ABC Technologies Private Limited | Same PAN/GSTIN/account as an existing vendor | REQUIRES_REVIEW |
| VA-2026-0005 | Pinnacle Hardware Pvt Ltd | Blurry/unreadable PAN image | REQUIRES_REVIEW |
| VA-2026-0006 | Zenith Traders Pvt Ltd | GSTIN does not embed the PAN | REJECTED |

Documents are generated at runtime into `backend/storage`; no real personal or financial data is used.

---

## 9. Tests

```bash
cd backend
.venv\Scripts\python.exe -m pytest -q       # Windows
# source .venv/bin/activate && pytest -q    # macOS/Linux
```

Coverage includes authentication/RBAC, the full happy path, all four mandatory edge cases, format rejection, duplicate detection, manual override + audit, request-information and field correction, dashboard metrics, notification dedupe, upload security and extraction unit tests.

The suite uses an isolated SQLite database and the `dev` email provider.

---

## 10. API overview

All staff endpoints require `Authorization: Bearer <JWT>`. Vendor tracking uses `?token=` on the public track endpoint.

```
POST   /api/auth/login
POST   /api/auth/logout
GET    /api/auth/me

POST   /api/vendors/register
GET    /api/vendors
GET    /api/vendors/{vendor_id}
PUT    /api/vendors/{vendor_id}

POST   /api/submissions
GET    /api/submissions
GET    /api/submissions/{submission_id}
GET    /api/submissions/track/{application_id}
POST   /api/submissions/{submission_id}/submit
POST   /api/submissions/{submission_id}/documents
GET    /api/submissions/{submission_id}/documents
DELETE /api/documents/{document_id}
GET    /api/documents/{document_id}/file

POST   /api/submissions/{submission_id}/process
GET    /api/submissions/{submission_id}/processing-status
POST   /api/documents/{document_id}/reprocess
POST   /api/submissions/{submission_id}/validate
GET    /api/submissions/{submission_id}/validations
GET    /api/validations

POST   /api/submissions/{submission_id}/decide
GET    /api/submissions/{submission_id}/decision
POST   /api/submissions/{submission_id}/review
POST   /api/submissions/{submission_id}/approve
POST   /api/submissions/{submission_id}/reject
POST   /api/submissions/{submission_id}/request-information
GET    /api/submissions/{submission_id}/comments
PUT    /api/extracted-fields/{field_id}/correct

GET    /api/submissions/{submission_id}/audit-logs
GET    /api/audit-logs

GET    /api/submissions/{submission_id}/notifications
GET    /api/notifications
POST   /api/submissions/{submission_id}/send-notification
POST   /api/notifications/retry
GET    /api/notifications/templates
PUT    /api/notifications/templates/{notification_type}

GET    /api/dashboard/summary
GET    /api/dashboard/analytics
GET    /api/dashboard/recent-activity

GET    /api/users
POST   /api/users
PUT    /api/users/{user_id}

GET    /api/settings/validation-rules
PUT    /api/settings/validation-rules/{rule_name}
GET    /api/settings/notification
PUT    /api/settings/notification
```

Full request/response schemas are available at `/docs` (Swagger UI) and `/redoc`.

---

## 11. Security notes

- Passwords hashed with bcrypt; JWT bearer tokens; role checks on every staff route.
- PAN, GSTIN and bank account numbers encrypted with Fernet; keyed HMAC-SHA256 fingerprints used for duplicate lookups.
- API responses mask PAN (`ABCDE****F`) and bank accounts (`********9012`).
- Uploads are checked by extension, declared MIME type, magic bytes, size and safe random storage names; documents are only served through authenticated endpoints or a valid tracking token.
- Vendor tracking tokens are random, stored only as SHA-256 hashes, expiring and revocable.
- Login and registration are rate limited; CORS is explicit.
- Audit records are append-only through the API.
- No document binaries are stored in PostgreSQL.
- The LLM, when enabled, only suggests missing fields with capped confidence and cannot change a decision.

---

## 12. Deployment

### 12.1 Backend + PostgreSQL on Render

The repository includes [`render.yaml`](render.yaml) and a Dockerfile with Tesseract installed.

**Blueprint (recommended)**

1. Push the repository to GitHub.
2. Render Dashboard → **New → Blueprint** → select the repo.
3. Render creates `vendoraboard-db` (PostgreSQL) and `vendoraboard-api` (Docker).
4. Fill the `sync: false` variables:
   - `FRONTEND_URL` — the Vercel URL, e.g. `https://vendoraboard.vercel.app`
   - `BACKEND_URL` — the Render URL, e.g. `https://vendoraboard-api.onrender.com`
   - `CORS_ORIGINS` — same as `FRONTEND_URL`
   - `BOOTSTRAP_ADMIN_EMAIL`, `BOOTSTRAP_ADMIN_PASSWORD`
   - Optionally `RESEND_API_KEY` (and set `EMAIL_PROVIDER=resend`)
5. Deploy. Confirm `https://<service>.onrender.com/api/health` returns `{"status":"ok"}`.

**Manual service** — create a PostgreSQL instance, then a Docker web service with `rootDir=backend`, `dockerfilePath=./Dockerfile`, health check `/api/health`, and the environment variables above.

Notes:

- Render's free filesystem is ephemeral. Uploaded files disappear on redeploy; with `SEED_DEMO_DATA=true` the app regenerates the synthetic demo documents on startup. For real usage set `STORAGE_PROVIDER=s3` and provide `S3_*` credentials.
- The app converts Render's `postgres://` URL to `postgresql://` automatically.
- `PROCESS_INLINE=true` keeps the demo deterministic. For heavier traffic set it to `false` and run a worker/queue.

### 12.2 Frontend on Vercel

```bash
cd frontend
vercel --prod
```

Set `VITE_API_URL=https://<your-render-service>.onrender.com` in Vercel → Project → Settings → Environment Variables, then redeploy. `vercel.json` rewrites all paths to `index.html`, so client-side routes such as `/track` and `/app/submissions/:id` work on refresh.

Finally update Render's `FRONTEND_URL` / `CORS_ORIGINS` to the Vercel domain and redeploy the backend.

### 12.3 Docker Compose (self-hosted)

```bash
docker compose up --build
```

This starts PostgreSQL, the API on `:8000` and the built frontend on `:8080`. See `docker-compose.yml` for the wiring.

---

## 13. Known limitations

- `EMAIL_PROVIDER=dev` simulates delivery by design; configure Resend/SMTP for real messages.
- The optional LLM is off unless `LLM_API_KEY` is set. It is assistance only.
- Free Render instances sleep after inactivity; the first request can take ~30–60 s.
- Local filesystem storage is not durable on Render; use S3 for production documents.
- Format validation proves structure, not authenticity. VendorAboard never claims an identifier or bank account is officially verified.
- OCR quality depends on the source scan; low-confidence output is always routed to human review rather than guessed.

---

## 14. License

Built as a case-study project. Synthetic data only.
