import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { mockApi } from "../test-utils";
import DocumentsPage from "./DocumentsPage";

afterEach(() => vi.unstubAllGlobals());

describe("DocumentsPage", () => {
  it("sends .eml files to the email endpoint and PDFs to documents", async () => {
    const fetchMock = mockApi({
      "GET /documents?limit=100": () => [],
      "POST /emails": () => ({
        message_id: null,
        sender: "billing@vendor.test",
        subject: null,
        documents: [{ id: 1 }],
        skipped: [{ filename: "broken.pdf", reason: "file is not a PDF" }],
      }),
      "POST /documents": () => [400, { detail: "file is not a PDF" }],
    });
    render(<DocumentsPage />);
    expect(await screen.findByText("No documents yet.")).toBeInTheDocument();

    const input = screen.getByLabelText(/Upload/, { selector: "input" });
    await userEvent.upload(input, [
      new File(["raw"], "mail.eml", { type: "message/rfc822" }),
      new File(["pdf"], "scan.pdf", { type: "application/pdf" }),
    ]);

    expect(
      await screen.findByText(
        "mail.eml: 1 document(s) from billing@vendor.test; skipped broken.pdf (file is not a PDF)",
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("scan.pdf: file is not a PDF")).toBeInTheDocument();
    const posts = fetchMock.mock.calls.filter(([, init]) => init?.method === "POST");
    expect(posts.map(([input]) => input)).toEqual(["/api/emails", "/api/documents"]);
  });
});
