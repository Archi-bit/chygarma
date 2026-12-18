import { ProfileSettings } from "@/features/account";
import { routeLocale, type LocaleParams } from "@/lib/routes";

export default async function Settings({ params }: { params: LocaleParams }) {
  return <ProfileSettings locale={routeLocale((await params).lang)} />;
}
