import { useState } from "react";

import { api } from "../api";
import Loading from "../components/Loading";
import StatusBadge from "../components/StatusBadge";
import { formatDate } from "../format";
import type { ReviewStatus } from "../types";
import { useResource } from "../useResource";

const STATUSES: ReviewStatus[] = ["open", "approved", "rejected", "superseded"];

export default function ReviewQueuePage() {
  const [status, setStatus] = useState<ReviewStatus>("open");
  const items = useResource(() => api.listReviewItems(status), `review-${status}`);

  return (
    <>
      <div className="toolbar">
        <h1>Review queue</h1>
        <select
          aria-label="Status"
          value={status}
          onChange={(event) => setStatus(event.target.value as ReviewStatus)}
        >
          {STATUSES.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
      </div>
      {!items.data ? (
        <Loading error={items.error} />
      ) : items.data.length === 0 ? (
        <p className="muted">Nothing here.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Document</th>
              <th>Reason</th>
              <th>Status</th>
              <th>Created</th>
            </tr>
          </thead>
          <tbody>
            {items.data.map((item) => (
              <tr key={item.id}>
                <td>
                  <a href={`#/review/${item.id}`}>{item.id}</a>
                </td>
                <td>
                  <a href={`#/documents/${item.document_id}`}>#{item.document_id}</a>
                </td>
                <td>
                  <a href={`#/review/${item.id}`}>{item.reason}</a>
                </td>
                <td>
                  <StatusBadge status={item.status} />
                </td>
                <td>{formatDate(item.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
