import os
from google import genai
from src.schema import AgentAuditResult, AuditFinding, InvoiceDocument


def run_deterministic_checks(inv: InvoiceDocument, po_map: dict[str, dict]) -> list[AuditFinding]:
    findings: list[AuditFinding] = []

    if inv.items:
        items_sum = round(sum(i.amount for i in inv.items), 2)
        if abs(items_sum - inv.subtotal) > 0.01:
            findings.append(
                AuditFinding(
                    rule="LINE_ITEM_SUBTOTAL_MISMATCH",
                    severity="CRITICAL",
                    message=f"Line items sum ({items_sum:.2f}) != subtotal ({inv.subtotal:.2f}).",
                )
            )

    expected_total = round(inv.subtotal + inv.vat, 2)
    if abs(expected_total - inv.total) > 0.01:
        findings.append(
            AuditFinding(
                rule="TOTAL_CALCULATION_ERROR",
                severity="CRITICAL",
                message=f"Subtotal + VAT ({expected_total:.2f}) != invoice total ({inv.total:.2f}).",
            )
        )

    expected_vat = round(inv.subtotal * 0.07, 2)
    if abs(expected_vat - inv.vat) > 1.0:
        findings.append(
            AuditFinding(
                rule="VAT_RATE_ANOMALY",
                severity="WARNING",
                message=f"VAT is {inv.vat:.2f}, expected ~{expected_vat:.2f} (7% of subtotal).",
            )
        )

    if inv.po_reference and inv.po_reference in po_map:
        po = po_map[inv.po_reference]
        approved = float(po["approved_total"])
        po_vendor = str(po.get("vendor_name", "")).strip().lower()
        inv_vendor = (inv.vendor_name or "").strip().lower()

        if po_vendor and inv_vendor and po_vendor != inv_vendor:
            findings.append(
                AuditFinding(
                    rule="VENDOR_MISMATCH",
                    severity="CRITICAL",
                    message=f"Vendor '{inv.vendor_name}' does not match {inv.po_reference} vendor '{po.get('vendor_name')}'.",
                )
            )

        if inv.total > approved + 0.01:
            diff = round(inv.total - approved, 2)
            findings.append(
                AuditFinding(
                    rule="EXCEEDS_APPROVED_PO",
                    severity="CRITICAL",
                    message=f"Invoice total ({inv.total:.2f}) exceeds {inv.po_reference} ({approved:.2f}) by {diff:.2f} {inv.currency}.",
                )
            )
        elif abs(inv.total - approved) <= 0.01:
            findings.append(
                AuditFinding(
                    rule="PO_EXACT_MATCH",
                    severity="INFO",
                    message=f"Exact match with approved {inv.po_reference} ({approved:.2f} {inv.currency}).",
                )
            )
    else:
        findings.append(
            AuditFinding(
                rule="MISSING_PO_MATCH",
                severity="WARNING",
                message=f"PO reference '{inv.po_reference}' not found in open PO records.",
            )
        )

    return findings


def audit_invoice_with_agent(inv: InvoiceDocument, po_map: dict[str, dict]) -> AgentAuditResult:
    findings = run_deterministic_checks(inv, po_map)

    critical_count = sum(1 for f in findings if f.severity == "CRITICAL")
    warning_count = sum(1 for f in findings if f.severity == "WARNING")
    risk_score = min(100, critical_count * 45 + warning_count * 20)

    if critical_count > 0:
        status = "FLAGGED"
        default_action = "Hold payment and send discrepancy report to Procurement & Accounting."
    elif warning_count > 0:
        status = "NEEDS_REVIEW"
        default_action = "Review warning details before approving payment."
    else:
        status = "APPROVED"
        default_action = "Proceed to payment schedule."

    default_summary = (
        f"Audited {inv.doc_id} from {inv.vendor_name}. "
        f"Found {critical_count} critical issue(s) and {warning_count} warning(s)."
    )

    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        try:
            client = genai.Client(api_key=api_key)
            prompt = (
                "You are a concise accounting audit AI agent. Given this invoice and rule findings, "
                "write a 2-sentence audit summary and 1 concrete next action.\n"
                f"Invoice: {inv.model_dump_json()}\n"
                f"Findings: {[f.model_dump() for f in findings]}"
            )
            res = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
            if res.text:
                default_summary = res.text.strip()
        except Exception:
            pass

    return AgentAuditResult(
        doc_id=inv.doc_id,
        status=status,
        risk_score=risk_score,
        findings=findings,
        agent_summary=default_summary,
        recommended_action=default_action,
    )