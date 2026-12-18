"use client";

import Image from "next/image";
import { useRef, type ReactNode } from "react";
import { strings, type Locale } from "@/lib/i18n";

export function AvatarViewer({ source, name, locale, children }: {
  source: string; name: string; locale: Locale; children: ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const t = strings(locale);
  return <>
    <button type="button" className="avatar-open" aria-label={t.viewAvatar} aria-haspopup="dialog"
      onClick={() => dialog.current?.showModal()}>
      {children}
    </button>
    <dialog ref={dialog} className="avatar-viewer" aria-label={t.avatar} onClick={event => {
      if (event.target === event.currentTarget) event.currentTarget.close();
    }}>
      <div className="avatar-viewer-bar">
        <strong>{name}</strong>
        <button type="button" aria-label={t.close} onClick={() => dialog.current?.close()}>×</button>
      </div>
      <Image src={source} width={640} height={640} alt={name} unoptimized />
    </dialog>
  </>;
}
