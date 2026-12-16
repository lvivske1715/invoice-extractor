import { useEffect, useRef, useState } from "react";

const REFRESH_MS = 3000;

export function useResource<T>(load: () => Promise<T>, key: string) {
  const loadRef = useRef(load);
  const [reloads, setReloads] = useState(0);
  const [result, setResult] = useState<{ data?: T; error?: Error }>({});

  useEffect(() => {
    loadRef.current = load;
  });

  useEffect(() => {
    let cancelled = false;
    loadRef.current().then(
      (data) => !cancelled && setResult({ data }),
      (error: Error) => !cancelled && setResult({ error }),
    );
    return () => {
      cancelled = true;
    };
  }, [key, reloads]);

  return { ...result, reload: () => setReloads((count) => count + 1) };
}

export function useAutoRefresh(active: boolean, reload: () => void) {
  useEffect(() => {
    if (!active) return;
    const timer = setTimeout(reload, REFRESH_MS);
    return () => clearTimeout(timer);
  });
}
