import { afterEach, describe, expect, it, vi } from "vitest";

import { api, ApiError, errorMessage } from "./api";
import { mockApi } from "./test-utils";

afterEach(() => vi.unstubAllGlobals());

describe("errorMessage", () => {
  it("reads FastAPI error details", () => {
    expect(errorMessage("document not found", 404)).toBe("document not found");
    expect(errorMessage([{ msg: "field required" }, { msg: "bad date" }], 422)).toBe(
      "field required; bad date",
    );
    expect(errorMessage({ message: "corrected invoice is not valid", issues: [] }, 422)).toBe(
      "corrected invoice is not valid",
    );
    expect(errorMessage(undefined, 502)).toBe("request failed with HTTP 502");
  });
});

describe("api", () => {
  it("throws ApiError with the validation issues", async () => {
    mockApi({
      "POST /review-items/1/approve": () => [
        422,
        { detail: { message: "corrected invoice is not valid", issues: ["total is missing"] } },
      ],
    });

    const error = await api.approve(1, null, null).catch((exc: unknown) => exc);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(422);
    expect((error as ApiError).issues).toEqual(["total is missing"]);
  });

  it("filters review items by document", async () => {
    const fetchMock = mockApi({
      "GET /review-items?status=open&limit=100&document_id=7": () => [],
    });

    await api.listReviewItems("open", 7);

    expect(fetchMock).toHaveBeenCalledOnce();
  });
});
