import { describe, expect, it } from "vitest";

import { parseRoute } from "./router";

describe("parseRoute", () => {
  it.each([
    ["", { page: "documents" }],
    ["#/documents", { page: "documents" }],
    ["#/documents/12", { page: "document", id: 12 }],
    ["#/documents/abc", { page: "documents" }],
    ["#/review", { page: "review" }],
    ["#/review/3", { page: "reviewItem", id: 3 }],
    ["#/review/0", { page: "review" }],
    ["#/unknown", { page: "documents" }],
  ])("%s", (hash, route) => {
    expect(parseRoute(hash)).toEqual(route);
  });
});
