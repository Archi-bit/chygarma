import type { ReviewKind } from "@/types/api";
import ky from "../../messages/ky.json";
import ru from "../../messages/ru.json";

export type Locale = "ky" | "ru";
export type Messages = typeof ru;
const messages: Record<Locale, Messages> = { ky, ru };

export function isLocale(value: string): value is Locale {
  return value === "ky" || value === "ru";
}

export function strings(locale: Locale): Messages {
  return messages[locale];
}

export function reviewerLabel(kind: ReviewKind, t: Messages) {
  if (kind === "delegated") return t.reviewDelegated;
  return kind === "editorial" ? t.reviewEditorial : t.reviewAuthor;
}

export function dateLabel(isoDate: string, locale: Locale): string {
  return new Intl.DateTimeFormat(locale === "ky" ? "ky-KG" : "ru-RU", {
    dateStyle: "medium",
    timeZone: "Asia/Bishkek",
  }).format(new Date(isoDate));
}

export function languageLabel(code: string, locale: Locale, fallback = code): string {
  if (code === "ky") return strings(locale).kyrgyzLanguage;
  try {
    return new Intl.DisplayNames([locale], { type: "language", fallback: "none" }).of(code) ?? fallback;
  } catch (error) {
    if (error instanceof RangeError) return fallback;
    throw error;
  }
}
