import { Dashboard } from "@/features/account";
import { routeLocale, type LocaleParams } from "@/lib/routes";

export default async function Account({ params }: { params: LocaleParams }) {
  return <Dashboard locale={routeLocale((await params).lang)} />;
}
