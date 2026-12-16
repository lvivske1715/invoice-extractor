import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from app.services.invoice import InvoiceData, LineItem
from app.services.pdf import extract_text

SCALAR_FIELDS = [name for name in InvoiceData.model_fields if name != "line_items"]
FIELDS = [*SCALAR_FIELDS, "line_items"]


@dataclass
class Case:
    name: str
    text: str
    expected: InvoiceData


@dataclass
class CaseResult:
    case: Case
    actual: InvoiceData | None = None
    error: str | None = None
    issues: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def fields(self) -> dict[str, bool]:
        if self.actual is None:
            return dict.fromkeys(FIELDS, False)
        return compare(self.case.expected, self.actual)


def load_cases(directory: Path) -> list[Case]:
    cases = []
    for expected_path in sorted(directory.glob("*.json")):
        pdf = expected_path.with_suffix(".pdf")
        text = (
            extract_text(pdf.read_bytes())
            if pdf.exists()
            else expected_path.with_suffix(".txt").read_text()
        )
        expected = InvoiceData.model_validate_json(expected_path.read_text())
        cases.append(Case(expected_path.stem, text, expected))
    return cases


def _normalize(value: object) -> object:
    return re.sub(r"[\W_]+", "", value.casefold()) if isinstance(value, str) else value


def _item_key(item: LineItem) -> tuple[object, ...]:
    return tuple(_normalize(value) for value in item.model_dump().values())


def compare(expected: InvoiceData, actual: InvoiceData) -> dict[str, bool]:
    result = {
        name: _normalize(getattr(expected, name)) == _normalize(getattr(actual, name))
        for name in SCALAR_FIELDS
    }
    result["line_items"] = [_item_key(item) for item in expected.line_items] == [
        _item_key(item) for item in actual.line_items
    ]
    return result


def accuracy(results: list[CaseResult]) -> float:
    scores = [ok for result in results for ok in result.fields.values()]
    return sum(scores) / len(scores) if scores else 0.0


def _show(value: object) -> str:
    if isinstance(value, list):
        value = [item.model_dump(mode="json") for item in value]
        return f"`{json.dumps(value, ensure_ascii=False)}`"
    return "—" if value is None else f"`{value}`"


def render_report(results: list[CaseResult], title: str) -> str:
    fully_correct = sum(all(result.fields.values()) for result in results)
    lines = [
        f"## {title}",
        "",
        f"**Accuracy: {accuracy(results):.1%}** of fields, "
        f"{fully_correct}/{len(results)} invoices fully correct",
        "",
        f"Sent to review: {sum(bool(result.issues) for result in results)}, "
        f"failed: {sum(result.error is not None for result in results)}, "
        f"tokens: {sum(r.input_tokens for r in results)} in / "
        f"{sum(r.output_tokens for r in results)} out",
        "",
        "| Field | Accuracy |",
        "| --- | --- |",
    ]
    for name in FIELDS:
        correct = sum(result.fields[name] for result in results)
        lines.append(f"| {name} | {correct}/{len(results)} |")

    mismatches = []
    for result in results:
        if result.error is not None:
            mismatches.append(f"| {result.case.name} | error | | {result.error} |")
            continue
        for name, ok in result.fields.items():
            if not ok:
                expected = _show(getattr(result.case.expected, name))
                actual = _show(getattr(result.actual, name))
                mismatches.append(f"| {result.case.name} | {name} | {expected} | {actual} |")
    if mismatches:
        lines += ["", "| Case | Field | Expected | Actual |", "| --- | --- | --- | --- |"]
        lines += mismatches
    return "\n".join(lines) + "\n"
