from typing import Any

from app.services.invoice import INVOICE_JSON_SCHEMA, InvoiceData, LineItem, validate_invoice


def make_invoice(**overrides: Any) -> InvoiceData:
    data: dict[str, Any] = {
        "invoice_number": "INV-1",
        "invoice_date": "2026-12-01",
        "due_date": "2026-12-31",
        "currency": "EUR",
        "vendor_name": "Acme GmbH",
        "vendor_tax_id": "DE123456789",
        "customer_name": "Example Ltd",
        "customer_tax_id": None,
        "line_items": [
            {"description": "Widget", "quantity": 2, "unit_price": 50, "amount": 100},
            {"description": "Service", "quantity": 1, "unit_price": 100, "amount": 100},
        ],
        "subtotal": 200,
        "tax_amount": 38,
        "total": 238,
    }
    data.update(overrides)
    return InvoiceData.model_validate(data)


def test_valid_invoice_has_no_issues() -> None:
    assert validate_invoice(make_invoice()) == []


def test_missing_required_fields() -> None:
    issues = validate_invoice(make_invoice(invoice_number=None, total=None, subtotal=None))
    assert "invoice_number is missing" in issues
    assert "total is missing" in issues


def test_bad_currency() -> None:
    assert validate_invoice(make_invoice(currency="euro")) == [
        "currency 'euro' is not an ISO 4217 code"
    ]


def test_due_date_before_invoice_date() -> None:
    assert validate_invoice(make_invoice(due_date="2026-11-01")) == [
        "due_date is before invoice_date"
    ]


def test_line_amount_mismatch() -> None:
    items = [
        {"description": "Widget", "quantity": 2, "unit_price": 50, "amount": 90},
        {"description": "Service", "quantity": 1, "unit_price": 110, "amount": 110},
    ]
    assert validate_invoice(make_invoice(line_items=items)) == [
        "line 1: quantity * unit_price != amount"
    ]


def test_lines_do_not_add_up_to_subtotal() -> None:
    issues = validate_invoice(make_invoice(subtotal=210, total=248))
    assert issues == ["line items sum to 200, subtotal is 210"]


def test_lines_compared_to_total_minus_tax_without_subtotal() -> None:
    assert validate_invoice(make_invoice(subtotal=None)) == []
    assert validate_invoice(make_invoice(subtotal=None, total=250)) == [
        "line items sum to 200, total minus tax is 212"
    ]


def test_totals_do_not_add_up() -> None:
    assert validate_invoice(make_invoice(total=240)) == ["subtotal + tax_amount != total"]


def test_rounding_within_tolerance() -> None:
    assert validate_invoice(make_invoice(total="238.01")) == []


def test_json_schema_matches_models() -> None:
    line_schema = INVOICE_JSON_SCHEMA["properties"]["line_items"]["items"]
    assert list(INVOICE_JSON_SCHEMA["properties"]) == list(InvoiceData.model_fields)
    assert list(line_schema["properties"]) == list(LineItem.model_fields)
