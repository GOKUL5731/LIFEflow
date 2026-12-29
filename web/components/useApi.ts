"use client";

import { useEffect, useState } from "react";
import type { ApiState } from "@/lib/api";

export function useApi<T>(loader: () => Promise<T>, deps: unknown[] = []): ApiState<T> & { reload: () => void } {
  const [state, setState] = useState<ApiState<T>>({ loading: true });
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setState({ loading: true });
    loader()
      .then((data) => {
        if (!cancelled) setState({ loading: false, data });
      })
      .catch((error: Error) => {
        if (!cancelled) setState({ loading: false, error: error.message });
      });
    return () => {
      cancelled = true;
    };
  }, [tick, ...deps]);

  return { ...state, reload: () => setTick((value) => value + 1) };
}

