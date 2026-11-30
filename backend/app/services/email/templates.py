"""HTML email templates for VendorAboard notifications."""
from __future__ import annotations

from app.core import constants as C

BRAND = "VendorAboard"
BRAND_COLOR = "#0f2b5b"
ACCENT = "#2563eb"


def layout(title: str, body: str, footer_note: str = "") -> str:
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f1f5f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f1f5f9;padding:32px 12px;">
    <tr><td align="center">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#ffffff;border-radius:14px;overflow:hidden;border:1px solid #e2e8f0;">
        <tr>
          <td style="background:{BRAND_COLOR};padding:22px 28px;">
            <div style="color:#ffffff;font-size:20px;font-weight:700;letter-spacing:-0.3px;">{BRAND}</div>
            <div style="color:#c7d6f5;font-size:12px;margin-top:2px;">Vendor Onboarding &amp; Verification</div>
          </td>
        </tr>
        <tr>
          <td style="padding:28px;">
            <h1 style="margin:0 0 16px;font-size:20px;color:#0f172a;">{title}</h1>
            {body}
          </td>
        </tr>
        <tr>
          <td style="padding:18px 28px;background:#f8fafc;border-top:1px solid #e2e8f0;color:#64748b;font-size:12px;line-height:1.6;">
            {footer_note}
            <div style="margin-top:8px;">This is an automated message from {BRAND}. Please do not reply directly to this email.</div>
          </td>
        </tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""


def _status_pill(status: str) -> str:
    colors = {
        C.APPROVED: ("#dcfce7", "#166534"),
        C.PENDING: ("#fef3c7", "#92400e"),
        C.REJECTED: ("#fee2e2", "#991b1b"),
        C.REQUIRES_REVIEW: ("#e0e7ff", "#3730a3"),
    }
    bg, fg = colors.get(status, ("#e2e8f0", "#334155"))
    return (
        f'<span style="display:inline-block;padding:4px 12px;border-radius:999px;'
        f'background:{bg};color:{fg};font-size:12px;font-weight:600;letter-spacing:0.3px;">'
        f"{status.replace('_', ' ')}</span>"
    )


def _kv_table(rows: list[tuple[str, str]]) -> str:
    cells = "".join(
        f'<tr><td style="padding:6px 0;color:#64748b;font-size:13px;width:42%;">{k}</td>'
        f'<td style="padding:6px 0;color:#0f172a;font-size:13px;font-weight:600;">{v}</td></tr>'
        for k, v in rows
    )
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{cells}</table>'


def _button(url: str, label: str) -> str:
    return (
        f'<a href="{url}" style="display:inline-block;margin-top:18px;background:{ACCENT};'
        f'color:#ffffff;text-decoration:none;padding:11px 20px;border-radius:8px;'
        f'font-size:14px;font-weight:600;">{label}</a>'
    )


def _list(items: list[str]) -> str:
    if not items:
        return ""
    lis = "".join(
        f'<li style="margin-bottom:6px;color:#0f172a;font-size:13px;">{i}</li>' for i in items
    )
    return f'<ul style="margin:10px 0 0;padding-left:20px;">{lis}</ul>'


