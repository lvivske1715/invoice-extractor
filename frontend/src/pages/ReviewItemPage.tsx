import { useState } from "react";

import { api, ApiError } from "../api";
import InvoiceForm from "../components/InvoiceForm";
import InvoiceView, { Issues } from "../components/InvoiceView";
import Loading from "../components/Loading";
import StatusBadge from "../components/StatusBadge";
import { formatDate } from "../format";
import { EMPTY_INVOICE, fromDraft, toDraft, type InvoiceDraft } from "../invoiceDraft";
import type { Invoice, ReviewItemDetail } from "../types";
import { useResource } from "../useResource";

async function loadItem(id: number) {
  const item = await api.getReviewItem(id);
  const [approved] = item.status === "approved" ? await api.listExtractions(item.document_id) : [];
  return { item, approved: approved?.data.invoice };
}

export default function ReviewItemPage({ id }: { id: number }) {
  const resource = useResource(() => loadItem(id), `review-item-${id}`);
  if (!resource.data) return <Loading error={resource.error} />;
  const { item, approved } = resource.data;
  return <ReviewItemView item={item} approved={approved} onResolved={resource.reload} />;
}

interface Props {
  item: ReviewItemDetail;
  approved?: Invoice;
  onResolved: () => void;
}

function ReviewItemView({ item, approved, onResolved }: Props) {
  const original = item.extraction?.data.invoice ?? EMPTY_INVOICE;
  const [draft, setDraft] = useState<InvoiceDraft>(() => toDraft(original));
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ message: string; issues: string[] }>();
  const isOpen = item.status === "open";

  async function resolve(action: "approve" | "reject") {
    setBusy(true);
    setError(undefined);
    try {
      if (action === "approve") {
        const corrected = JSON.stringify(draft) !== JSON.stringify(toDraft(original));
        await api.approve(item.id, corrected ? fromDraft(draft) : null, note || null);
      } else {
        await api.reject(item.id, note || null);
      }
      onResolved();
    } catch (exc) {
      setError({
        message: (exc as Error).message,
        issues: exc instanceof ApiError ? exc.issues : [],
      });
    }
    setBusy(false);
  }

  return (
    <>
      <p>
        <a href="#/review">← Review queue</a>
      </p>
      <div className="toolbar">
        <h1>Review #{item.id}</h1>
        <StatusBadge status={item.status} />
      </div>
      <p className="muted">
        <a href={`#/documents/${item.document.id}`}>{item.document.filename}</a>
        {item.document.sender && ` from ${item.document.sender}`} · {formatDate(item.created_at)}
      </p>
      <p className="notice">{item.reason}</p>

      <div className="columns">
        <section>
          <h2>Document text</h2>
          <pre className="text">{item.document.text ?? "No text"}</pre>
        </section>
        <section>
          <h2>Invoice</h2>
          {isOpen ? (
            <>
              <InvoiceForm draft={draft} onChange={setDraft} />
              <label className="note">
                <span>Note</span>
                <textarea value={note} onChange={(event) => setNote(event.target.value)} />
              </label>
              {error && (
                <div className="error">
                  {error.message}
                  <Issues issues={error.issues} />
                </div>
              )}
              <div className="actions">
                <button className="primary" disabled={busy} onClick={() => resolve("approve")}>
                  Approve
                </button>
                <button className="danger" disabled={busy} onClick={() => resolve("reject")}>
                  Reject
                </button>
              </div>
              <p className="muted">
                If you change any field, the corrected invoice is validated and saved.
              </p>
            </>
          ) : (
            <>
              <p className="muted">
                Resolved {formatDate(item.resolved_at)}
                {item.note && ` · ${item.note}`}
              </p>
              <InvoiceView invoice={approved ?? original} />
            </>
          )}
        </section>
      </div>
    </>
  );
}
