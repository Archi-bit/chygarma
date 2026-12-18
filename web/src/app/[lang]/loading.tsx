"use client";

import { useParams } from "next/navigation";
import { Notice } from "@/components/editorial";
import { isLocale, strings } from "@/lib/i18n";

export default function Loading() {
  const lang = useParams<{ lang: string }>().lang;
  return <div className="wrap page"><Notice>{strings(isLocale(lang) ? lang : "ky").loading}</Notice></div>;
}
