"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { browserApi } from "@/lib/browser-api";
import { errorMessage } from "@/lib/api";
import { languageLabel, reviewerLabel, strings, type Locale } from "@/lib/i18n";
import { Notice } from "@/components/editorial";
import { usePrivateData } from "@/components/private";
import { useSession } from "@/components/session";
import type { Language, Translation, TranslationRequest } from "@/types/api";

export function RequestTranslation({ locale, work, original, languages }: {
  locale: Locale; work: string; original: string; languages: Language[];
}) {
  const t = strings(locale);
  const { account } = useSession();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const remaining = languages.filter(({ code }) => code !== original);
  if (!account || !remaining.length) return null;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setFailure("");
    const language = new FormData(event.currentTarget).get("target_language");
    try {
      const request = await browserApi<TranslationRequest>("/translation-requests/", "POST", { work, target_language: language });
      router.push(`/${locale}/lab/${request.id}`);
    } catch (error) {
      setFailure(errorMessage(error, t));
    } finally {
      setBusy(false);
    }
  }

  return <form className="form-panel" onSubmit={submit}>
    <div className="field"><label htmlFor="field-target_language">{t.targetLanguage}</label><select id="field-target_language" name="target_language" required defaultValue="">
      <option value="" disabled>—</option>
      {remaining.map(({ code, name }) => <option key={code} value={code}>{languageLabel(code, locale, name)}</option>)}
    </select></div>
    <button className="button w-fit" type="submit" disabled={busy}>{t.requestTranslation}</button>
    {failure && <Notice error>{failure}</Notice>}
  </form>;
}

export function RequestActions({ locale, request }: { locale: Locale; request: TranslationRequest }) {
  const t = strings(locale);
  const { account } = useSession();
  const pathname = usePathname();
  const router = useRouter();
  const base = `/translation-requests/${request.id}/`;
  const { data, error } = usePrivateData<TranslationRequest>(base);
  const [updated, setUpdated] = useState<{ request: TranslationRequest; username: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const current = account && updated?.username === account.username ? updated.request : data ?? request;

  async function vote(username: string) {
    setBusy(true);
    setFailure("");
    try {
      const reply = await browserApi<TranslationRequest>(base + "vote/", current.voted ? "DELETE" : "PUT");
      setUpdated({ request: reply, username });
    } catch (cause) {
      setFailure(errorMessage(cause, t));
    } finally {
      setBusy(false);
    }
  }

  async function apply() {
    setBusy(true);
    setFailure("");
    try {
      const translation = await browserApi<Translation>(base + "apply/", "POST", {});
      router.push(`/${locale}/account/translations/${translation.id}`);
    } catch (cause) {
      setFailure(errorMessage(cause, t));
    } finally {
      setBusy(false);
    }
  }

  return <div className="stack">
    <p className="muted">{reviewerLabel(current.review_kind, t)}</p>
    {current.has_translator && current.can_apply && !current.my_application_id && <p>{t.independentTranslation}</p>}
    <p className="pill">{t.votes} · {current.vote_count}</p>
    {account ? <div className="form-row">
      <button type="button" className="button button-outline" disabled={busy || (!data && !updated)} onClick={() => vote(account.username)}>
        {current.voted ? t.withdrawVote : t.support}
      </button>
      {current.my_application_id ? <Link className="button" href={`/${locale}/account/translations/${current.my_application_id}`}>
        {t.openMyApplication}
      </Link> : current.can_apply &&
        <button type="button" className="button" disabled={busy || !data} onClick={apply}>{t.apply}</button>}
    </div> : <Link className="text-link w-fit" href={`/${locale}/login?next=${encodeURIComponent(pathname)}`}>{t.loginRequired}</Link>}
    {(failure || error != null) && <Notice error>{failure || t.error}</Notice>}
  </div>;
}
