import { AuthForm } from "@/features/account";
import { param, routeLocale, type LocaleParams, type SearchParams } from "@/lib/routes";

export default async function Register({ params, searchParams }: { params: LocaleParams; searchParams: SearchParams }) {
  return <AuthForm register locale={routeLocale((await params).lang)} next={param((await searchParams).next)} />;
}
