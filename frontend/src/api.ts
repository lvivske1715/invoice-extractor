import type {
  DocumentDetail,
  DocumentOut,
  EmailIngestResult,
  Extraction,
  Invoice,
  ReviewItem,
  ReviewItemDetail,
  ReviewStatus,
  Run,
} from "./types";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;

  constructor(status: number, message: string, detail: unknown) {
    super(message);
    this.status = status;
    this.detail = detail;
  }

  get issues(): string[] {
    const detail = this.detail as { issues?: unknown } | null;
    return Array.isArray(detail?.issues) ? detail.issues.map(String) : [];
  }
}

export function errorMessage(detail: unknown, status: number): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((error: { msg?: string }) => error.msg ?? String(error)).join("; ");
  }
  if (detail && typeof detail === "object" && "message" in detail) return String(detail.message);
  return `request failed with HTTP ${status}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init);
  const isJson = response.headers.get("content-type")?.includes("application/json");
  const body = isJson ? await response.json() : null;
  if (!response.ok) {
    const detail = body?.detail;
    throw new ApiError(response.status, errorMessage(detail, response.status), detail);
  }
  return body as T;
}

function postJson<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

function postFile<T>(path: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  return request<T>(path, { method: "POST", body: form });
}

export const api = {
  listDocuments: () => request<DocumentOut[]>("/documents?limit=100"),
  getDocument: (id: number) => request<DocumentDetail>(`/documents/${id}`),
  uploadDocument: (file: File) => postFile<DocumentOut>("/documents", file),
  uploadEmail: (file: File) => postFile<EmailIngestResult>("/emails", file),
  extract: (id: number) => request<Extraction>(`/documents/${id}/extract`, { method: "POST" }),
  listExtractions: (id: number) => request<Extraction[]>(`/documents/${id}/extractions`),
  listRuns: (id: number) => request<Run[]>(`/documents/${id}/runs`),
  listReviewItems: (status: ReviewStatus, documentId?: number) => {
    const params = new URLSearchParams({ status, limit: "100" });
    if (documentId !== undefined) params.set("document_id", String(documentId));
    return request<ReviewItem[]>(`/review-items?${params}`);
  },
  getReviewItem: (id: number) => request<ReviewItemDetail>(`/review-items/${id}`),
  approve: (id: number, invoice: Invoice | null, note: string | null) =>
    postJson<ReviewItem>(`/review-items/${id}/approve`, { invoice, note }),
  reject: (id: number, note: string | null) =>
    postJson<ReviewItem>(`/review-items/${id}/reject`, { note }),
};
