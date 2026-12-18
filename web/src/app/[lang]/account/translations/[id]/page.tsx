import { TranslationWorkspace } from "@/features/translation-desk";
import { routeLocale } from "@/lib/routes";

export default async function Workspace({ params }: { params: Promise<{ lang: string; id: string }> }) {
  const { lang, id } = await params;
  return <TranslationWorkspace locale={routeLocale(lang)} id={id} />;
}
