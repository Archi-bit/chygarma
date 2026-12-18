import type { Metadata } from "next";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";
import { SiteFooter, SiteHeader } from "@/components/site-shell";
import { SessionProvider } from "@/components/session";
import { isLocale, strings } from "@/lib/i18n";
import "./styles.css";

type LayoutProps = { children: ReactNode; params: Promise<{ lang: string }> };

export async function generateMetadata({ params }: LayoutProps): Promise<Metadata> {
  const { lang } = await params;
  const locale = isLocale(lang) ? lang : "ky";
  return { title: { default: "Chygarma", template: "%s · Chygarma" }, description: strings(locale).slogan };
}

export default async function Layout({ children, params }: LayoutProps) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  return <html lang={lang}>
    <body>
      <SessionProvider>
        <SiteHeader locale={lang} />
        <main id="main">{children}</main>
        <SiteFooter locale={lang} />
      </SessionProvider>
    </body>
  </html>;
}
