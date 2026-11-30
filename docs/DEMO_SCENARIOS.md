# VendorAboard demo scenarios

Six synthetic applications are seeded when `SEED_DEMO_DATA=true`. Five map to the required case-study scenarios; the sixth demonstrates a definitive rejection.

Default admin: `admin@vendoraboard.com` / `Admin@12345`.

| # | Application | Company | Scenario | Status |
| --- | --- | --- | --- | --- |
| 1 | VA-2026-0001 | ABC Technologies Pvt Ltd | Fully valid | APPROVED |
| 2 | VA-2026-0002 | Nova Supplies Pvt Ltd | Missing bank proof | PENDING |
| 3 | VA-2026-0003 | Sunrise Logistics Pvt Ltd | Inconsistent PAN holder name | REQUIRES_REVIEW |
| 4 | VA-2026-0004 | ABC Technologies Private Limited | Potential duplicate | REQUIRES_REVIEW |
| 5 | VA-2026-0005 | Pinnacle Hardware Pvt Ltd | Unreadable PAN image | REQUIRES_REVIEW |
| 6 | VA-2026-0006 | Zenith Traders Pvt Ltd | GSTIN/PAN structure mismatch | REJECTED |

---

## Scenario 1 — Fully valid vendor (APPROVED)

**Input:** PAN, GST certificate and cancelled cheque, all consistent with the registration form.

**Pipeline:**
- All three documents classified and extracted from the PDF text layer.
- PAN/GSTIN/IFSC/email/phone formats pass.
- Cross-document company name, PAN, GSTIN and bank account checks pass.
- No duplicate fingerprints, no low-confidence fields.

**Result:** `APPROVED` with all checks listed as successful, and an approval email stored in notification history.

**What to show:** Dashboard approved count, submission detail → Decision tab, validation tab (all PASS), audit timeline ending in decision + email.

---

## Scenario 2 — Missing bank proof (PENDING)

**Input:** PAN and GST certificate only; the bank-proof slot is empty.

**Pipeline:**
- Required-document rule produces `DOC_REQUIRED_BANK_PROOF` → FAIL.
- Decision engine selects `PENDING` and lists the missing document.
- A tracking token is issued and the "Additional Information Required" email is stored.

**Recovery loop:**
1. Open **Track application** and use the latest tracking link from **Notifications** (or open the submission as admin).
2. Upload a bank proof for the missing slot.
3. The submission is reprocessed, validation re-runs, the status is recalculated (typically APPROVED) and a new status email is recorded.

The vendor never creates a second application; document versions are retained.

---

## Scenario 3 — Inconsistent information (REQUIRES_REVIEW)

**Input:** Registration form and GST certificate say *Sunrise Logistics Pvt Ltd*; the PAN document reads *MERIDIAN TRADERS PVT LTD*.

**Pipeline:**
- `MATCH_COMPANY_NAME_FORM_VS_PAN` fails with both values and a fuzzy score below the review threshold.
- The conflict is a cross-document inconsistency, not a definitive format failure, so it cannot auto-reject.

**Result:** `REQUIRES_REVIEW`; the review panel highlights expected vs actual values. A reviewer can request a corrected PAN, add a comment, correct the extracted field, or approve/reject with justification.

---

## Scenario 4 — Duplicate vendor (REQUIRES_REVIEW)

**Input:** A second registration using the same PAN (`ABCDE1234F`), GSTIN and bank account as VA-2026-0001, with a similar legal name.

**Pipeline:**
- Keyed fingerprints match the existing vendor for PAN, GSTIN and bank account.
- Normalised-name similarity also matches.
- Duplicate rules are warnings, never automatic rejection.

**Result:** `REQUIRES_REVIEW`. The duplicate panel shows the existing application reference and the matching reason, while the applicant never sees the other vendor's data. A reviewer confirms whether it is the same entity and records the outcome.

---

## Scenario 5 — Unreadable document (REQUIRES_REVIEW)

**Input:** A noise/blurred PNG instead of a readable PAN card.

**Pipeline:**
- The image passes file-security checks but OCR cannot produce reliable PAN fields.
- The document is flagged with low extraction confidence / unreadable state and the reason is stored.
- No values are invented; the missing PAN fields are reported as extraction gaps.

**Result:** `REQUIRES_REVIEW`. The reviewer can inspect the original file, request a replacement and reprocess it when uploaded. Dashboard document KPIs show the low-confidence/unreadable count.

---

## Scenario 6 — Definitive rejection (REJECTED)

**Input:** PAN `ZENIT9999T` but GSTIN `19XYZAB1234C1Z7`, whose embedded PAN is `XYZAB1234C`.

**Pipeline:**
- Both identifiers are individually well-formed.
- `MATCH_GSTIN_PAN_STRUCTURE` proves the GSTIN does not embed the submitted PAN.
- The failure is definitive and based on reliable submitted/extracted data.

**Result:** `REJECTED` with a documented reason and next action. Uncertain OCR or fuzzy name matches never trigger rejection.

---

## Manual review walkthrough

1. Sign in and open **Reviews** — all `REQUIRES_REVIEW` applications are queued.
2. Open a submission and inspect the seven tabs: Overview, Documents, Extraction, Validation, Duplicates, Decision, Audit.
3. Try a field correction — the original and corrected values are stored separately and an audit event is written.
4. Add a review comment.
5. Approve, reject or request information. Approval/rejection requires a justification and records previous status, new status, reviewer and timestamp.
6. Confirm the new email in **Notifications** and the new entries in **Audit Logs**.

Every action in this list hits a real endpoint and changes persisted state.
