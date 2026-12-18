import { WorkEditor } from "@/features/owner-works";
import { publicData, referenceData } from "@/lib/public-api";
import { routeLocale, type LocaleParams } from "@/lib/routes";
import type { Genre, Language, WorkType } from "@/types/api";

export default async function NewWork({ params }: { params: LocaleParams }) {
  const locale = routeLocale((await params).lang);
  const [languages, genres, kinds] = await Promise.all([
    referenceData<Language>("/languages/"), referenceData<Genre>("/genres/"), publicData<WorkType[]>("/work-types/"),
  ]);
  return <WorkEditor locale={locale} languages={languages ?? undefined} genres={genres ?? undefined}
    kinds={kinds.data ?? undefined} unavailable={!languages || !genres || !kinds.data} />;
}
