import { useState, type ChangeEvent } from "react";

import { api } from "../api";
import Loading from "../components/Loading";
import StatusBadge from "../components/StatusBadge";
import { formatDate } from "../format";
import { useAutoRefresh, useResource } from "../useResource";

async function uploadFile(file: File): Promise<string> {
  if (file.name.toLowerCase().endsWith(".eml")) {
    const result = await api.uploadEmail(file);
    const skipped = result.skipped.map((s) => `${s.filename} (${s.reason})`).join(", ");
    return (
      `${file.name}: ${result.documents.length} document(s) from ${result.sender ?? "unknown"}` +
      (skipped ? `; skipped ${skipped}` : "")
    );
  }
  const document = await api.uploadDocument(file);
  return `${file.name}: document #${document.id}`;
}

export default function DocumentsPage() {
  const documents = useResource(api.listDocuments, "documents");
  const waiting = documents.data?.some((document) => document.status === "received") ?? false;
  useAutoRefresh(waiting, documents.reload);
  const [messages, setMessages] = useState<string[]>([]);
  const [uploading, setUploading] = useState(false);

  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const files = [...(event.target.files ?? [])];
    event.target.value = "";
    setUploading(true);
    const results = [];
    for (const file of files) {
      try {
        results.push(await uploadFile(file));
      } catch (error) {
        results.push(`${file.name}: ${(error as Error).message}`);
      }
    }
    setMessages(results);
    setUploading(false);
    documents.reload();
  }

  return (
    <>
      <div className="toolbar">
        <h1>Documents</h1>
        <label className="button primary">
          {uploading ? "Uploading…" : "Upload PDF or .eml"}
          <input
            type="file"
            accept=".pdf,.eml,application/pdf,message/rfc822"
            multiple
            hidden
            disabled={uploading}
            onChange={upload}
          />
        </label>
      </div>
      {messages.length > 0 && (
        <ul className="notice">
          {messages.map((message, index) => (
            <li key={index}>{message}</li>
          ))}
        </ul>
      )}
      {!documents.data ? (
        <Loading error={documents.error} />
      ) : documents.data.length === 0 ? (
        <p className="muted">No documents yet.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>File</th>
              <th>Source</th>
              <th>Sender</th>
              <th>Status</th>
              <th>Received</th>
            </tr>
          </thead>
          <tbody>
            {documents.data.map((document) => (
              <tr key={document.id}>
                <td>{document.id}</td>
                <td>
                  <a href={`#/documents/${document.id}`}>{document.filename}</a>
                </td>
                <td>{document.source}</td>
                <td>{document.sender ?? "—"}</td>
                <td>
                  <StatusBadge status={document.status} />
                </td>
                <td>{formatDate(document.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
