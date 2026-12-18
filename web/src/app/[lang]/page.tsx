import Link from "next/link";
import { CatalogKinds } from "@/components/catalog-kinds";
import { Notice, RequestList, Section, WorkCards } from "@/components/editorial";
import { publicData } from "@/lib/public-api";
import { strings } from "@/lib/i18n";
import { routeLocale, type LocaleParams } from "@/lib/routes";
import { workKinds, type Page, type PublicUser, type TranslationRequest, type Work } from "@/types/api";

export default async function Home({ params }: { params: LocaleParams }) {
  const locale = routeLocale((await params).lang);
  const t = strings(locale);
  const root = `/${locale}`;
  const [newest, popular, authors, requests] = await Promise.all([
    publicData<Page<Work>>("/works/"),
    publicData<Page<Work>>("/works/?ordering=-likes_count"),
    publicData<Page<PublicUser>>("/users/"),
    publicData<Page<TranslationRequest>>("/translation-requests/"),
  ]);
  const openRequests = requests.data?.results.filter(request => !request.has_translator);
  return <>
    <section className="wrap home-intro" aria-labelledby="home-title">
      <div className="home-intro-copy">
        <h1 id="home-title">{t.homeTitle}</h1>
        <p className="intro-description">{t.homeIntro}</p>
      </div>
      <form className="search-bar" action={root + "/works"} role="search">
        <label className="field"><span className="sr-only">{t.workSearch}</span><input name="search" placeholder={t.workSearch} maxLength={180} /></label>
        <button className="button" type="submit">{t.search}</button>
      </form>
    </section>
    <CatalogKinds locale={locale} items={workKinds.map(kind => ({
      value: kind, label: t[kind], href: `${root}/works?kind=${kind}`,
    }))} />
    <div className="wrap home-main">
      <div className="home-lists">
        <div className="home-primary">
          <Section title={t.newWorks} link={{ href: root + "/works", label: t.allWorks }}>
            {!newest.data ? <Notice error>{t.error}</Notice> : newest.data.results.length ?
              <WorkCards works={newest.data.results.slice(0, 8)} locale={locale} /> : <Notice>{t.nothing}</Notice>}
          </Section>
        </div>
        <aside className="home-sidebar">
          <Section title={t.neededTranslations} link={{ href: root + "/lab", label: t.allRequests }}>
            {!openRequests ? <Notice error>{t.error}</Notice> : openRequests.length ?
              <RequestList requests={openRequests.slice(0, 3)} locale={locale} /> : <Notice>{t.noRequests}</Notice>}
          </Section>
          <Section title={t.popularWorks} link={{ href: root + "/works?ordering=-likes_count", label: t.morePopular }}>
            {!popular.data ? <Notice error>{t.error}</Notice> : popular.data.results.length ?
              <WorkCards works={popular.data.results.slice(0, 5)} locale={locale} compact showZeroLikes /> : <Notice>{t.nothing}</Notice>}
          </Section>
          <Section title={t.authors} link={{ href: root + "/authors", label: t.allAuthors }}>
            {!authors.data ? <Notice error>{t.error}</Notice> : authors.data.results.length ?
              <ul className="home-author-list">{authors.data.results.slice(0, 5).map((author) => <li className="linked-row" key={author.username}>
                <Link className="row-title-link" href={`${root}/authors/${encodeURIComponent(author.username)}`}>{author.display_name || author.username}</Link>
              </li>)}</ul> : <Notice>{t.nothing}</Notice>}
          </Section>
        </aside>
      </div>
    </div>
  </>;
}
