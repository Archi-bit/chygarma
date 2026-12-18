"use client";

import { useParams } from "next/navigation";
import { Missing } from "@/components/editorial";
import { isLocale } from "@/lib/i18n";

export default function NotFound() {
  const lang = useParams<{ lang: string }>().lang;
  return <Missing locale={isLocale(lang) ? lang : "ky"} />;
}
