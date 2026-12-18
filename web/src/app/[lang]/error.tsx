"use client";

import { useParams } from "next/navigation";
import { Notice } from "@/components/editorial";
import { isLocale, strings } from "@/lib/i18n";

export default function ErrorPage({ reset }: { reset: () => void }) {
  const lang = useParams<{ lang: string }>().lang;
  const t = strings(isLocale(lang) ? lang : "ky");
  return <section className="wrap page stack">
    <Notice error>{t.error}</Notice>
    <button className="button w-fit" onClick={reset}>{t.retry}</button>
  </section>;
}
