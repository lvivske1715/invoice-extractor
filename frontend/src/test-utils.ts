import { vi } from "vitest";

type Handler = (init?: RequestInit) => unknown;

const routeKey = (input: string, init?: RequestInit) =>
  `${init?.method ?? "GET"} ${input.replace(/^\/api/, "")}`;

export function mockApi(routes: Record<string, Handler>) {
  const fetchMock = vi.fn(async (input: string, init?: RequestInit) => {
    const key = routeKey(input, init);
    const handler = routes[key];
    if (!handler) throw new Error(`unexpected request: ${key}`);
    const result = handler(init);
    const [status, body] =
      result instanceof Array && typeof result[0] === "number"
        ? (result as [number, unknown])
        : [200, result];
    return new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export function requestBody(fetchMock: ReturnType<typeof mockApi>, key: string): unknown {
  const call = fetchMock.mock.calls.find(([input, init]) => routeKey(input, init) === key);
  if (!call) throw new Error(`no request: ${key}`);
  return JSON.parse(String(call[1]?.body));
}
