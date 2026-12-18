"use client";

import Link from "next/link";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { strings, type Locale } from "@/lib/i18n";

export function CatalogKinds({ locale, items, current }: {
  locale: Locale;
  items: { value: string; label: string; href: string }[];
  current?: string;
}) {
  const t = strings(locale);
  const picker = useRef<HTMLDetailsElement>(null);
  const nav = useRef<HTMLElement>(null);
  const row = useRef<HTMLDivElement>(null);
  const [compact, setCompact] = useState(false);
  const home = current === undefined;

  useLayoutEffect(() => {
    const container = nav.current;
    const links = row.current;
    if (!container || !links) return;
    const measure = () => setCompact(links.getBoundingClientRect().width > container.getBoundingClientRect().width);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(container);
    observer.observe(links);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const menu = picker.current;
    if (!menu) return;
    function closeOutside(event: Event) {
      if (menu?.open && !menu.contains(event.target as Node)) menu.open = false;
    }
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("focusin", closeOutside);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("focusin", closeOutside);
    };
  }, [compact]);

  const links = items.map(({ value, label, href }) => <li key={value}>
    <Link href={href} aria-current={current === value ? "page" : undefined}>{label}</Link>
  </li>);

  const publish = <Link className="home-publish" href={`/${locale}/account/works/new`}>
    <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
      <path d="M4 20l4.5-1L21 6.5a2.5 2.5 0 0 0-3.5-3.5L5 15.5z M15 5.5l3.5 3.5 M12 20h8" />
    </svg>
    {t.writeWork}
  </Link>;

  return <nav ref={nav} className={home ? "wrap kind-nav reading-nav" : "kind-nav catalog-types"}
    aria-label={t.browseTypes} data-compact={compact || undefined}>
    <div className="kind-measure">
      <div className="kind-row" ref={row}>
        <ul className="reading-types">{links}</ul>
        {home && publish}
      </div>
    </div>
    {compact && <div className="kind-picker">
      <details ref={picker} onToggle={({ currentTarget }) => {
        if (currentTarget.open) currentTarget.querySelector("ul")?.scrollIntoView({ block: "nearest" });
      }} onKeyDown={event => {
        if (event.key === "Escape" && event.currentTarget.open) {
          event.currentTarget.open = false;
          event.currentTarget.querySelector("summary")?.focus();
        }
      }}>
        <summary>{items.find(item => item.value === current)?.label ?? t.browseTypes}</summary>
        <ul className="reading-types" onClick={() => {
          if (picker.current) picker.current.open = false;
        }}>{links}</ul>
      </details>
      {publish}
    </div>}
  </nav>;
}
