import { WorkEditor } from "@/features/owner-works";
import { publicData, referenceData } from "@/lib/public-api";
import { routeLocale } from "@/lib/routes";
import type { Genre, Language, WorkType } from "@/types/api";

export default async function EditWork({ params }: { params: Promise<{ lang: string; id: string }> }) {
  const { lang, id } = await params;
  const locale = routeLocale(lang);
  const [languages, genres, kinds] = await Promise.all([
    referenceData<Language>("/languages/"), referenceData<Genre>("/genres/"), publicData<WorkType[]>("/work-types/"),
  ]);
  return <WorkEditor locale={locale} id={id} languages={languages ?? undefined} genres={genres ?? undefined}
    kinds={kinds.data ?? undefined} unavailable={!languages || !genres || !kinds.data} />;
}
