"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Notice, PageHeader, Pagination } from "@/components/editorial";
import { PrivateArea, PrivateStatus, usePrivateData } from "@/components/private";
import { errorMessage, queryString } from "@/lib/api";
import { browserApi } from "@/lib/browser-api";
import { dateLabel, strings, type Locale } from "@/lib/i18n";
import type { Page } from "@/types/api";

const endpoint = "/translation-notifications/";
const readEvent = "translation-notification-read";
const eventLabels = {
  request: "notificationRequest",
  apply: "notificationApply",
  submit: "notificationSubmit",
  cancel: "notificationCancel",
  authorize: "notificationAuthorize",
  reject: "notificationReject",
  request_changes: "notificationChanges",
  revoke: "notificationRevoke",
  approve: "notificationApprove",
} as const;

interface TranslationNotification {
  id: string;
  event: keyof typeof eventLabels;
  work_title: string;
  work: string;
  request: string;
  translation: string | null;
  read: boolean;
  created_at: string;
}

export function NotificationLink({ locale }: { locale: Locale }) {
  const t = strings(locale);
  const { data, reload } = usePrivateData<Page<TranslationNotification>>(endpoint);
  const unread = data?.results.some(item => !item.read);
  useEffect(() => {
    window.addEventListener(readEvent, reload);
    window.addEventListener("focus", reload);
    return () => {
      window.removeEventListener(readEvent, reload);
      window.removeEventListener("focus", reload);
    };
  }, [reload]);

  return <Link href={`/${locale}/account/notifications`} className="relative grid size-9 place-items-center"
    aria-label={unread ? t.unreadNotifications : t.notifications} title={t.notifications}>
    <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      <path d="M18 9a6 6 0 0 0-12 0c0 5-2 6-2 8h16c0-2-2-3-2-8M10 20a2.5 2.5 0 0 0 4 0" />
    </svg>
    {unread && <span className="absolute right-1 top-1 size-2.5 rounded-full border border-white bg-[var(--accent)]" />}
  </Link>;
}

function destination(item: TranslationNotification) {
  if (item.translation) return "/account/translations/" + item.translation;
  return item.event === "approve" ? "/works/" + item.work : "/lab/" + item.request;
}

export function Notifications({ locale, page }: { locale: Locale; page?: string }) {
  const t = strings(locale);
  const { data, error, reload } = usePrivateData<Page<TranslationNotification>>(endpoint + queryString({ page }));
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");

  async function markRead(id: string) {
    setBusy(true);
    setFailure("");
    try {
      await browserApi<TranslationNotification>(endpoint + id + "/read/", "POST");
      reload();
      window.dispatchEvent(new Event(readEvent));
    } catch (cause) {
      setFailure(errorMessage(cause, t));
    } finally {
      setBusy(false);
    }
  }

  return <div className="wrap page">
    <PageHeader title={t.notifications} />
    <PrivateArea locale={locale}>
      {failure && <Notice error>{failure}</Notice>}
      {!data ? <PrivateStatus error={error} locale={locale} /> : !data.results.length ? <Notice>{t.noNotifications}</Notice> : <>
        <div className="list-panel">{data.results.map(item => <article className="list-row" key={item.id}>
          <div className="min-w-0">
            <h3><Link href={`/${locale}${destination(item)}`}>{item.work_title}</Link></h3>
            <p className={item.read ? "muted" : "font-semibold"}>{t[eventLabels[item.event]]}</p>
            <time className="muted text-sm" dateTime={item.created_at}>{dateLabel(item.created_at, locale)}</time>
          </div>
          {!item.read && <button className="button button-outline" type="button" disabled={busy}
            onClick={() => markRead(item.id)}>{t.markRead}</button>}
        </article>)}</div>
        <Pagination data={data} current={page} params={{}} locale={locale} />
      </>}
    </PrivateArea>
  </div>;
}
