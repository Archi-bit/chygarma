"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { Notice } from "./editorial";
import { useSession } from "./session";
import { browserApi } from "@/lib/browser-api";
import { errorMessage } from "@/lib/api";
import { strings, type Locale } from "@/lib/i18n";

export function usePrivateData<T>(path: string | null) {
  const { account } = useSession();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loadedKey, setLoadedKey] = useState("");
  const [generation, setGeneration] = useState(0);
  const key = account && path ? `${account.username}:${path}:${generation}` : "";

  useEffect(() => {
    if (!key || !path) return;
    const controller = new AbortController();
    void browserApi<T>(path, "GET", undefined, controller.signal)
      .then((value) => {
        if (controller.signal.aborted) return;
        setData(value);
        setError(null);
        setLoadedKey(key);
      })
      .catch((cause) => {
        if (controller.signal.aborted) return;
        setData(null);
        setError(cause);
        setLoadedKey(key);
      });
    return () => controller.abort();
  }, [key, path]);

  return {
    data: key && loadedKey === key ? data : null,
    error: key && loadedKey === key ? error : null,
    reload: () => setGeneration((value) => value + 1),
  };
}

export function PrivateArea({ locale, children }: { locale: Locale; children: ReactNode }) {
  const t = strings(locale);
  const { account, unavailable } = useSession();
  const path = usePathname();
  if (account === undefined) return <Notice>{t.loading}</Notice>;
  if (unavailable) return <Notice error>{t.error}</Notice>;
  if (!account) return <div className="stack">
    <Notice>{t.loginRequired}</Notice>
    <Link className="button w-fit" href={`/${locale}/login?next=${encodeURIComponent(path)}`}>{t.login}</Link>
  </div>;
  return children;
}

export function PrivateStatus({ error, locale }: { error: unknown; locale: Locale }) {
  const t = strings(locale);
  return error ? <Notice error>{errorMessage(error, t)}</Notice> : <Notice>{t.loading}</Notice>;
}
