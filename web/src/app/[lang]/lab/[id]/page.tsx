import Link from "next/link";
import { Missing, Notice, PageHeader } from "@/components/editorial";
import { RequestActions } from "@/features/translation-requests";
import { languageLabel, strings } from "@/lib/i18n";
import { publicData } from "@/lib/public-api";
import { routeLocale } from "@/lib/routes";
import type { TranslationRequest } from "@/types/api";

export default async function Request({ params }: { params: Promise<{ lang: string; id: string }> }) {
  const { lang, id } = await params;
  const locale = routeLocale(lang);
  const t = strings(locale);
  const { data, status } = await publicData<TranslationRequest>(`/translation-requests/${encodeURIComponent(id)}/`);
  if (!data) return status === 404 ? <Missing locale={locale} /> : <div className="wrap page"><Notice error>{t.error}</Notice></div>;
  return <div className="wrap page stack">
    <p className="muted">{t.requestTitle}</p>
    <PageHeader title={data.work_title}>{languageLabel(data.source_language, locale)} → {languageLabel(data.target_language, locale)}</PageHeader>
    <RequestActions locale={locale} request={data} />
    <Link className="text-link w-fit" href={`/${locale}/works/${data.work}`}>{t.lookAtOriginal}</Link>
  </div>;
}
