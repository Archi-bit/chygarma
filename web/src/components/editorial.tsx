import Image from "next/image";
import Link from "next/link";
import type { ReactNode } from "react";
import { AvatarViewer } from "./avatar-viewer";
import { dateLabel, languageLabel, strings, type Locale } from "@/lib/i18n";
import { queryString } from "@/lib/api";
import type { Page, PublicUser, TranslationRequest, Work } from "@/types/api";

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return <header className="page-heading"><h1>{title}</h1>{children && <p>{children}</p>}</header>;
}

export function Section({ title, link, children }: { title: string; link?: { href: string; label: string }; children: ReactNode }) {
  return <section className="editorial-section">
    <div className="section-heading"><h2>{title}</h2>
      {link && <Link className="text-link" href={link.href}>{link.label} <span aria-hidden>→</span></Link>}
    </div>
    {children}
  </section>;
}

export function Notice({ children, error = false }: { children: ReactNode; error?: boolean }) {
  return <p className={`notice${error ? " danger" : ""}`} role={error ? "alert" : "status"}>{children}</p>;
}

export function Missing({ locale }: { locale: Locale }) {
  const t = strings(locale);
  return <div className="wrap page"><PageHeader title={t.notFound}>{t.notFoundText}</PageHeader>
    <Link className="button" href={`/${locale}/works`}>{t.catalog}</Link>
  </div>;
}

export function WorkCards({ works, locale, compact = false, showZeroLikes = false }: {
  works: Work[]; locale: Locale; compact?: boolean; showZeroLikes?: boolean;
}) {
  const t = strings(locale);
  return <ul className={compact ? "work-list work-list-compact" : "work-list"}>
    {works.map((work) => {
      if (!work.current_version) return null;
      const version = work.current_version;
      return <li className="work-row linked-row" key={work.id}>
        <div className="work-row-main">
          <h3><Link className="row-title-link" href={`/${locale}/works/${work.id}`} lang={work.language}>{version.title}</Link></h3>
          <Link className="work-author" href={`/${locale}/authors/${encodeURIComponent(work.author.username)}`}>
            {work.author.display_name || work.author.username}
          </Link>
          {!compact && t[work.kind] && <span className="work-kind"> · {t[work.kind]}</span>}
        </div>
        <div className="work-meta">
          {!compact && <span>{languageLabel(work.language, locale)}</span>}
          {!compact && work.first_published_at && <time dateTime={work.first_published_at}>{dateLabel(work.first_published_at, locale)}</time>}
          {(showZeroLikes || work.likes_count > 0) && <span title={t.like}><span aria-hidden>♡ </span><span className="sr-only">{t.like} </span>{work.likes_count}</span>}
        </div>
      </li>;
    })}
  </ul>;
}

export function Avatar({ user, previewLocale }: {
  user: Pick<PublicUser, "avatar" | "display_name" | "username">; previewLocale?: Locale;
}) {
  let source: string | null = null;
  if (user.avatar) {
    try {
      const pathname = new URL(user.avatar, "http://localhost").pathname;
      if (/^\/api\/v1\/users\/[^/]+\/avatar\/$/.test(pathname)) source = pathname;
    } catch {
      source = null;
    }
  }
  const name = user.display_name || user.username;
  const icon = <span className="avatar" aria-hidden>
    {source ? <Image src={source} width={56} height={56} alt="" unoptimized /> : name.trim().charAt(0).toUpperCase()}
  </span>;
  if (!source || !previewLocale) return icon;
  return <AvatarViewer source={source} name={name} locale={previewLocale}>{icon}</AvatarViewer>;
}

export function AuthorCards({ authors, locale }: { authors: PublicUser[]; locale: Locale }) {
  return <div className="author-grid">{authors.map((author) => <article className="author-card linked-row" key={author.username}>
    <Avatar user={author} /><div>
      <h3><Link className="row-title-link" href={`/${locale}/authors/${encodeURIComponent(author.username)}`}>{author.display_name || author.username}</Link></h3>
      <span className="muted">@{author.username}</span>
    </div>
  </article>)}</div>;
}

export function RequestList({ requests, locale }: { requests: TranslationRequest[]; locale: Locale }) {
  const t = strings(locale);
  return <div className="list-panel">{requests.map((request) => <article className="list-row linked-row" key={request.id}>
    <div>
      <h3><Link className="row-title-link" href={`/${locale}/lab/${request.id}`} lang={request.source_language}>{request.work_title}</Link></h3>
      <div className="muted">{languageLabel(request.source_language, locale)} → {languageLabel(request.target_language, locale)}</div>
      <div className="muted">{request.has_translator ? t.independentTranslation : t.acceptingApplications}</div>
    </div>
    <span className="pill">{t.votes} · {request.vote_count}</span>
  </article>)}</div>;
}

function pageNumbers(current: number, last: number) {
  if (last <= 5) return Array.from({ length: last }, (_, index) => index + 1);
  if (current <= 4) return [1, 2, 3, 4, 5, "…", last];
  if (current >= last - 3) return [1, "…", last - 4, last - 3, last - 2, last - 1, last];
  return [1, "…", current - 1, current, current + 1, "…", last];
}

export function Pagination({ data, current, params, locale, pageKey = "page" }: {
  data: Page<unknown>;
  current?: string;
  params: Record<string, string | undefined>;
  locale: Locale;
  pageKey?: string;
}) {
  if (!data.results.length || (!data.previous && !data.next)) return null;
  const t = strings(locale);
  // DRF accepts page=last and omits the page parameter in links to page one.
  const number = data.previous
    ? Number(current) || Number(new URL(data.previous).searchParams.get("page") ?? 1) + 1
    : 1;
  const last = data.next ? Math.ceil(data.count / data.results.length) : number;
  return <nav className="pagination" aria-label={pageKey === "translations_page" ? t.translationNav : t.page}>
    {pageNumbers(number, last).map((page, index) => {
      if (typeof page === "string") return <span key={`gap-${index}`} aria-hidden="true">{page}</span>;
      if (page === number) return <span key={page} className="button" aria-current="page">{page}</span>;
      return <Link key={page} className="button button-outline" aria-label={`${t.page} ${page}`}
        href={queryString({ ...params, [pageKey]: String(page) })}>{page}</Link>;
    })}
  </nav>;
}
