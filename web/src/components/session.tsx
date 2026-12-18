"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { ApiError } from "@/lib/api";
import { browserApi } from "@/lib/browser-api";
import type { Account } from "@/types/api";

interface SessionState {
  account: Account | null | undefined;
  unavailable: boolean;
  refresh: () => Promise<Account | null>;
}

const Session = createContext<SessionState | null>(null);

async function fetchAccount(signal?: AbortSignal) {
  try {
    return await browserApi<Account>("/auth/me/", "GET", undefined, signal);
  } catch (error) {
    if (error instanceof ApiError && [401, 403].includes(error.status)) return null;
    throw error;
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<Omit<SessionState, "refresh">>({ account: undefined, unavailable: false });
  const refresh = useCallback(async () => {
    try {
      const account = await fetchAccount();
      setState({ account, unavailable: false });
      return account;
    } catch (error) {
      setState({ account: null, unavailable: true });
      throw error;
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void fetchAccount(controller.signal).then(
      (account) => { if (!controller.signal.aborted) setState({ account, unavailable: false }); },
      () => { if (!controller.signal.aborted) setState({ account: null, unavailable: true }); },
    );
    return () => controller.abort();
  }, []);

  return <Session.Provider value={{ ...state, refresh }}>{children}</Session.Provider>;
}

export function useSession(): SessionState {
  const context = useContext(Session);
  if (!context) throw new Error("Session provider is required");
  return context;
}
