from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str
    qty: float
    unit_price: float
    amount: float


class InvoiceDocument(BaseModel):
    doc_id: str
    vendor_name: str
    po_reference: Optional[str] = None
    invoice_date: Optional[str] = None
    items: List[LineItem] = Field(default_factory=list)
    subtotal: float
    vat: float
    total: float
    currency: str = "THB"


class AuditFinding(BaseModel):
    rule: str
    severity: Literal["INFO", "WARNING", "CRITICAL"]
    message: str


class AgentAuditResult(BaseModel):
    doc_id: str
    status: Literal["APPROVED", "NEEDS_REVIEW", "FLAGGED"]
    risk_score: int = Field(ge=0, le=100)
    findings: List[AuditFinding]
    agent_summary: str
    recommended_action: str