def build_notification(
    notification_type: str,
    *,
    company_name: str,
    application_id: str,
    tracking_url: str,
    support_email: str,
    status: str = "",
    missing_documents: list[str] | None = None,
    missing_fields: list[str] | None = None,
    reason: str | None = None,
    message: str | None = None,
) -> tuple[str, str]:
    """Return (subject, html)."""
    missing_documents = missing_documents or []
    missing_fields = missing_fields or []
    docs_html = _list(missing_documents)
    fields_html = _list(missing_fields)
    support = f'<div style="margin-top:12px;">Need help? Contact <a href="mailto:{support_email}" style="color:{ACCENT};">{support_email}</a></div>'
    footer = f"{BRAND} · Vendor onboarding automation"

    if notification_type == C.NOTIF_SUBMITTED:
        subject = "VendorAboard - Application Received"
        body = f"""
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">
          Dear {company_name},</p>
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">
          We have received your vendor registration application. Automated document processing and
          verification have started.</p>
        {_kv_table([("Application ID", application_id), ("Status", _status_pill(C.PENDING))])}
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:16px 0 0;">
          You can track the progress of your application using the button below.</p>
        {_button(tracking_url, "Track Application")}
        {support}"""

    elif notification_type == C.NOTIF_APPROVED:
        subject = "VendorAboard - Vendor Application Approved"
        body = f"""
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">Dear {company_name},</p>
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">
          We are pleased to inform you that your vendor application has been
          <strong>approved</strong>.</p>
        {_kv_table([("Application ID", application_id), ("Status", _status_pill(status or C.APPROVED))])}
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:16px 0 0;">
          Your procurement team contact will reach out with onboarding and purchase-order details.
          Please keep your statutory documents up to date.</p>
        {_button(tracking_url, "View Application")}
        {support}"""

    elif notification_type == C.NOTIF_PENDING:
        subject = "VendorAboard - Additional Information Required"
        body = f"""
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">Dear {company_name},</p>
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">
          Your application is incomplete and requires additional information before verification
          can continue.</p>
        {_kv_table([("Application ID", application_id), ("Status", _status_pill(C.PENDING))])}
        {'<h3 style="font-size:14px;color:#0f172a;margin:18px 0 0;">Missing documents</h3>' + docs_html if missing_documents else ''}
        {'<h3 style="font-size:14px;color:#0f172a;margin:18px 0 0;">Missing information</h3>' + fields_html if missing_fields else ''}
        {f'<p style="color:#334155;font-size:13px;line-height:1.7;margin-top:14px;"><strong>Note:</strong> {message}</p>' if message else ''}
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:16px 0 0;">
          You can upload the requested documents or correct the information from your tracking page.
          You do not need to create a new application.</p>
        {_button(tracking_url, "Submit Missing Information")}
        {support}"""

    elif notification_type == C.NOTIF_REJECTED:
        subject = "VendorAboard - Application Status Update"
        body = f"""
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">Dear {company_name},</p>
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">
          After review, your vendor application was <strong>not approved</strong>.</p>
        {_kv_table([("Application ID", application_id), ("Status", _status_pill(C.REJECTED))])}
        <h3 style="font-size:14px;color:#0f172a;margin:18px 0 0;">Reason</h3>
        <p style="color:#334155;font-size:13px;line-height:1.7;margin:6px 0 0;">{reason or "The application did not meet the required verification criteria."}</p>
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:16px 0 0;">
          If you believe this decision is incorrect, please contact our support team with your
          application ID.</p>
        {_button(tracking_url, "View Application")}
        {support}"""

    elif notification_type == C.NOTIF_REVIEW:
        subject = "VendorAboard - Application Under Review"
        body = f"""
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">Dear {company_name},</p>
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">
          Your application requires additional verification by our onboarding team. It is currently
          under review.</p>
        {_kv_table([("Application ID", application_id), ("Status", _status_pill(C.REQUIRES_REVIEW))])}
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:16px 0 0;">
          No action is required from you at this time. We will notify you as soon as the status
          changes.</p>
        {_button(tracking_url, "Track Application")}
        {support}"""

    elif notification_type == C.NOTIF_INFO_RECEIVED:
        subject = "VendorAboard - Information Received"
        body = f"""
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">Dear {company_name},</p>
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">
          Thank you. The additional documents and information you provided have been received, and
          reprocessing has started.</p>
        {_kv_table([("Application ID", application_id), ("Status", _status_pill(C.PENDING))])}
        {_button(tracking_url, "Track Application")}
        {support}"""

    else:  # NOTIF_REPROCESSED
        subject = "VendorAboard - Application Status Updated"
        body = f"""
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">Dear {company_name},</p>
        <p style="color:#334155;font-size:14px;line-height:1.7;margin:0 0 16px;">
          Your application has been reprocessed and its status has been updated.</p>
        {_kv_table([("Application ID", application_id), ("Status", _status_pill(status or C.PENDING))])}
        {f'<p style="color:#334155;font-size:13px;line-height:1.7;margin-top:14px;">{reason}</p>' if reason else ''}
        {_button(tracking_url, "View Application")}
        {support}"""

    return subject, layout(subject.replace("VendorAboard - ", ""), body, footer)


def render_template(text: str, context: dict) -> str:
    """Substitute ``{{placeholder}}`` tokens, leaving unknown tokens untouched."""
    import re

    def replace(match: re.Match) -> str:
        key = match.group(1)
        value = context.get(key)
        return "" if value is None else str(value)

    return re.sub(r"\{\{\s*(\w+)\s*\}\}", replace, text)
