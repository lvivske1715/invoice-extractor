import { renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useAutoRefresh } from "./useResource";

afterEach(() => vi.useRealTimers());

describe("useAutoRefresh", () => {
  it("reloads only while active", () => {
    vi.useFakeTimers();
    const reload = vi.fn();
    const { rerender } = renderHook(({ active }) => useAutoRefresh(active, reload), {
      initialProps: { active: true },
    });

    vi.advanceTimersByTime(3000);
    expect(reload).toHaveBeenCalledOnce();

    rerender({ active: false });
    vi.advanceTimersByTime(10000);
    expect(reload).toHaveBeenCalledOnce();
  });
});
