import Link from "next/link";
import { notFound } from "next/navigation";
import { Avatar, Notice, Pagination, RequestList, Section } from "@/components/editorial";
import { ReportButton, Reviews, WorkReactions } from "@/features/community";
import { CompareTexts } from "@/features/reading";
import { RequestTranslation } from "@/features/translation-requests";
import { queryString } from "@/lib/api";
import { dateLabel, languageLabel, strings } from "@/lib/i18n";
import { publicData, referenceData } from "@/lib/public-api";
import { param, routeLocale, type SearchParams } from "@/lib/routes";
import type { Language, Page, PublishedTranslation, Review, TranslationRequest, Work } from "@/types/api";

export default async function WorkPage({ params, searchParams }: {
  params: Promise<{ lang: string; id: string }>; searchParams: SearchParams;
}) {
  const { lang, id } = await params;
  const locale = routeLocale(lang);
  const t = strings(locale);
  const query = await searchParams;
  const translationId = param(query.translation);
  const compare = param(query.compare) === "1";
  const page = param(query.page);
  const translationsPage = param(query.translations_page);
  const workBase = `/${locale}/works/${id}`;
  const [workResult, translations, requests, reviews, languages, selected] = await Promise.all([
    publicData<Work>(`/works/${encodeURIComponent(id)}/`),
    publicData<Page<PublishedTranslation>>("/translations/public/" + queryString({ work: id, page: translationsPage })),
    publicData<Page<TranslationRequest>>("/translation-requests/" + queryString({ work: id })),
    publicData<Page<Review>>("/reviews/" + queryString({ work: id, page })),
    referenceData<Language>("/languages/"),
    translationId ? publicData<PublishedTranslation>(`/translations/${encodeURIComponent(translationId)}/published/`) : null,
  ]);
  const work = workResult.data;
  if (!work?.current_version) {
    if (workResult.status === 404) notFound();
    return <div className="wrap page"><Notice error>{t.error}</Notice></div>;
  }
  const version = work.current_version;
  const sourceLink = /^https:\/\/(?:ru\.)?wikisource\.org\/wiki\/\S+$/.test(version.description);
  const translation = selected?.data?.work === work.id ? selected.data : null;
  const comparing = Boolean(compare && translation);
  const translationResults = translations.data?.results ?? [];
  const availableTranslations = translation && !translationResults.some((item) => item.id === translation.id)
    ? [...translationResults, translation]
    : translationResults;
  const showLanguagePicker = Boolean(availableTranslations.length || translation);
  const originalLanguage = languageLabel(work.language, locale);
  const authorName = work.author.display_name || work.author.username;
  const authorHref = `/${locale}/authors/${encodeURIComponent(work.author.username)}`;
  const originalHref = workBase + queryString({ translations_page: translationsPage, page });

  function translationHref(item: PublishedTranslation, comparison = false) {
    return workBase + queryString({ translation: item.id, compare: comparison ? "1" : undefined, translations_page: translationsPage, page });
  }

  return <div className="wrap page work-page">
    <div className="reading">
      <header className="work-heading">
        <h1 lang={comparing ? undefined : translation?.target_language ?? work.language}>
          {comparing ? t.compareTitle : translation?.title ?? version.title}
        </h1>
        <div className="work-byline">
          <Avatar user={work.author} />
          <div className="work-byline-details">
            <Link className="work-byline-author text-link" href={authorHref}>{authorName}</Link>
            <p className="work-byline-meta muted">
              {work.first_published_at && <>
                <time dateTime={work.first_published_at}>{sourceLink && t.addedToLibrary + " "}{dateLabel(work.first_published_at, locale)}</time>
                <span aria-hidden="true">·</span>
              </>}
              <span>{originalLanguage}</span>
            </p>
            {translation && <p className="work-byline-translator muted">
              {t.translator} · <Link className="text-link" href={`/${locale}/authors/${encodeURIComponent(translation.translator.username)}`}>
                {translation.translator.display_name || translation.translator.username}
              </Link>
              {translation.verified_translator && <span className="pill ml-2">{t.verifiedTranslator}</span>}
            </p>}
          </div>
        </div>
      </header>
      {showLanguagePicker && <div className="reader-controls">
        <nav className="reader-toolbar" aria-label={t.readingLanguage}>
          {translation
            ? <Link className="reader-language" href={originalHref}>{t.original} · {originalLanguage}</Link>
            : <span className="reader-language" aria-current="page">{t.original} · {originalLanguage}</span>}
          {availableTranslations.map((item) => {
            const label = `${languageLabel(item.target_language, locale)} · №${item.source_number} · @${item.translator.username}`;
            if (translation?.id === item.id) {
              return comparing ? null : <span key={item.id} className="reader-language" aria-current="page">{label}</span>;
            }
            return <Link key={item.id} className="reader-language" href={translationHref(item)}>{label}</Link>;
          })}
          {translation && <Link className="text-link reader-compare" href={translationHref(translation, !comparing)}>
            {comparing ? t.backToTranslation : t.compare}
          </Link>}
        </nav>
        {translations.data && <Pagination data={translations.data} current={translationsPage} pageKey="translations_page" locale={locale}
          params={{ translation: translation?.id, compare: comparing ? "1" : undefined, page }} />}
      </div>}
      {selected && !translation && <Notice error>{selected.status >= 500 ? t.error : t.notFound}</Notice>}
      {translation && <p className="muted work-version-note">
        {t.sourceVersion} №{translation.source_number}{!translation.is_current_source && <> · {t.previousSource}</>}
      </p>}
      {!comparing && <article className="work-content stack" lang={translation?.target_language ?? work.language}>
        {!translation && version.description && !sourceLink && <p className="work-description muted">{version.description}</p>}
        <p className="literary-text">{translation?.text ?? version.text}</p>
        {!translation && sourceLink && <p lang={locale}>
          <a className="text-link" href={version.description}>{t.wikisourceLink} ↗</a>
        </p>}
      </article>}
    </div>
    {translation && comparing && <div className="work-comparison">
      <CompareTexts translation={translation} locale={locale} />
    </div>}
    <div className="reading stack work-after">
      <WorkReactions key={id} locale={locale} id={id} count={work.likes_count} />
      <details className="details-panel work-passport">
        <summary>{t.digitalPassport}</summary>
        <dl className="passport">
          <dt>{t.permanentId}</dt><dd>{work.id}</dd>
          <dt>{t.author}</dt><dd>{authorName}</dd>
          <dt>{t.original}</dt><dd>{originalLanguage}</dd>
          <dt>{sourceLink ? t.addedToLibrary : t.firstPublished}</dt><dd>{work.first_published_at ? dateLabel(work.first_published_at, locale) : "—"}</dd>
          <dt>{t.currentVersion}</dt><dd>№{version.number}</dd>
          <dt>{t.approvedTranslations}</dt><dd>{!translations.data ? t.error : translations.data.count || t.noTranslations}</dd>
        </dl>
      </details>
      <Section title={t.requestTitle} link={requests.data?.results.length ? { href: `/${locale}/lab?work=${id}`, label: t.allRequests } : undefined}>
        <div className="stack">
          {!requests.data ? <Notice error>{t.error}</Notice> : requests.data.results.length ? <RequestList requests={requests.data.results} locale={locale} /> : <Notice>{t.noRequests}</Notice>}
          {languages && <RequestTranslation locale={locale} work={id} original={work.language} languages={languages} />}
        </div>
      </Section>
      <Section title={t.reviews}>
        {!reviews.data ? <Notice error>{t.error}</Notice> : <>
          <Reviews key={id} work={id} reviews={reviews.data.results} locale={locale} />
          <Pagination data={reviews.data} current={page} params={{ translation: translation?.id, compare: comparing ? "1" : undefined, translations_page: translationsPage }} locale={locale} />
        </>}
      </Section>
      <div className="form-row work-reports">
        <ReportButton locale={locale} target={{ kind: "work", work: id }} />
        <ReportButton locale={locale} target={{ kind: "copyright", work: id }} />
      </div>
    </div>
  </div>;
}
