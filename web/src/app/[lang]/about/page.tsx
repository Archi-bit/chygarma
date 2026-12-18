import { PageHeader } from "@/components/editorial";
import { strings } from "@/lib/i18n";
import { routeLocale, type LocaleParams } from "@/lib/routes";

export default async function About({ params }: { params: LocaleParams }) {
  const t = strings(routeLocale((await params).lang));
  return <div className="wrap page"><article className="reading">
    <PageHeader title={t.about}>{t.aboutIntro}</PageHeader>
    <div className="stack literary-text"><p>{t.aboutBody}</p><p>{t.aboutTranslations}</p><p>{t.aboutPassport}</p></div>
  </article></div>;
}
