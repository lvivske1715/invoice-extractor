import { useSyncExternalStore } from "react";

export type Route =
  | { page: "documents" }
  | { page: "document"; id: number }
  | { page: "review" }
  | { page: "reviewItem"; id: number };

export function parseRoute(hash: string): Route {
  const [section, id] = hash.replace(/^#\/?/, "").split("/");
  const number = Number(id);
  const hasId = id !== undefined && Number.isInteger(number) && number > 0;
  if (section === "review") return hasId ? { page: "reviewItem", id: number } : { page: "review" };
  if (section === "documents" && hasId) return { page: "document", id: number };
  return { page: "documents" };
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

export function useRoute(): Route {
  return parseRoute(useSyncExternalStore(subscribe, () => window.location.hash));
}
