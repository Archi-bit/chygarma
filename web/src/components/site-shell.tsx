"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useSession } from "./session";
import { NotificationLink } from "@/features/notifications";
import { browserApi } from "@/lib/browser-api";
import { strings, type Locale } from "@/lib/i18n";

export function SiteHeader({ locale }: { locale: Locale }) {
  const t = strings(locale);
  const pathname = usePathname();
  const router = useRouter();
  const { account, refresh } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const root = `/${locale}`;
  const nav = [
    ["/works", t.catalog],
    ["/authors", t.authors],
    ["/lab", t.translationNav],
  ];
  async function logout() {
    setBusy(true);
    setError(false);
    try {
      await browserApi("/auth/logout/", "POST");
      await refresh();
      router.push(root);
      router.refresh();
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }

  return <header className="site-header">
    <a className="skip" href="#main">{t.skip}</a>
    <div className="site-header-inner wrap">
      <Link className="brand" href={root} aria-current={pathname === root ? "page" : undefined}>
        <span className="brand-mark" aria-hidden>✦</span>{t.brand}
      </Link>
      <nav className="site-nav" aria-label={t.slogan}>
        {nav.map(([path, label]) => {
          const active = pathname === root + path || pathname.startsWith(root + path + "/");
          return <Link key={path} href={root + path} aria-current={active ? "page" : undefined}>{label}</Link>;
        })}
      </nav>
      <div className="header-tools">
        <Suspense fallback={<LanguageLinks locale={locale} pathname={pathname} />}>
          <LanguageSwitch locale={locale} pathname={pathname} />
        </Suspense>
        {account ? <>
          <NotificationLink key={pathname} locale={locale} />
          <Link className="header-action" href={root + "/account"}>{t.cabinet}</Link>
          <button className="text-link" type="button" onClick={logout} disabled={busy}>{t.logout}</button>
        </> : <Link className="header-action" href={root + "/login"}>{t.login}</Link>}
      </div>
      {error && <p className="notice danger" role="alert">{t.error}</p>}
    </div>
  </header>;
}

function LanguageSwitch({ locale, pathname }: { locale: Locale; pathname: string }) {
  const query = useSearchParams().toString();
  return <LanguageLinks locale={locale} pathname={pathname} suffix={query ? `?${query}` : ""} />;
}

function LanguageLinks({ locale, pathname, suffix = "" }: { locale: Locale; pathname: string; suffix?: string }) {
  return <div className="languages" aria-label={strings(locale).languageSwitch}>
    {(["ky", "ru"] as const).map((lang) => <Link
      key={lang}
      href={pathname.replace(/^\/(ky|ru)(?=\/|$)/, `/${lang}`) + suffix}
      lang={lang}
      aria-current={lang === locale ? "true" : undefined}
    >{lang === "ky" ? "КЫР" : "РУС"}</Link>)}
  </div>;
}

export function SiteFooter({ locale }: { locale: Locale }) {
  const t = strings(locale);
  return <footer className="site-footer"><div className="wrap flex flex-wrap items-center justify-between gap-4">
    <Link className="brand" href={`/${locale}`}><span className="brand-mark" aria-hidden>✦</span>{t.brand}</Link>
    <Link className="text-link" href={`/${locale}/about`}>{t.about}</Link>
  </div></footer>;
}
