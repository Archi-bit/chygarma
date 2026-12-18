"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { errorMessage, queryString } from "@/lib/api";
import { browserApi } from "@/lib/browser-api";
import { languageLabel, strings, type Locale } from "@/lib/i18n";
import { Notice, PageHeader, Pagination, WorkCards } from "@/components/editorial";
import { PrivateArea, PrivateStatus, usePrivateData } from "@/components/private";
import type { Genre, Language, Page, Work, WorkDraft, WorkType } from "@/types/api";

export function OwnerWorks({ locale, page, bookmarks = false }: { locale: Locale; page?: string; bookmarks?: boolean }) {
  const t = strings(locale);
  const root = `/${locale}/account/works`;
  const [busy, setBusy] = useState("");
  const [failure, setFailure] = useState("");
  const { data, error, reload } = usePrivateData<Page<Work>>((bookmarks ? "/bookmarks/" : "/works/mine/") + queryString({ page }));
  const router = useRouter();
  async function action(work: Work, verb: "archive" | "new-draft") {
    setBusy(work.id);
    setFailure("");
    try {
      await browserApi(`/works/${work.id}/${verb}/`, "POST");
      if (verb === "new-draft") router.push(root + "/" + work.id);
      else reload();
      router.refresh();
    } catch (cause) {
      setFailure(errorMessage(cause, t));
    } finally {
      setBusy("");
    }
  }

  return <div className="wrap page">
    <PageHeader title={bookmarks ? t.bookmarks : t.mine} />
    <PrivateArea locale={locale}><div className="stack">
      {!bookmarks && <Link className="button w-fit" href={root + "/new"}>{t.newDraft}</Link>}
      {failure && <Notice error>{failure}</Notice>}
      {!data ? <PrivateStatus locale={locale} error={error} /> : !data.results.length ? <Notice>{t.nothing}</Notice> :
        bookmarks ? <WorkCards works={data.results} locale={locale} /> : <div className="list-panel">
          {data.results.map((work) => <article key={work.id} className="list-row">
            <div className="stack !gap-1">
              <h3>{work.current_version?.title ?? work.draft_title ?? t.draft}</h3>
              <span className="muted">{t[work.status]} · {languageLabel(work.language, locale)}</span>
            </div>
            <div className="form-row">
              {work.status === "published" && <Link className="text-link" href={`/${locale}/works/${work.id}`}>{t.lookAtOriginal}</Link>}
              {work.status !== "hidden" && (work.draft_title !== null && work.draft_title !== undefined
                ? <Link className="button button-outline" href={root + "/" + work.id}>{t.editDraft}</Link>
                : <button type="button" className="button button-outline" disabled={!!busy} onClick={() => action(work, "new-draft")}>{t.newRevision}</button>)}
              {work.status === "published" && <button type="button" className="text-link" disabled={!!busy} onClick={() => action(work, "archive")}>{t.archive}</button>}
            </div>
          </article>)}
        </div>}
      {data && <Pagination data={data} current={page} params={{}} locale={locale} />}
    </div></PrivateArea>
  </div>;
}

type DraftFields = Pick<WorkDraft, "title" | "description" | "text">;

export function WorkEditor({ locale, id, languages = [], genres = [], kinds = [], unavailable = false }: {
  locale: Locale; id?: string; languages?: Language[]; genres?: Genre[]; kinds?: WorkType[]; unavailable?: boolean;
}) {
  const t = strings(locale);
  const { data, error } = usePrivateData<WorkDraft>(id ? `/works/${id}/draft/` : null);
  return <div className="wrap page"><PageHeader title={id ? t.editDraft : t.newDraft} />
    <PrivateArea locale={locale}>
      {unavailable ? <Notice error>{t.error}</Notice> : id && !data ? <PrivateStatus locale={locale} error={error} /> :
        <EditorForm key={id ?? "new"} locale={locale} id={id} initial={data} languages={languages} genres={genres} kinds={kinds} />}
    </PrivateArea>
  </div>;
}

