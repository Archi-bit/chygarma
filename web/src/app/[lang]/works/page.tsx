import Link from "next/link";
import { CatalogKinds } from "@/components/catalog-kinds";
import { Notice, PageHeader, Pagination, WorkCards } from "@/components/editorial";
import { queryString } from "@/lib/api";
import { languageLabel, strings } from "@/lib/i18n";
import { publicData, referenceData } from "@/lib/public-api";
import { param, routeLocale, type LocaleParams, type SearchParams } from "@/lib/routes";
import { workKinds, type Genre, type Language, type Page, type Work, type WorkType } from "@/types/api";

export default async function Catalog({ params, searchParams }: { params: LocaleParams; searchParams: SearchParams }) {
  const locale = routeLocale((await params).lang);
  const t = strings(locale);
  const query = await searchParams;
  const catalogPath = `/${locale}/works`;
  const filters = {
    search: param(query.search),
    language: param(query.language),
    genre: param(query.genre),
    kind: param(query.kind),
    ordering: param(query.ordering) ?? "-first_published_at",
    page: param(query.page),
  };
  const activeFilterCount = [
    filters.language, filters.genre, filters.kind, filters.ordering !== "-first_published_at",
  ].filter(Boolean).length;
  const hasQuery = Boolean(filters.search || activeFilterCount || filters.page);
  const [catalog, languages, genres, kinds] = await Promise.all([
    publicData<Page<Work>>("/works/" + queryString(filters)),
    referenceData<Language>("/languages/"),
    referenceData<Genre>("/genres/"),
    publicData<WorkType[]>("/work-types/"),
  ]);
  const kindOptions = [
    { value: "", label: t.any },
    ...(kinds.data?.map(({ value, label }) => ({ value, label: t[value] ?? label }))
      ?? workKinds.map(value => ({ value, label: t[value] }))),
  ];
  const kindHref = (kind: string) => catalogPath + queryString({
    ...filters, kind, page: undefined, ordering: param(query.ordering),
  });
  return <div className="wrap page catalog-page">
    <PageHeader title={t.catalog} />
    <CatalogKinds locale={locale} current={filters.kind ?? ""}
      items={kindOptions.map(item => ({ ...item, href: kindHref(item.value) }))} />
    <form className="catalog-search" action={catalogPath} key={queryString(filters)}>
      <div className="search-bar">
        <label className="field">
          <span className="sr-only">{t.workSearch}</span>
          <input name="search" placeholder={t.workSearch} defaultValue={filters.search} maxLength={180} />
        </label>
        <button type="submit" className="button">{t.search}</button>
      </div>
      <details className="catalog-filters">
        <summary>{t.catalogFilters}{activeFilterCount > 0 && ` · ${activeFilterCount}`}</summary>
        <div className="catalog-filter-fields">
          <div className="field"><label htmlFor="field-language">{t.language}</label><select id="field-language" name="language" defaultValue={filters.language ?? ""}>
            <option value="">{t.any}</option>
            {languages?.map((language) => <option key={language.code} value={language.code}>{languageLabel(language.code, locale, language.name)}</option>)}
          </select></div>
          <div className="field"><label htmlFor="field-genre">{t.genre}</label><select id="field-genre" name="genre" defaultValue={filters.genre ?? ""}>
            <option value="">{t.any}</option>
            {genres?.map((genre) => <option key={genre.slug} value={genre.slug}>{genre.name}</option>)}
          </select></div>
          <div className="field"><label htmlFor="field-kind">{t.type}</label><select id="field-kind" name="kind" defaultValue={filters.kind ?? ""}>
            {kindOptions.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}
          </select></div>
          <div className="field"><label htmlFor="field-ordering">{t.sort}</label><select id="field-ordering" name="ordering" defaultValue={filters.ordering}>
            <option value="-first_published_at">{t.recent}</option>
            <option value="first_published_at">{t.older}</option>
            <option value="-likes_count">{t.byPopularity}</option>
          </select></div>
        </div>
        <button type="submit" className="button button-outline catalog-filter-apply">{t.applyFilters}</button>
      </details>
      {activeFilterCount > 0 && <Link className="text-link catalog-filter-reset" href={catalogPath + queryString({ search: filters.search })}>
        {t.resetFilters}
      </Link>}
    </form>
    {!catalog.data && catalog.status !== 404 ? <Notice error>{t.error}</Notice> :
      !catalog.data?.results.length ? <div className="catalog-empty">
        <Notice>{hasQuery ? t.noMatches : t.nothing}</Notice>
        {hasQuery && <Link className="text-link" href={catalogPath}>{t.allWorks}</Link>}
      </div> : <>
        <WorkCards works={catalog.data.results} locale={locale} />
        <Pagination data={catalog.data} current={filters.page} params={filters} locale={locale} />
      </>}
  </div>;
}
