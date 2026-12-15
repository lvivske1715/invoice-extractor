import { useState } from "react";

import { api } from "../api";
import InvoiceView, { Issues } from "../components/InvoiceView";
import Loading from "../components/Loading";
import StatusBadge from "../components/StatusBadge";
import { formatDate } from "../format";
import { useAutoRefresh, useResource } from "../useResource";

const FINAL_STATUSES = new Set(["approved", "rejected"]);

async function loadDocument(id: number) {
  const [document, extractions, runs, reviews] = await Promise.all([
    api.getDocument(id),
    api.listExtractions(id),
    api.listRuns(id),
    api.listReviewItems("open", id),
  ]);
  return { document, extraction: extractions[0], runs, review: reviews[0] };
}

export default function DocumentPage({ id }: { id: number }) {
  const resource = useResource(() => loadDocument(id), `document-${id}`);
  const [extracting, setExtracting] = useState(false);
  const [error, setError] = useState<string>();
  useAutoRefresh(resource.data?.document.status === "received", resource.reload);

  if (!resource.data) return <Loading error={resource.error} />;
  const { document, extraction, runs, review } = resource.data;
  const canExtract = document.has_text && !FINAL_STATUSES.has(document.status);

  async function extract() {
    setExtracting(true);
    setError(undefined);
    try {
      await api.extract(id);
    } catch (exc) {
      setError((exc as Error).message);
    }
    setExtracting(false);
    resource.reload();
  }

  return (
    <>
      <p>
        <a href="#/documents">← Documents</a>
      </p>
      <div className="toolbar">
        <h1>{document.filename}</h1>
        <StatusBadge status={document.status} />
        <button className="primary" disabled={!canExtract || extracting} onClick={extract}>
          {extracting ? "Extracting…" : extraction ? "Extract again" : "Extract"}
        </button>
      </div>
      <p className="muted">
        #{document.id} · {document.source}
        {document.sender && ` from ${document.sender}`} · {formatDate(document.created_at)}
      </p>
      {!document.has_text && <p className="error">The PDF has no text to extract from.</p>}
      {error && <p className="error">{error}</p>}
      {review && (
        <p className="notice">
          Needs review: {review.reason}. <a href={`#/review/${review.id}`}>Open review</a>
        </p>
      )}

      <h2>Extracted data</h2>
      {extraction ? (
        <>
          <p className="muted">
            {extraction.run_id ? `Run #${extraction.run_id}` : "Corrected by a reviewer"} ·{" "}
            {formatDate(extraction.created_at)}
          </p>
          <Issues issues={extraction.data.issues} />
          <InvoiceView invoice={extraction.data.invoice} />
        </>
      ) : (
        <p className="muted">Not extracted yet.</p>
      )}

      {runs.length > 0 && (
        <>
          <h2>Runs</h2>
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Model</th>
                <th>Status</th>
                <th className="number">Attempts</th>
                <th className="number">Tokens in / out</th>
                <th className="number">Latency</th>
                <th>Error</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => (
                <tr key={run.id}>
                  <td>{run.id}</td>
                  <td>
                    {run.provider} / {run.model}
                  </td>
                  <td>
                    <StatusBadge status={run.status} />
                  </td>
                  <td className="number">{run.attempts}</td>
                  <td className="number">
                    {run.input_tokens ?? "—"} / {run.output_tokens ?? "—"}
                  </td>
                  <td className="number">
                    {run.latency_ms != null ? `${run.latency_ms} ms` : "—"}
                  </td>
                  <td>{run.error ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      {document.text && (
        <details>
          <summary>Document text</summary>
          <pre className="text">{document.text}</pre>
        </details>
      )}
    </>
  );
}
