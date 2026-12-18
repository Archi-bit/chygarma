import { TranslationDesk } from "@/features/translation-desk";
import { param, routeLocale, type LocaleParams, type SearchParams } from "@/lib/routes";

export default async function Desk({ params, searchParams }: { params: LocaleParams; searchParams: SearchParams }) {
  const search = await searchParams;
  return <TranslationDesk locale={routeLocale((await params).lang)} role={param(search.role) === "author" ? "author" : "translator"} page={param(search.page)} />;
}
