import { Avatar, Missing, Notice, PageHeader, Pagination, Section, WorkCards } from "@/components/editorial";
import { ReportButton } from "@/features/community";
import { queryString } from "@/lib/api";
import { strings } from "@/lib/i18n";
import { publicData } from "@/lib/public-api";
import { param, routeLocale, type SearchParams } from "@/lib/routes";
import type { Page, PublicUser, Work } from "@/types/api";

export default async function Author({ params, searchParams }: {
  params: Promise<{ lang: string; username: string }>; searchParams: SearchParams;
}) {
  const { lang, username } = await params;
  const locale = routeLocale(lang);
  const t = strings(locale);
  const page = param((await searchParams).page);
  const [author, works] = await Promise.all([
    publicData<PublicUser & { verified_translator: boolean }>(`/users/${encodeURIComponent(username)}/`),
    publicData<Page<Work>>("/works/" + queryString({ author__username: username, page })),
  ]);
  if (!author.data) {
    return author.status === 404 ? <Missing locale={locale} /> : <div className="wrap page"><Notice error>{t.error}</Notice></div>;
  }
  return <div className="wrap page">
    <div className="form-row mb-4"><Avatar user={author.data} previewLocale={locale} /><span className="muted">@{author.data.username}</span>
      {author.data.verified_translator && <span className="pill">{t.verifiedTranslator}</span>}
    </div>
    <PageHeader title={author.data.display_name || author.data.username}>{author.data.bio || t.noBio}</PageHeader>
    <div className="w-fit"><ReportButton locale={locale} target={{ kind: "profile", profile: author.data.username }} /></div>
    <Section title={t.catalog}>
      {!works.data ? <Notice error>{t.error}</Notice> : !works.data.results.length ? <Notice>{t.noWorks}</Notice> : <>
        <WorkCards works={works.data.results} locale={locale} />
        <Pagination data={works.data} current={page} params={{}} locale={locale} />
      </>}
    </Section>
  </div>;
}
