"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Notice, PageHeader, Pagination } from "@/components/editorial";
import { PrivateArea, PrivateStatus, usePrivateData } from "@/components/private";
import { errorMessage, queryString } from "@/lib/api";
import { browserApi } from "@/lib/browser-api";
import { languageLabel, reviewerLabel, strings, type Locale } from "@/lib/i18n";
import type { Page, Translation, TranslationAction } from "@/types/api";

export type TranslationRole = "translator" | "author";

export function TranslationDesk({ locale, role, page }: { locale: Locale; role: TranslationRole; page?: string }) {
  const t = strings(locale);
  const root = `/${locale}/account/translations`;
  const { data, error } = usePrivateData<Page<Translation>>("/translations/" + queryString({ role, page }));
  return <div className="wrap page">
    <PageHeader title={role === "author" ? t.authorDesk : t.translatorDesk} />
    <PrivateArea locale={locale}><div className="stack">
      <nav className="reader-toolbar">
        <Link className="button button-outline" href={root + "?role=translator"} aria-current={role === "translator" ? "page" : undefined}>{t.translatorDesk}</Link>
        <Link className="button button-outline" href={root + "?role=author"} aria-current={role === "author" ? "page" : undefined}>{t.authorDesk}</Link>
      </nav>
      {!data ? <PrivateStatus locale={locale} error={error} /> : !data.results.length ? <Notice>{t.noApplications}</Notice> :
        <div className="list-panel">{data.results.map((translation) => <article className="list-row" key={translation.id}>
          <div className="stack !gap-1">
            <h3><Link href={root + "/" + translation.id}>{translation.work_title}</Link></h3>
            <span className="muted">{languageLabel(translation.source_language, locale)} → {languageLabel(translation.target_language, locale)}
              {" · "}{translation.translator.display_name || translation.translator.username}</span>
            {translation.verified_translator && <span className="pill">{t.verifiedTranslator}</span>}
          </div>
          <span className="pill">{t[translation.status]}</span>
        </article>)}</div>}
      {data && <Pagination data={data} current={page} params={{ role }} locale={locale} />}
    </div></PrivateArea>
  </div>;
}

export function TranslationWorkspace({ locale, id }: { locale: Locale; id: string }) {
  const { data, error, reload } = usePrivateData<Translation>(`/translations/${id}/`);
  return <div className="wrap page">
    <PrivateArea locale={locale}>
      {data ? <TranslationPanel key={id} initial={data} locale={locale} reload={reload} /> : <PrivateStatus locale={locale} error={error} />}
    </PrivateArea>
  </div>;
}

function TranslationPanel({ initial, locale, reload }: { initial: Translation; locale: Locale; reload: () => void }) {
  const t = strings(locale);
  const [record, setRecord] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [dirty, setDirty] = useState(false);
  const [feedback, setFeedback] = useState<{ error: boolean; label: string } | null>(null);
  const base = `/translations/${record.id}/`;
  const editable = record.allowed_actions.includes("edit");
  const actions = record.allowed_actions.filter((action): action is TranslationAction => action !== "edit");
  const root = `/${locale}/works/${record.work}`;

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setFeedback(null);
    const values = Object.fromEntries(new FormData(event.currentTarget));
    try {
      setRecord(await browserApi<Translation>(base, "PATCH", values));
      setDirty(false);
      setFeedback({ error: false, label: t.saved });
    } catch (error) {
      setFeedback({ error: true, label: errorMessage(error, t) });
    } finally {
      setBusy(false);
    }
  }

  async function transition(action: TranslationAction) {
    const needsRevision = action === "approve" || action === "request_changes";
    setBusy(true);
    setFeedback(null);
    try {
      setRecord(await browserApi<Translation>(base + "transition/", "POST", {
        action,
        note: note.trim(),
        ...(needsRevision ? { expected_updated_at: record.updated_at } : {}),
      }));
      setNote("");
      setFeedback({ error: false, label: t.saved });
    } catch (error) {
      setFeedback({ error: true, label: errorMessage(error, t) });
    } finally {
      setBusy(false);
    }
  }

  return <div className="stack">
    <PageHeader title={record.work_title}>
      {languageLabel(record.source_language, locale)} → {languageLabel(record.target_language, locale)}
      {" · "}{t.sourceVersion} №{record.source_number}
    </PageHeader>
    <div className="form-row">
      <span className="pill">{t[record.status]}</span>
      <span>{t.translator} · {record.translator.display_name || record.translator.username}</span>
      {record.verified_translator && <span className="pill">{t.verifiedTranslator}</span>}
      <span>{t.author} · {record.author.display_name || record.author.username}</span>
    </div>
    <p className="muted">{reviewerLabel(record.review_kind, t)}</p>
    {record.review_note && <Notice>{t.note} · {record.review_note}</Notice>}
    <div className="compare-grid">
      <article lang={record.source_language}>
        <h2>{record.source_title}</h2><p className="literary-text">{record.source_text}</p>
      </article>
      <article>
        {editable ? <form className="form-panel" onSubmit={save}>
          <fieldset className="stack" disabled={busy}>
            <label className="field"><span>{t.fieldTitle}</span><input key={record.title} name="title" defaultValue={record.title} maxLength={200} onChange={() => setDirty(true)} required /></label>
            <label className="field"><span>{t.fieldText}</span><textarea key={record.text} name="text" className="long" defaultValue={record.text} maxLength={100000} onChange={() => setDirty(true)} required /></label>
            <button className="button w-fit" type="submit">{t.save}</button>
          </fieldset>
        </form> : <div lang={record.target_language}>
          <h2>{record.title || t.translationDraft}</h2>{record.text && <p className="literary-text">{record.text}</p>}
        </div>}
      </article>
    </div>
    {actions.includes("request_changes") && <label className="field max-w-xl"><span>{t.note}</span>
      <textarea value={note} maxLength={2000} onChange={(event) => setNote(event.target.value)} />
    </label>}
    <div className="form-row">
      {actions.map((action) => <button key={action} className={`button${["reject", "revoke", "cancel", "request_changes"].includes(action) ? " button-outline" : ""}`}
        type="button" disabled={busy || (action === "submit" && dirty) || (action === "request_changes" && !note.trim())} onClick={() => transition(action)}>
        {action === "cancel" ? t.cancelTranslation : t[action]}
      </button>)}
      {record.has_published_version && record.status !== "cancelled" && <Link className="text-link" href={root + queryString({ translation: record.id })}>{t.publishedTranslation}</Link>}
    </div>
    {feedback && <div className="form-row"><Notice error={feedback.error}>{feedback.label}</Notice>
      {feedback.error && <button className="text-link" type="button" onClick={reload}>{t.retry}</button>}
    </div>}
  </div>;
}
