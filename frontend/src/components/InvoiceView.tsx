import { label } from "../format";
import { INVOICE_FIELDS } from "../invoiceDraft";
import type { Invoice } from "../types";

export default function InvoiceView({ invoice }: { invoice: Invoice }) {
  return (
    <>
      <dl className="fields">
        {INVOICE_FIELDS.map((field) => (
          <div key={field}>
            <dt>{label(field)}</dt>
            <dd>{invoice[field] ?? "—"}</dd>
          </div>
        ))}
      </dl>
      {invoice.line_items.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Description</th>
              <th className="number">Quantity</th>
              <th className="number">Unit price</th>
              <th className="number">Amount</th>
            </tr>
          </thead>
          <tbody>
            {invoice.line_items.map((item, index) => (
              <tr key={index}>
                <td>{item.description ?? "—"}</td>
                <td className="number">{item.quantity ?? "—"}</td>
                <td className="number">{item.unit_price ?? "—"}</td>
                <td className="number">{item.amount ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

export function Issues({ issues }: { issues: string[] }) {
  if (issues.length === 0) return null;
  return (
    <ul className="issues">
      {issues.map((issue) => (
        <li key={issue}>{issue}</li>
      ))}
    </ul>
  );
}