function EditorForm({ locale, id, initial, languages, genres, kinds }: {
  locale: Locale; id?: string; initial: WorkDraft | null; languages: Language[]; genres: Genre[]; kinds: WorkType[];
}) {
  const t = strings(locale);
  const router = useRouter();
  const [draft, setDraft] = useState(initial);
  const [fields, setFields] = useState<DraftFields>({ title: initial?.title ?? "", description: initial?.description ?? "", text: initial?.text ?? "" });
  const [preview, setPreview] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ error: boolean; label: string } | null>(null);
  const update = (key: keyof DraftFields, value: string) => setFields((current) => ({ ...current, [key]: value }));

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const control = (event.nativeEvent as SubmitEvent).submitter;
    const shouldPublish = control instanceof HTMLButtonElement && control.value === "publish";
    const formValues = Object.fromEntries(new FormData(event.currentTarget));
    const metadata = draft?.metadata_editable ? { language: formValues.language, genre: formValues.genre, kind: formValues.kind } : {};
    setBusy(true);
    setNotice(null);
    try {
      if (!id) {
        const work = await browserApi<Work>("/works/mine/", "POST", formValues);
        router.replace(`/${locale}/account/works/${work.id}`);
        return;
      }

      let saved = draft;
      if (draft && Object.entries({ ...fields, ...metadata }).some(([key, value]) => draft[key as keyof WorkDraft] !== value)) {
        saved = await browserApi<WorkDraft>(`/works/${id}/draft/`, "PATCH", { ...fields, ...metadata, revision: draft.revision });
        setDraft(saved);
        setFields({ title: saved.title, description: saved.description, text: saved.text });
      }
      if (saved && shouldPublish) {
        await browserApi<Work>(`/works/${id}/publish/`, "POST", { revision: saved.revision });
        router.replace(`/${locale}/works/${id}`);
        router.refresh();
      } else {
        setNotice({ error: false, label: t.draftSaved });
      }
    } catch (error) {
      setNotice({ error: true, label: errorMessage(error, t) });
    } finally {
      setBusy(false);
    }
  }

  return <div className="stack"><form className="form-panel" onSubmit={save}>
    <fieldset className="stack" disabled={busy}>
      <label className="field"><span>{t.fieldTitle}</span><input name="title" required maxLength={180} value={fields.title} onChange={(event) => update("title", event.target.value)} /></label>
      {(!id || draft?.metadata_editable) && <div className="filters">
        <div className="field"><label htmlFor="field-language">{t.language}</label><select id="field-language" name="language" required defaultValue={draft?.language ?? ""}>
          <option value="" disabled>—</option>
          {languages.map(({ code, name }) => <option key={code} value={code}>{languageLabel(code, locale, name)}</option>)}
        </select></div>
        <div className="field"><label htmlFor="field-genre">{t.genre}</label><select id="field-genre" name="genre" required defaultValue={draft?.genre ?? ""}>
          <option value="" disabled>—</option>
          {genres.map((item) => <option key={item.slug} value={item.slug}>{item.name}</option>)}
        </select></div>
        <div className="field"><label htmlFor="field-kind">{t.type}</label><select id="field-kind" name="kind" required defaultValue={draft?.kind ?? ""}>
          <option value="" disabled>—</option>
          {kinds.map((item) => <option key={item.value} value={item.value}>{t[item.value] ?? item.label}</option>)}
        </select></div>
      </div>}
      <label className="field"><span>{t.fieldDescription}</span><textarea name="description" maxLength={1500} value={fields.description} onChange={(event) => update("description", event.target.value)} /></label>
      <label className="field"><span>{t.fieldText}</span><textarea className="long" name="text" maxLength={100000} value={fields.text} onChange={(event) => update("text", event.target.value)} /></label>
      <div className="form-row">
        <button className="button" type="submit" value="save">{t.save}</button>
        <button className="button button-outline" type="button" aria-pressed={preview} onClick={() => setPreview(!preview)}>{t.preview}</button>
        {id && <button className="button button-outline" type="submit" value="publish" disabled={!fields.text.trim()}>{t.publish}</button>}
      </div>
    </fieldset>
  </form>
  {notice && <Notice error={notice.error}>{notice.label}</Notice>}
  {preview && <section className="details-panel stack" aria-label={t.preview}>
    <h2>{fields.title || t.draft}</h2><p className="muted">{fields.description}</p><p className="literary-text">{fields.text}</p>
  </section>}
  </div>;
}
