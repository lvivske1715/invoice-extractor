import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { EMPTY_INVOICE } from "../invoiceDraft";
import { mockApi, requestBody } from "../test-utils";
import type { ReviewItemDetail } from "../types";
import ReviewItemPage from "./ReviewItemPage";

const INVOICE = { ...EMPTY_INVOICE, invoice_number: "INV-1", subtotal: "100", total: "129" };

const ITEM: ReviewItemDetail = {
  id: 5,
  document_id: 9,
  extraction_id: 3,
  reason: "subtotal + tax_amount != total",
  status: "open",
  note: null,
  created_at: "2026-12-15T10:00:00Z",
  resolved_at: null,
  document: {
    id: 9,
    sha256: "abc",
    source: "email",
    filename: "invoice.pdf",
    sender: "billing@vendor.test",
    status: "needs_review",
    has_text: true,
    created_at: "2026-12-15T10:00:00Z",
    text: "Invoice INV-1 Total 129",
  },
  extraction: {
    id: 3,
    document_id: 9,
    run_id: 1,
    is_valid: false,
    data: { invoice: INVOICE, issues: ["subtotal + tax_amount != total"] },
    created_at: "2026-12-15T10:00:00Z",
  },
};

afterEach(() => vi.unstubAllGlobals());

describe("ReviewItemPage", () => {
  it("approves as is when nothing was changed", async () => {
    const fetchMock = mockApi({
      "GET /review-items/5": () => ITEM,
      "POST /review-items/5/approve": () => ({ ...ITEM, status: "approved" }),
    });
    render(<ReviewItemPage id={5} />);

    await userEvent.type(await screen.findByLabelText("Note"), "looks fine");
    await userEvent.click(screen.getByRole("button", { name: "Approve" }));

    expect(requestBody(fetchMock, "POST /review-items/5/approve")).toEqual({
      invoice: null,
      note: "looks fine",
    });
  });

  it("sends the corrected invoice and shows validation issues", async () => {
    const fetchMock = mockApi({
      "GET /review-items/5": () => ITEM,
      "POST /review-items/5/approve": () => [
        422,
        { detail: { message: "corrected invoice is not valid", issues: ["total is missing"] } },
      ],
    });
    render(<ReviewItemPage id={5} />);

    const total = await screen.findByLabelText("total");
    await userEvent.clear(total);
    await userEvent.click(screen.getByRole("button", { name: "Approve" }));

    expect(requestBody(fetchMock, "POST /review-items/5/approve")).toEqual({
      invoice: { ...INVOICE, total: null },
      note: null,
    });
    expect(await screen.findByText("total is missing")).toBeInTheDocument();
  });

  it("shows the approved data once resolved", async () => {
    mockApi({
      "GET /review-items/5": () => ({ ...ITEM, status: "approved", note: "fixed total" }),
      "GET /documents/9/extractions": () => [
        {
          ...ITEM.extraction,
          id: 4,
          run_id: null,
          data: { invoice: { ...INVOICE, total: "119.00" } },
        },
      ],
    });
    render(<ReviewItemPage id={5} />);

    expect(await screen.findByText(/fixed total/)).toBeInTheDocument();
    expect(screen.getByText("119.00", { selector: "dd" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
  });
});
