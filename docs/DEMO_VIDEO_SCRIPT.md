# VendorAboard — 5-minute demo video run sheet

Deliverable: one unedited screen recording (Loom/OBS), ≤ 5:00, happy path live plus at
least one edge case, narrated. No slides required (the app is the visual).

Target length: **4:30** so a slow upload or a cold start never pushes past 5:00.

---

## 1. What the recording must prove

| Requirement | Where it appears in the video |
| --- | --- |
| Happy path runs live | Register → upload 3 documents → submit → **APPROVED** (0:50–3:20) |
| At least one edge case | Unreadable PAN → **REQUIRES_REVIEW** (4:05–4:40) |
| Narration of the process | Why each stage exists, what the decision engine is doing |
| "Interesting about how you built it" | Deterministic precedence, OCR fallback, duplicate fingerprints, hashed tracking tokens, real email |

---

## 2. Pre-flight checklist (do this 10 minutes before recording)

1. **Wake the API:** open <https://vendoraboard-api.onrender.com/api/health> and wait for
   `{"status":"ok",...}`. The free tier sleeps; the first request takes 30–60 s.
2. **Log in once** at <https://vendoraboard.vercel.app/login> so the session is warm:
   `admin@vendoraboard.com` / `VendorAboard@2026!`.
3. Open the packet folder:
   `C:\Users\aryan\Documents\VendorAboard-Demo-Files\Packet_A_Aarav_Textiles\`
4. Put `form-values.txt` on a second monitor or next to the browser — you will paste from it.
5. **Do not deploy or restart anything after this point.** Render's free disk is ephemeral;
   a restart wipes uploaded files. The demo uploads happen during the take, so this is fine,
   but do not trigger a redeploy between rehearsal and recording.
6. Close Slack/WhatsApp/email notifications. Hide the bookmarks bar (Ctrl+Shift+B).
   Browser zoom 100% or 110%, window 1920×1080.
7. Loom: camera bubble on, mic tested, 5-minute cap understood. OBS alternative: 1080p30,
   record the browser window only.
8. **Rehearse navigation only** (click through the pages, do not submit). Submitting consumes
   packet A, because its identifiers are now in the database and a second attempt would be
   flagged as a duplicate. If you need a second full take, use **Packet B**.

> One packet = one take. Packet B exists precisely for a re-record.

---

## 3. The happy-path packet (Packet A)

**Files** (all three must be uploaded):

| Form slot | File |
| --- | --- |
| PAN Card | `Aarav_Textiles_PAN.pdf` |
| GST Registration Certificate | `Aarav_Textiles_GST.pdf` |
| Cancelled Cheque / Bank Proof | `Aarav_Textiles_Bank_Proof.pdf` |

**Form values** (paste these; the exact same strings are in the PDFs):

| Step | Field | Value |
| --- | --- | --- |
| Company | Legal company name | `Aarav Textiles Pvt Ltd` |
| Company | Trade name | `Aarav Textiles` |
| Company | Business type | `Private Limited Company` |
| Company | Registration number | `U17299DL2021PTC123456` |
| Company | Registered address | `A-12, Okhla Industrial Area Phase II` |
| Company | Country | `India` |
| Company | State | `Delhi` |
| Company | City | `New Delhi` |
| Company | Postal code | `110020` |
| Company | Website | `https://aaravtextiles.example` |
| Contact | Contact person | `Aarav Sharma` |
| Contact | Designation | `Director` |
| Contact | Email | `arpitdabas.development@gmail.com` |
| Contact | Phone | `+91 9810012345` |
| Tax | PAN | `AABCA1234A` |
| Tax | GST registered | leave *"not registered"* **unchecked** |
| Tax | GSTIN | `07AABCA1234A1Z5` |
| Bank | Account holder | `Aarav Textiles Pvt Ltd` |
| Bank | Bank name | `HDFC Bank` |
| Bank | Account number | `50100234567890` |
| Bank | IFSC | `HDFC0001234` |
| Bank | Account type | `Current` |

Verified locally through the real API: **35/35 validation rules pass → APPROVED**.

---

## 4. Timed run sheet

### 0:00 – 0:20 — Intro (landing page)

**Screen:** <https://vendoraboard.vercel.app>

**Say:**
> "This is VendorAboard, a vendor onboarding platform. Vendors register and upload three
> documents — PAN, GST certificate and a cancelled cheque. The platform extracts the data,
> validates it, detects duplicates and makes a deterministic decision, then emails the vendor.
> React and Vite on Vercel, FastAPI and Postgres on Render, OCR with Tesseract."

Keep it to three sentences. Do not read a feature list.

### 0:20 – 0:50 — Dashboard (30 s)

**Click:** *Staff sign in* is already done → **Overview**.

**Point at:**
- status counts (approved / pending / rejected / requires review)
- *Critical flags* and document KPIs (unreadable / low confidence)
- *Emails sent*

**Say:**
> "Every number here is computed from real rows — there are no mock metrics. The document
> cards already show one unreadable scan and one low-confidence extraction; those are the
> fail-safe cases I'll come back to."

### 0:50 – 2:40 — Happy path, live (110 s)

**Open a new tab:** <https://vendoraboard.vercel.app/register>

**Fill quickly by pasting the values above.** Five steps: Company → Contact → Tax → Bank →
Documents. Do not type character by character; paste each value and press Continue.

