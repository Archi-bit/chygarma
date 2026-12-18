import { AuthForm } from "@/features/account";
import { param, routeLocale, type LocaleParams, type SearchParams } from "@/lib/routes";

export default async function Login({ params, searchParams }: { params: LocaleParams; searchParams: SearchParams }) {
  return <AuthForm locale={routeLocale((await params).lang)} next={param((await searchParams).next)} />;
}
