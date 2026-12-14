from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict

MONEY_TOLERANCE = Decimal("0.02")


class LineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str | None
    quantity: Decimal | None
    unit_price: Decimal | None
    amount: Decimal | None


class InvoiceData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invoice_number: str | None
    invoice_date: date | None
    due_date: date | None
    currency: str | None
    vendor_name: str | None
    vendor_tax_id: str | None
    customer_name: str | None
    customer_tax_id: str | None
    line_items: list[LineItem]
    subtotal: Decimal | None
    tax_amount: Decimal | None
    total: Decimal | None


def _nullable(type_: str, **extra: Any) -> dict[str, Any]:
    return {"anyOf": [{"type": type_, **extra}, {"type": "null"}]}


def _object(properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


INVOICE_JSON_SCHEMA = _object(
    {
        "invoice_number": _nullable("string"),
        "invoice_date": _nullable("string", description="YYYY-MM-DD"),
        "due_date": _nullable("string", description="YYYY-MM-DD"),
        "currency": _nullable("string", description="ISO 4217 code, e.g. EUR"),
        "vendor_name": _nullable("string"),
        "vendor_tax_id": _nullable("string"),
        "customer_name": _nullable("string"),
        "customer_tax_id": _nullable("string"),
        "line_items": {
            "type": "array",
            "items": _object(
                {
                    "description": _nullable("string"),
                    "quantity": _nullable("number"),
                    "unit_price": _nullable("number"),
                    "amount": _nullable("number"),
                }
            ),
        },
        "subtotal": _nullable("number", description="Total before tax"),
        "tax_amount": _nullable("number"),
        "total": _nullable("number", description="Amount due including tax"),
    }
)

REQUIRED_FIELDS = ("invoice_number", "invoice_date", "vendor_name", "currency", "total")


def _close(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) <= MONEY_TOLERANCE


def validate_invoice(invoice: InvoiceData) -> list[str]:
    issues = [f"{name} is missing" for name in REQUIRED_FIELDS if getattr(invoice, name) is None]

    if invoice.currency is not None and not (
        len(invoice.currency) == 3 and invoice.currency.isalpha() and invoice.currency.isupper()
    ):
        issues.append(f"currency {invoice.currency!r} is not an ISO 4217 code")

    if invoice.invoice_date and invoice.due_date and invoice.due_date < invoice.invoice_date:
        issues.append("due_date is before invoice_date")

    for index, item in enumerate(invoice.line_items, start=1):
        if item.quantity is None or item.unit_price is None or item.amount is None:
            continue
        if not _close(item.quantity * item.unit_price, item.amount):
            issues.append(f"line {index}: quantity * unit_price != amount")

    amounts = [item.amount for item in invoice.line_items]
    if amounts and all(amount is not None for amount in amounts):
        lines_sum = sum(amounts, Decimal(0))
        if invoice.subtotal is not None:
            expected, label = invoice.subtotal, "subtotal"
        elif invoice.total is not None:
            expected, label = invoice.total - (invoice.tax_amount or Decimal(0)), "total minus tax"
        else:
            expected, label = None, ""
        if expected is not None and not _close(lines_sum, expected):
            issues.append(f"line items sum to {lines_sum}, {label} is {expected}")

    if invoice.subtotal is not None and invoice.total is not None:
        tax = invoice.tax_amount or Decimal(0)
        if not _close(invoice.subtotal + tax, invoice.total):
            issues.append("subtotal + tax_amount != total")

    return issues
