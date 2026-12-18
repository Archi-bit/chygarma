import { Notifications } from "@/features/notifications";
import { param, routeLocale, type LocaleParams, type SearchParams } from "@/lib/routes";

export default async function Inbox({ params, searchParams }: { params: LocaleParams; searchParams: SearchParams }) {
  return <Notifications locale={routeLocale((await params).lang)} page={param((await searchParams).page)} />;
}
