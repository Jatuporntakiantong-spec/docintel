import json
import os
from PIL import Image
from google import genai
from src.schema import InvoiceDocument

SYSTEM_EXTRACTION_PROMPT = """
Extract invoice fields strictly matching this JSON schema:
{
  "doc_id": "string",
  "vendor_name": "string",
  "po_reference": "string or null",
  "invoice_date": "YYYY-MM-DD or null",
  "items": [{"description": "string", "qty": number, "unit_price": number, "amount": number}],
  "subtotal": number,
  "vat": number,
  "total": number,
  "currency": "THB"
}
Return ONLY valid JSON without markdown fences.
"""


def extract_from_image(image_path: str) -> InvoiceDocument:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set. Use sample JSON or set GEMINI_API_KEY.")

    client = genai.Client(api_key=api_key)
    img = Image.open(image_path)
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[img, SYSTEM_EXTRACTION_PROMPT],
        config={"response_mime_type": "application/json"},
    )
    data = json.loads(response.text)
    return InvoiceDocument(**data)


def load_sample_invoices(path: str = "data/sample_invoices.json") -> list[InvoiceDocument]:
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return [InvoiceDocument(**item) for item in raw]


def load_purchase_orders(path: str = "data/purchase_orders.json") -> dict[str, dict]:
    with open(path, "r", encoding="utf-8") as f:
        orders = json.load(f)
    return {po["po_number"]: po for po in orders}