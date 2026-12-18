import { AuthorCards, Notice, PageHeader, Pagination } from "@/components/editorial";
import { queryString } from "@/lib/api";
import { strings } from "@/lib/i18n";
import { publicData } from "@/lib/public-api";
import { param, routeLocale, type LocaleParams, type SearchParams } from "@/lib/routes";
import type { Page, PublicUser } from "@/types/api";

export default async function Authors({ params, searchParams }: { params: LocaleParams; searchParams: SearchParams }) {
  const locale = routeLocale((await params).lang);
  const t = strings(locale);
  const query = await searchParams;
  const filters = { search: param(query.search), page: param(query.page) };
  const authors = await publicData<Page<PublicUser>>("/users/" + queryString(filters));
  return <div className="wrap page stack">
    <PageHeader title={t.authors}>{t.authorsIntro}</PageHeader>
    <form className="search-bar" action={`/${locale}/authors`}>
      <label className="field"><span>{t.authorSearch}</span><input name="search" defaultValue={filters.search} maxLength={180} /></label>
      <button type="submit" className="button">{t.search}</button>
    </form>
    {!authors.data ? <Notice error>{authors.status === 404 ? t.noMatches : t.error}</Notice> :
      !authors.data.results.length ? <Notice>{t.noMatches}</Notice> : <>
        <AuthorCards authors={authors.data.results} locale={locale} />
        <Pagination data={authors.data} current={filters.page} params={filters} locale={locale} />
      </>}
  </div>;
}
