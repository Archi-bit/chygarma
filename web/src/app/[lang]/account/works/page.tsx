import { OwnerWorks } from "@/features/owner-works";
import { param, routeLocale, type LocaleParams, type SearchParams } from "@/lib/routes";

export default async function Works({ params, searchParams }: { params: LocaleParams; searchParams: SearchParams }) {
  return <OwnerWorks locale={routeLocale((await params).lang)} page={param((await searchParams).page)} />;
}
