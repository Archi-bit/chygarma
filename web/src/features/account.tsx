"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { ApiError, errorMessage } from "@/lib/api";
import { browserApi } from "@/lib/browser-api";
import { strings, type Locale } from "@/lib/i18n";
import { Avatar, Notice, PageHeader } from "@/components/editorial";
import { PrivateArea } from "@/components/private";
import { useSession } from "@/components/session";
import type { Account } from "@/types/api";

export function AuthForm({ locale, register = false, next }: { locale: Locale; register?: boolean; next?: string }) {
  const t = strings(locale);
  const root = `/${locale}`;
  const router = useRouter();
  const { refresh } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    try {
      await browserApi<Account>(register ? "/auth/register/" : "/auth/login/", "POST", fields);
      await refresh();
      const destination = next && /^\/(ru|ky)\//.test(next) && !next.includes("\\")
        ? next.replace(/^\/(ru|ky)/, root)
        : root + "/account";
      router.replace(destination);
      router.refresh();
    } catch (cause) {
      setError(cause instanceof ApiError && [400, 401, 403].includes(cause.status)
        ? register ? t.duplicateAccount : t.invalidLogin
        : errorMessage(cause, t));
    } finally {
      setBusy(false);
    }
  }

  return <div className="wrap page">
    <PageHeader title={register ? t.signUpTitle : t.signInTitle} />
    <form className="form-panel narrow" onSubmit={submit}>
      <fieldset className="stack" disabled={busy}>
        {register && <>
          <label className="field"><span>{t.displayName}</span><input name="display_name" autoComplete="nickname" required maxLength={100} /></label>
          <label className="field"><span>{t.email}</span><input name="email" type="email" autoComplete="email" required maxLength={254} /></label>
        </>}
        <label className="field"><span>{t.username}</span><input name="username" autoComplete="username" required maxLength={40}
          pattern={register ? "[A-Za-z0-9@.+_\\-]+" : undefined} />
          {register && <small>{t.usernameHint}</small>}
        </label>
        <label className="field"><span>{t.password}</span><input name="password" type="password" required maxLength={128}
          minLength={register ? 8 : undefined} autoComplete={register ? "new-password" : "current-password"} />
          {register && <small>{t.passwordHint}</small>}
        </label>
        <button className="button w-fit" type="submit">{register ? t.needAccount : t.login}</button>
      </fieldset>
      {error && <Notice error>{error}</Notice>}
      <Link className="text-link" href={root + (register ? "/login" : "/register") + (next ? `?next=${encodeURIComponent(next)}` : "")}>
        {register ? t.haveAccount : t.needAccount}
      </Link>
    </form>
  </div>;
}

export function Dashboard({ locale }: { locale: Locale }) {
  const t = strings(locale);
  const root = `/${locale}/account`;
  const nav = [
    ["/works", t.mine, t.worksShortcut],
    ["/bookmarks", t.bookmarks, t.bookmarksShortcut],
    ["/translations?role=translator", t.translatorDesk, t.translatorShortcut],
    ["/translations?role=author", t.authorDesk, t.authorShortcut],
    ["/notifications", t.notifications, t.notificationsShortcut],
    ["/settings", t.settings, t.settingsShortcut],
  ];
  return <div className="wrap page">
    <PageHeader title={t.cabinet}>{t.dashboardIntro}</PageHeader>
    <PrivateArea locale={locale}><div className="account-links">
      {nav.map(([path, title, description]) => <Link key={path} href={root + path}>
        <h2 className="text-2xl">{title}</h2><p className="muted">{description}</p>
      </Link>)}
    </div></PrivateArea>
  </div>;
}

export function ProfileSettings({ locale }: { locale: Locale }) {
  const t = strings(locale);
  const { account } = useSession();
  return <div className="wrap page"><PageHeader title={t.settings} />
    <PrivateArea locale={locale}>{account && <ProfileForm key={account.username} account={account} locale={locale} />}</PrivateArea>
  </div>;
}

function ProfileForm({ account, locale }: { account: Account; locale: Locale }) {
  const t = strings(locale);
  const [avatarVersion, setAvatarVersion] = useState(0);
  const { refresh } = useSession();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ error: boolean; label: string } | null>(null);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const upload = data.get("avatar");
    if (upload instanceof File && upload.size === 0) data.delete("avatar");
    await update(data);
    const fileInput = form.elements.namedItem("avatar");
    if (fileInput instanceof HTMLInputElement) fileInput.value = "";
  }

  async function update(data: object) {
    setBusy(true);
    setNotice(null);
    try {
      await browserApi<Account>("/auth/me/", "PATCH", data);
      await refresh();
      if (data instanceof FormData && data.has("avatar")) setAvatarVersion(version => version + 1);
      setNotice({ error: false, label: t.saved });
    } catch (error) {
      setNotice({ error: true, label: errorMessage(error, t) });
    } finally {
      setBusy(false);
    }
  }

  return <form className="form-panel" onSubmit={save}>
    <fieldset className="stack" disabled={busy}>
      <div className="form-row"><Avatar key={avatarVersion} user={account} previewLocale={locale} /><b>@{account.username}</b></div>
      <label className="field"><span>{t.email}</span><input type="email" value={account.email} readOnly /></label>
      <label className="field"><span>{t.displayName}</span><input name="display_name" defaultValue={account.display_name} required maxLength={100} /></label>
      <label className="field"><span>{t.bio}</span><textarea name="bio" defaultValue={account.bio} maxLength={2000} /></label>
      <label className="field"><span>{t.avatar}</span><input name="avatar" type="file" accept="image/jpeg,image/png,image/webp" /></label>
      <div className="form-row"><button className="button" type="submit">{t.save}</button>
        {account.avatar && <button className="button button-outline" type="button" onClick={() => update({ avatar: null })}>{t.remove} · {t.avatar}</button>}
      </div>
    </fieldset>
    {notice && <Notice error={notice.error}>{notice.label}</Notice>}
  </form>;
}
