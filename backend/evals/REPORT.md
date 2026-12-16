## Extraction eval: anthropic claude-haiku-5-5, prompt invoice-v1

**Accuracy: 99.0%** of fields, 22/25 invoices fully correct

Sent to review: 2, failed: 0, tokens: 44991 in / 10118 out

| Field | Accuracy |
| --- | --- |
| invoice_number | 25/25 |
| invoice_date | 25/25 |
| due_date | 25/25 |
| currency | 25/25 |
| vendor_name | 25/25 |
| vendor_tax_id | 25/25 |
| customer_name | 24/25 |
| customer_tax_id | 24/25 |
| subtotal | 25/25 |
| tax_amount | 25/25 |
| total | 25/25 |
| line_items | 24/25 |

| Case | Field | Expected | Actual |
| --- | --- | --- | --- |
| 01-ua-vat-pdf | customer_tax_id | `44120384` | — |
| 02-en-export-pdf | line_items | `[{"description": "Backend development (FastAPI), November 2026", "quantity": "62", "unit_price": "45.00", "amount": "2790.00"}, {"description": "Code review & architecture consulting", "quantity": "8", "unit_price": "60.00", "amount": "480.00"}, {"description": "Cloud infrastructure setup", "quantity": "1", "unit_price": "350.00", "amount": "350.00"}]` | `[{"description": "Backend development (FastAPI), November 2026", "quantity": "62", "unit_price": "45", "amount": "2790"}, {"description": "Code review & architecture consulting", "quantity": "8", "unit_price": "60", "amount": "480"}, {"description": "Cloud infrastructure setup service", "quantity": "1", "unit_price": "350", "amount": "350"}]` |
| 20-ua-usd | customer_name | `Brightwave Media Ltd` | `Brightwave Media Ltd (United Kingdom)` |
