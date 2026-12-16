import json
from pathlib import Path

from app.services.invoice import InvoiceData
from app.services.llm import LLMError
from evals.__main__ import CASES_DIR, run_case
from evals.scoring import Case, CaseResult, accuracy, compare, load_cases, render_report
from tests.test_extractions import FakeLLM

INVOICE = InvoiceData(
    invoice_number="INV-1",
    invoice_date="2026-12-01",
    due_date=None,
    currency="EUR",
    vendor_name="ACME GmbH",
    vendor_tax_id="DE123",
    customer_name=None,
    customer_tax_id=None,
    line_items=[{"description": "Work", "quantity": 1, "unit_price": 100, "amount": 100}],
    subtotal=100,
    tax_amount=0,
    total=100,
)


def changed(**fields: object) -> InvoiceData:
    return InvoiceData.model_validate({**INVOICE.model_dump(), **fields})


def test_compare_ignores_case_punctuation_and_number_format() -> None:
    actual = changed(vendor_name="«Acme GMBH»", total="100.00")

    assert all(compare(INVOICE, actual).values())


def test_compare_reports_wrong_fields() -> None:
    line_items = [{"description": "Work", "quantity": 1, "unit_price": 100, "amount": 90}]
    actual = changed(total=110, invoice_number=None, line_items=line_items)

    wrong = [name for name, ok in compare(INVOICE, actual).items() if not ok]

    assert wrong == ["invoice_number", "total", "line_items"]


def test_load_cases_reads_text_and_expected(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("Invoice INV-1")
    (tmp_path / "a.json").write_text(INVOICE.model_dump_json())

    [case] = load_cases(tmp_path)

    assert (case.name, case.text, case.expected) == ("a", "Invoice INV-1", INVOICE)


def test_bundled_cases_load() -> None:
    cases = load_cases(CASES_DIR)

    assert len(cases) >= 20
    assert all(case.text for case in cases)


def test_report_shows_accuracy_and_mismatches() -> None:
    case = Case("a", "text", INVOICE)
    results = [
        CaseResult(case, actual=INVOICE),
        CaseResult(case, actual=changed(total=110), issues=["subtotal + tax_amount != total"]),
        CaseResult(case, error="model refused"),
    ]

    report = render_report(results, "Eval")

    assert accuracy(results) == 23 / 36
    assert "**Accuracy: 63.9%** of fields, 1/3 invoices fully correct" in report
    assert "Sent to review: 1, failed: 1" in report
    assert "| a | total | `100` | `110` |" in report
    assert "| a | error | | model refused |" in report


def test_run_case_scores_the_extraction() -> None:
    llm = FakeLLM(json.loads(INVOICE.model_dump_json()))

    result = run_case(llm, Case("a", "Invoice INV-1", INVOICE))

    assert llm.calls == ["Invoice INV-1"]
    assert (result.actual, result.issues, result.error) == (INVOICE, [], None)
    assert (result.input_tokens, result.output_tokens) == (100, 20)


def test_run_case_records_errors() -> None:
    llm = FakeLLM(LLMError("model refused", retryable=False))

    result = run_case(llm, Case("a", "Invoice INV-1", INVOICE))

    assert result.error == "model refused"
    assert not any(result.fields.values())
