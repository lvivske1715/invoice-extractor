import { label } from "../format";
import {
  EMPTY_LINE,
  INVOICE_FIELDS,
  MONEY_FIELDS,
  type InvoiceDraft,
  type LineDraft,
} from "../invoiceDraft";

const LINE_FIELDS: (keyof LineDraft)[] = ["description", "quantity", "unit_price", "amount"];

interface Props {
  draft: InvoiceDraft;
  onChange: (draft: InvoiceDraft) => void;
}

export default function InvoiceForm({ draft, onChange }: Props) {
  const setLine = (index: number, line: LineDraft) =>
    onChange({ ...draft, line_items: draft.line_items.map((l, i) => (i === index ? line : l)) });

  return (
    <div className="invoice-form">
      <div className="fields">
        {INVOICE_FIELDS.map((name) => (
          <label key={name}>
            <span>{label(name)}</span>
            <input
              type={name.endsWith("_date") ? "date" : "text"}
              inputMode={MONEY_FIELDS.has(name) ? "decimal" : undefined}
              value={draft[name]}
              onChange={(event) => onChange({ ...draft, [name]: event.target.value })}
            />
          </label>
        ))}
      </div>
      <table>
        <thead>
          <tr>
            {LINE_FIELDS.map((field) => (
              <th key={field}>{label(field)}</th>
            ))}
            <th />
          </tr>
        </thead>
        <tbody>
          {draft.line_items.map((line, index) => (
            <tr key={index}>
              {LINE_FIELDS.map((field) => (
                <td key={field}>
                  <input
                    aria-label={`line ${index + 1} ${label(field)}`}
                    inputMode={field === "description" ? undefined : "decimal"}
                    value={line[field]}
                    onChange={(event) => setLine(index, { ...line, [field]: event.target.value })}
                  />
                </td>
              ))}
              <td>
                <button
                  type="button"
                  className="link"
                  onClick={() =>
                    onChange({
                      ...draft,
                      line_items: draft.line_items.filter((_, i) => i !== index),
                    })
                  }
                >
                  Remove
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <button
        type="button"
        onClick={() => onChange({ ...draft, line_items: [...draft.line_items, EMPTY_LINE] })}
      >
        Add line
      </button>
    </div>
  );
}
