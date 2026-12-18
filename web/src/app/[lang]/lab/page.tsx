import { Notice, PageHeader, Pagination, RequestList } from "@/components/editorial";
import { queryString } from "@/lib/api";
import { strings } from "@/lib/i18n";
import { publicData } from "@/lib/public-api";
import { param, routeLocale, type LocaleParams, type SearchParams } from "@/lib/routes";
import type { Page, TranslationRequest } from "@/types/api";

export default async function Lab({ params, searchParams }: { params: LocaleParams; searchParams: SearchParams }) {
  const locale = routeLocale((await params).lang);
  const t = strings(locale);
  const query = await searchParams;
  const filters = { page: param(query.page), work: param(query.work) };
  const requests = await publicData<Page<TranslationRequest>>("/translation-requests/" + queryString(filters));
  return <div className="wrap page">
    <PageHeader title={t.lab}>{t.labIntro}</PageHeader>
    {!requests.data ? <Notice error>{t.error}</Notice> :
      !requests.data.results.length ? <Notice>{t.noRequests}</Notice> : <>
        <RequestList requests={requests.data.results} locale={locale} />
        <Pagination data={requests.data} current={filters.page} params={filters} locale={locale} />
      </>}
  </div>;
}
