"use client";

import { useState } from "react";
import { languageLabel, strings, type Locale } from "@/lib/i18n";
import type { PublishedTranslation } from "@/types/api";

export function CompareTexts({ translation, locale }: { translation: PublishedTranslation; locale: Locale }) {
  const t = strings(locale);
  const [side, setSide] = useState<"source" | "translation">("source");
  return <>
    <div className="mobile-split form-row mb-4" role="group" aria-label={t.readingLanguage}>
      <button type="button" className="button button-outline" aria-pressed={side === "source"} aria-controls="comparison-source" onClick={() => setSide("source")}>{t.original}</button>
      <button type="button" className="button button-outline" aria-pressed={side === "translation"} aria-controls="comparison-translation" onClick={() => setSide("translation")}>{t.translation}</button>
    </div>
    <div className="compare-grid">
      <article id="comparison-source" data-shown={side === "source"}>
        <div className="muted mb-2">{t.original} · {languageLabel(translation.source_language, locale)} · №{translation.source_number}</div>
        <h2 lang={translation.source_language}>{translation.source_title}</h2>
        <p className="literary-text" lang={translation.source_language}>{translation.source_text}</p>
      </article>
      <article id="comparison-translation" data-shown={side === "translation"}>
        <div className="muted mb-2">{t.translation} · {languageLabel(translation.target_language, locale)}</div>
        <h2 lang={translation.target_language}>{translation.title}</h2>
        <p className="literary-text" lang={translation.target_language}>{translation.text}</p>
      </article>
    </div>
  </>;
}
