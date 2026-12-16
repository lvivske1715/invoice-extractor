export type DocumentStatus =
  "received" | "extracted" | "needs_review" | "approved" | "rejected" | "failed";

export type ReviewStatus = "open" | "approved" | "rejected" | "superseded";

export interface DocumentOut {
  id: number;
  sha256: string;
  source: "upload" | "email";
  filename: string;
  sender: string | null;
  status: DocumentStatus;
  has_text: boolean;
  created_at: string;
}

export interface DocumentDetail extends DocumentOut {
  text: string | null;
}

export interface LineItem {
  description: string | null;
  quantity: string | null;
  unit_price: string | null;
  amount: string | null;
}

export interface Invoice {
  invoice_number: string | null;
  invoice_date: string | null;
  due_date: string | null;
  currency: string | null;
  vendor_name: string | null;
  vendor_tax_id: string | null;
  customer_name: string | null;
  customer_tax_id: string | null;
  line_items: LineItem[];
  subtotal: string | null;
  tax_amount: string | null;
  total: string | null;
}

export interface Extraction {
  id: number;
  document_id: number;
  run_id: number | null;
  is_valid: boolean;
  data: { invoice: Invoice; issues: string[] };
  created_at: string;
}

export interface Run {
  id: number;
  provider: string;
  model: string;
  prompt_version: string;
  status: "started" | "succeeded" | "failed";
  attempts: number;
  input_tokens: number | null;
  output_tokens: number | null;
  latency_ms: number | null;
  error: string | null;
  created_at: string;
}

export interface ReviewItem {
  id: number;
  document_id: number;
  extraction_id: number | null;
  reason: string;
  status: ReviewStatus;
  note: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface ReviewItemDetail extends ReviewItem {
  document: DocumentDetail;
  extraction: Extraction | null;
}

export interface EmailIngestResult {
  message_id: string | null;
  sender: string | null;
  subject: string | null;
  documents: DocumentOut[];
  skipped: { filename: string; reason: string }[];
}
