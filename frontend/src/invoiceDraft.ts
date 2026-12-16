import type { Invoice, LineItem } from "./types";

type Fields<T> = { [K in keyof T]: string };

export type LineDraft = Fields<LineItem>;
export type InvoiceDraft = Fields<Omit<Invoice, "line_items">> & { line_items: LineDraft[] };

export const INVOICE_FIELDS = [
  "invoice_number",
  "invoice_date",
  "due_date",
  "currency",
  "vendor_name",
  "vendor_tax_id",
  "customer_name",
  "customer_tax_id",
  "subtotal",
  "tax_amount",
  "total",
] as const;

export const MONEY_FIELDS = new Set<string>(["subtotal", "tax_amount", "total"]);

export const EMPTY_LINE: LineDraft = { description: "", quantity: "", unit_price: "", amount: "" };

export const EMPTY_INVOICE: Invoice = {
  invoice_number: null,
  invoice_date: null,
  due_date: null,
  currency: null,
  vendor_name: null,
  vendor_tax_id: null,
  customer_name: null,
  customer_tax_id: null,
  line_items: [],
  subtotal: null,
  tax_amount: null,
  total: null,
};

function mapValues<T extends object, R>(
  object: T,
  convert: (value: T[keyof T]) => R,
): { [K in keyof T]: R } {
  return Object.fromEntries(
    Object.entries(object).map(([key, value]) => [key, convert(value)]),
  ) as { [K in keyof T]: R };
}

const toText = (value: unknown) => (value == null ? "" : String(value));
const toValue = (text: string) => text.trim() || null;

export function toDraft(invoice: Invoice): InvoiceDraft {
  const { line_items, ...fields } = invoice;
  return {
    ...mapValues(fields, toText),
    line_items: line_items.map((item) => mapValues(item, toText)),
  };
}

export function fromDraft(draft: InvoiceDraft): Invoice {
  const { line_items, ...fields } = draft;
  return {
    ...mapValues(fields, toValue),
    line_items: line_items.map((item) => mapValues(item, toValue)),
  };
}
