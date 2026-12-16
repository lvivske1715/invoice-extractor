import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.models import Run
from app.services.extraction import call_with_retries
from app.services.invoice import validate_invoice
from app.services.llm import PROMPT_VERSION, LLMClient, LLMConfigError, LLMError, get_llm_client
from evals.scoring import Case, CaseResult, accuracy, load_cases, render_report

CASES_DIR = Path(__file__).parent / "cases"


def run_case(client: LLMClient, case: Case) -> CaseResult:
    run = Run(attempts=0)
    result = CaseResult(case)
    try:
        result.actual = call_with_retries(client, case.text, run)
        result.issues = validate_invoice(result.actual)
    except LLMError as exc:
        result.error = str(exc)[:300]
    result.input_tokens = run.input_tokens or 0
    result.output_tokens = run.output_tokens or 0
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure extraction accuracy on labeled invoices.")
    parser.add_argument("--cases", type=Path, default=CASES_DIR)
    parser.add_argument("--report", type=Path, help="also append the report to this file")
    parser.add_argument("--min-accuracy", type=float, default=0.0, help="fail below this share")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    cases = load_cases(args.cases)
    try:
        client = get_llm_client()
    except LLMConfigError as exc:
        raise SystemExit(f"eval is not configured: {exc}") from exc
    try:
        with ThreadPoolExecutor(args.workers) as pool:
            results = list(pool.map(lambda case: run_case(client, case), cases))
    finally:
        client.close()

    title = f"Extraction eval: {client.provider} {client.model}, prompt {PROMPT_VERSION}"
    report = render_report(results, title)
    print(report)
    if args.report:
        with args.report.open("a") as file:
            file.write(report)
    if accuracy(results) < args.min_accuracy:
        raise SystemExit(f"accuracy is below {args.min_accuracy:.0%}")


if __name__ == "__main__":
    main()