While filling, narrate in one or two sentences per step — don't narrate every keystroke:

> "The form validates locally with Zod, but the authoritative checks run server-side.
> PAN, GSTIN and IFSC are normalised and there is exactly one place a vendor can be created."

**On the Documents step, upload the three packet PDFs** to their matching slots, then click
**Submit application**.

> "Uploads are checked by extension, MIME type, magic bytes and size, then stored under a
> random name. The pipeline reads the PDF text layer first, falls back to pdfplumber, and only
> then runs Tesseract OCR. Classification, field extraction and 35 validation rules run
> inline, so the decision is ready by the time the request returns."

**If the spinner takes longer than ~20 s**, keep narrating; do not click twice.

### 2:40 – 3:20 — Result and vendor view (40 s)

**Screen:** registration success page (status badge + tracking link).

**Say:**
> "The decision is APPROVED, and this is the vendor's own tracking link. The token is
> single-purpose: only its SHA-256 hash is stored, it expires in 30 days, and the vendor
> view masks PAN and bank details."

**Optional (10 s):** open the tracking link, point at the masked PAN, then go back.

### 3:20 – 4:05 — Evidence in the staff view (45 s)

**Click:** **Applications** → open the new application (top of the list).

Show three tabs only:

1. **Validation** — “35 rules, all PASS.”
2. **Decision** — “Automated, APPROVED, with the reason ‘all mandatory documents present,
   all required fields complete, every critical rule passed’.”
3. **Documents** — one extracted field row per document (PAN, GSTIN, account, IFSC).

**Say:**
> "The engine is deterministic: REJECTED beats REQUIRES_REVIEW, which beats PENDING, which
> beats APPROVED. A missing document can only produce PENDING; a cross-document conflict can
> only produce REQUIRES_REVIEW; only a definitive format conflict auto-rejects. The optional
> LLM is never allowed to make the decision — at most it fills an extraction gap at low
> confidence."

### 4:05 – 4:40 — Edge case: unreadable document (35 s)

**Click:** **Applications** → `VA-2026-0005` · **Pinnacle Hardware Pvt Ltd**.

- **Documents** tab: PAN shows `UNREADABLE` / OCR failure.
- **Decision** tab: `REQUIRES_REVIEW` — *"PAN Card could not be read. OCR could not read
  meaningful text from this image."*

**Say:**
> "This is the fail-safe. A blurry scan is never guessed at and never auto-approved; it is
> routed to a human. The same list holds the other mandatory edge cases: `VA-2026-0003` has a
> PAN name that contradicts the form, `VA-2026-0004` is a duplicate of an existing vendor,
> `VA-2026-0002` is missing its bank proof, and `VA-2026-0006` is a definitive GSTIN/PAN
> structural rejection."

Point at the status chips while naming them — do not open all five.

### 4:40 – 5:00 — Audit, email, close (20 s)

**Click:** the new application → **Audit** tab (or **Emails** tab).

**Say:**
> "Every action writes an audit row: document processed, validation completed, decision
> generated, notification dispatched. Emails are real — this one went out through Brevo SMTP
> and the notification row stores the provider message ID and delivery status. Failures are
> recorded with the provider's error, not hidden."

**Close:**
> "That's the full path: register, extract, validate, decide, notify — with a human in the
> loop whenever the evidence is uncertain."

---

## 5. Fallbacks (know these before you hit record)

| Problem | What to do |
| --- | --- |
| `Aarav Textiles` comes back REQUIRES_REVIEW | You re-used packet A from a rehearsal. Switch to **Packet B** (`Bhavya Polymers`, values in its `form-values.txt`). |
| Render cold start on the first click | Keep talking, it resolves in 30–60 s. Pre-warming avoids this. |
| Email row shows FAILED | Don't hide it — that is honest error handling. Say the success page reports the provider's reason and the tracking link still works. |
| Uploads from earlier are missing | Expected: free-tier disk is ephemeral. Upload during the take. |
| You fumble the form | Finish the take only if the status is APPROVED; otherwise stop and use Packet B. Do not submit A twice. |

---

## 6. Quick facts worth saying once (not all of them)

- Four states, strict precedence: **REJECTED > REQUIRES_REVIEW > PENDING > APPROVED**.
- Missing document/field → **PENDING**; contradiction between documents → **REQUIRES_REVIEW**;
  provable format contradiction (GSTIN does not embed the PAN) → **REJECTED**.
- PAN and bank account are encrypted at rest; keyed HMAC fingerprints are used for duplicate
  lookups; the UI masks both.
- Duplicate detection is advisory: PAN/GSTIN fingerprints, normalised name similarity and
  email; a human decides.
- OCR is multi-pass (native, 2× upscale, denoise × layout modes) and scores passes; unreadable
  input fails safe.
- Tracking tokens: random, shown once, SHA-256 hash stored, 30-day TTL, per-application scope.
- Notifications are deduplicated per application/transition; failures are replayable.

---

## 7. After recording

- Watch it once at 1× and confirm the **APPROVED** badge is legible.
- Check the first 5 seconds: the app, not a blank tab or a spinner.
- Confirm the video is ≤ 5:00 (Loom shows the duration).
- Upload/share the Loom link; no editing needed.

If you want a third packet (a second re-record), ask and I'll generate
`Packet_C_...` with fresh identifiers.
