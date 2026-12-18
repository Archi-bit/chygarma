import { notFound } from "next/navigation";
import { isLocale } from "./i18n";

export type LocaleParams = Promise<{ lang: string }>;
export type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export function routeLocale(lang: string) {
  if (!isLocale(lang)) notFound();
  return lang;
}

export function param(value: string | string[] | undefined) {
  return Array.isArray(value) ? value[0] : value;
}
