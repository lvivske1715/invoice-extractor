export default function Loading({ error }: { error?: Error }) {
  return error ? <p className="error">{error.message}</p> : <p className="muted">Loading…</p>;
}
