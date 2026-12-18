"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { dateLabel, strings, type Locale } from "@/lib/i18n";
import { errorMessage } from "@/lib/api";
import { browserApi } from "@/lib/browser-api";
import { Notice } from "@/components/editorial";
import { usePrivateData } from "@/components/private";
import { useSession } from "@/components/session";
import type { Review } from "@/types/api";

type ReportTarget =
  | { kind: "work" | "copyright"; work: string }
  | { kind: "profile"; profile: string }
  | { kind: "review"; review: number };

export function ReportButton({ locale, target }: { locale: Locale; target: ReportTarget }) {
  const t = strings(locale);
  const { account } = useSession();
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ error: boolean; label: string } | null>(null);
  if (!account) return null;

  async function report(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const reason = new FormData(form).get("reason");
    setBusy(true);
    setFeedback(null);
    try {
      await browserApi("/reports/", "POST", { ...target, reason });
      form.reset();
      setFeedback({ error: false, label: t.reportSuccess });
    } catch (error) {
      setFeedback({ error: true, label: errorMessage(error, t) });
    } finally {
      setBusy(false);
    }
  }

  return <details className="details-panel">
    <summary>{target.kind === "copyright" ? t.copyright : t.report}</summary>
    <form className="form-panel" onSubmit={report}>
      <label className="field"><span>{t.reportReason}</span><textarea name="reason" maxLength={2000} required /></label>
      <button className="button w-fit" type="submit" disabled={busy}>{t.send}</button>
      {feedback && <Notice error={feedback.error}>{feedback.label}</Notice>}
    </form>
  </details>;
}

export function WorkReactions({ id, count, locale }: { id: string; count: number; locale: Locale }) {
  const t = strings(locale);
  const { account } = useSession();
  const likesPath = `/likes/${id}/`;
  const bookmarksPath = `/bookmarks/${id}/`;
  const likes = usePrivateData<{ liked: boolean; likes_count: number }>(likesPath);
  const bookmark = usePrivateData<{ bookmarked: boolean }>(bookmarksPath);
  const [busy, setBusy] = useState("");
  const [failure, setFailure] = useState("");
  const [lastLike, setLastLike] = useState<{ liked: boolean; likes_count: number; username: string } | null>(null);
  const [lastBookmark, setLastBookmark] = useState<{ bookmarked: boolean; username: string } | null>(null);

  if (!account) return <div className="form-row muted"><span>♡ {count}</span>
    <Link className="text-link" href={`/${locale}/login?next=${encodeURIComponent(`/${locale}/works/${id}`)}`}>{t.loginRequired}</Link>
  </div>;

  const like = lastLike?.username === account.username ? lastLike : likes.data;
  const saved = lastBookmark?.username === account.username ? lastBookmark : bookmark.data;
  async function change(
    control: "like" | "bookmark",
    active: boolean,
    username: string,
  ) {
    setBusy(control);
    setFailure("");
    const method = active ? "DELETE" : "PUT";
    try {
      if (control === "like") {
        const current = await browserApi<{ liked: boolean; likes_count: number }>(likesPath, method);
        setLastLike({ ...current, username });
      } else {
        const current = await browserApi<{ bookmarked: boolean }>(bookmarksPath, method);
        setLastBookmark({ ...current, username });
      }
    } catch (error) {
      setFailure(errorMessage(error, t));
    } finally {
      setBusy("");
    }
  }

  return <div className="stack">
    <div className="form-row">
      <button className="button button-outline" type="button" aria-pressed={like?.liked ?? false}
        disabled={!like || busy === "like"} onClick={() => change("like", !!like?.liked, account.username)}>
        <span aria-hidden className="mr-1">{like?.liked ? "♥" : "♡"}</span>
        {like?.liked ? t.unlike : t.like} · {like?.likes_count ?? count}
      </button>
      <button className="button button-outline" type="button" aria-pressed={saved?.bookmarked ?? false}
        disabled={!saved || busy === "bookmark"} onClick={() => change("bookmark", !!saved?.bookmarked, account.username)}>
        {saved?.bookmarked ? t.removeBookmark : t.saveBookmark}
      </button>
    </div>
    {(failure || likes.error != null || bookmark.error != null) && <Notice error>{failure || t.error}</Notice>}
  </div>;
}

export function Reviews({ work, reviews, locale }: { work: string; reviews: Review[]; locale: Locale }) {
  const t = strings(locale);
  const { account } = useSession();
  const router = useRouter();
  const [editor, setEditor] = useState<{ id: number; action: "reply" | "edit" } | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");

  async function mutate(event: FormEvent<HTMLFormElement>, action: "create" | "reply" | "edit", id?: number) {
    event.preventDefault();
    const form = event.currentTarget;
    const body = new FormData(form).get("body");
    setBusy(true);
    setFailure("");
    try {
      if (action === "edit") await browserApi(`/reviews/${id}/`, "PATCH", { body });
      else await browserApi("/reviews/", "POST", action === "reply" ? { work, body, parent: id } : { work, body });
      form.reset();
      setEditor(null);
      router.refresh();
    } catch (error) {
      setFailure(errorMessage(error, t));
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: number) {
    setBusy(true);
    setFailure("");
    try {
      await browserApi(`/reviews/${id}/`, "DELETE");
      setEditor(null);
      router.refresh();
    } catch (error) {
      setFailure(errorMessage(error, t));
    } finally {
      setBusy(false);
    }
  }

  function reviewForm(action: "create" | "reply" | "edit", review?: Review) {
    const label = action === "reply" ? t.replyText : t.writeReview;
    return <form className="form-panel mt-3" key={`${action}-${review?.id ?? "new"}`} onSubmit={(event) => mutate(event, action, review?.id)}>
      <label className="field"><span>{label}</span><textarea name="body" defaultValue={action === "edit" ? review?.body : ""} required maxLength={5000} /></label>
      <div className="form-row">
        <button className="button" type="submit" disabled={busy}>{action === "edit" ? t.save : t.send}</button>
        {action !== "create" && <button className="text-link" type="button" onClick={() => setEditor(null)}>{t.cancel}</button>}
      </div>
    </form>;
  }

  function reviewItem(review: Review, nested = false) {
    const own = account?.username === review.author.username;
    return <article key={review.id} className={nested ? "review reply" : "review"}>
      <div className="form-row"><Link className="text-link" href={`/${locale}/authors/${encodeURIComponent(review.author.username)}`}>
        {review.author.display_name || review.author.username}
      </Link><time className="muted text-sm" dateTime={review.created_at}>{dateLabel(review.created_at, locale)}</time></div>
      <p className="review-body">{review.body}</p>
      {account && <div className="form-row">
        {!nested && <button className="text-link" type="button" disabled={busy} onClick={() => setEditor({ id: review.id, action: "reply" })}>{t.reply}</button>}
        {own && <>
          <button className="text-link" type="button" disabled={busy} onClick={() => setEditor({ id: review.id, action: "edit" })}>{t.edit}</button>
          <button className="text-link" type="button" disabled={busy} onClick={() => remove(review.id)}>{t.deleteReview}</button>
        </>}
        <ReportButton locale={locale} target={{ kind: "review", review: review.id }} />
      </div>}
      {editor?.id === review.id && reviewForm(editor.action, review)}
      {review.replies?.map((reply) => reviewItem(reply, true))}
    </article>;
  }

  return <div className="stack">
    {failure && <Notice error>{failure}</Notice>}
    {account && reviewForm("create")}
    {!reviews.length ? <Notice>{t.noReviews}</Notice> : <div>{reviews.map((review) => reviewItem(review))}</div>}
  </div>;
}
