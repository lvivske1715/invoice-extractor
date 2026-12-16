import { describe, expect, it } from "vitest";

import { EMPTY_INVOICE, fromDraft, toDraft } from "./invoiceDraft";

const INVOICE = {
  ...EMPTY_INVOICE,
  invoice_number: "INV-1",
  currency: "EUR",
  total: "119.00",
  line_items: [{ description: "Work", quantity: "1", unit_price: null, amount: "100" }],
};

describe("invoice draft", () => {
  it("turns nulls into empty strings and back", () => {
    const draft = toDraft(INVOICE);

    expect(draft.vendor_name).toBe("");
    expect(draft.line_items[0]?.unit_price).toBe("");
    expect(fromDraft(draft)).toEqual(INVOICE);
  });

  it("trims values and treats blank fields as missing", () => {
    const draft = { ...toDraft(INVOICE), vendor_name: "  Acme  ", total: "   " };

    expect(fromDraft(draft)).toMatchObject({ vendor_name: "Acme", total: null });
  });
});
