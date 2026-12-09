import json
import sys
from pathlib import Path

ROOT_DIR = str(Path(__file__).resolve().parent.parent)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import streamlit as st
from src.agent import audit_invoice_with_agent
from src.extractor import extract_from_image, load_purchase_orders, load_sample_invoices
from src.schema import InvoiceDocument

st.set_page_config(page_title="DocIntel Invoice Agent", layout="wide")
st.title("Smart Invoice & Receipt Reconciliation Agent")
st.caption("Document Intelligence Solution for SME Procurement & Accounting")

po_map = load_purchase_orders(str(Path(ROOT_DIR) / "data" / "purchase_orders.json"))
samples = load_sample_invoices(str(Path(ROOT_DIR) / "data" / "sample_invoices.json"))
sample_by_id = {s.doc_id: s for s in samples}

mode = st.sidebar.radio("Input Source", ["Sample Invoices (Demo)", "Upload Invoice Image (Gemini)"])

invoice: InvoiceDocument | None = None

if mode == "Sample Invoices (Demo)":
    selected_id = st.sidebar.selectbox("Choose Sample Document", list(sample_by_id.keys()))
    invoice = sample_by_id[selected_id]
else:
    uploaded = st.sidebar.file_uploader("Upload PNG / JPG Invoice", type=["png", "jpg", "jpeg"])
    if uploaded is not None:
        temp_path = str(Path(ROOT_DIR) / f"temp_{uploaded.name}")
        with open(temp_path, "wb") as f:
            f.write(uploaded.getbuffer())
        try:
            invoice = extract_from_image(temp_path)
        except Exception as e:
            st.error(f"Extraction error: {e}")

if invoice:
    result = audit_invoice_with_agent(invoice, po_map)

    col1, col2, col3 = st.columns(3)
    col1.metric("Audit Status", result.status)
    col2.metric("Risk Score", f"{result.risk_score} / 100")
    col3.metric("Invoice Total", f"{invoice.total:,.2f} {invoice.currency}")

    st.subheader("Extracted Structured Data")
    st.json(json.loads(invoice.model_dump_json()))

    st.subheader("AI Agent Audit & Reconciliation Findings")
    st.info(f"**Agent Summary:** {result.agent_summary}")
    st.warning(f"**Recommended Action:** {result.recommended_action}")

    for finding in result.findings:
        st.write(f"- **[{finding.severity}] `{finding.rule}`:** {finding.message}")