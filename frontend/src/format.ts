export function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleString() : "—";
}

export function label(value: string): string {
  return value.replaceAll("_", " ");
}
