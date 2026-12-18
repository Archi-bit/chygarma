import os
import secrets
from uuid import NAMESPACE_URL, uuid5

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.publications.models import Genre, Language, Work, WorkDraft
from apps.publications.services import publish_work
from apps.reviews.models import Review
from apps.social.models import Bookmark, Like
from apps.translations.models import TranslationVote
from apps.translations.services import (
    apply_for_translation, edit_translation, request_translation, transition_translation,
)

AUTHORS = (
    "Арууке Белес", "Элмурат Кыя", "Бермет Көл", "Айбар Соок",
    "Мээрим Тал", "Данияр Жээк", "Айзирек Жол", "Нурбек Боз",
    "Сезим Булак", "Темир Өрүк", "Назик Күү", "Эркин Адыр",
)
KY_TEXTS = (
    ("Өрөөндүн үнү", "Кечинде өрөөнгө түшсөң, шамалдын үнү ар башка чыгат. "
     "Бир сайда ал кулунча кишенейт, бир сайда эненин баягы жомогун улап шыбырайт."),
    ("Ак жаандагы кат", "Мен катты жамгыр токтогондо ачтым. Кагаз кургак экен. "
     "Атам терезени эмес, конвертти карап: «Кээ бир кабарларды жамгыр да күтөт», — деди."),
    ("Көл үстүндөгү жарык", "Көлгө таңкы жарык түшкөндө, кайык алыстан аппак барактай көрүндү. "
     "Бир жээк жазып бүткөн сөздү экинчи жээк али окуй элек эле."),
    ("Үйгө кайтуу", "Тоодон түшкөн жолду бала кезимде узун көрчүмүн. "
     "Эми ар бир бурулушта бир тааныш үн күтүп тургандай сезилет."),
    ("Күндүн четинде", "Кыштакта күн кеч батат дешет. Болгону апамдын короодо илип койгон ак чүпүрөгү "
     "күн уясына киргенден кийин да жарык көрүнүп турат."),
    ("Жээктеги издер", "Жээктеги издерди суу биринин артынан бирин өчүрөт. "
     "Эң аягында меники калат. Мен да бут кийимимди чечип, изимди сууга тапшырам."),
    ("Көк дөбө", "Көк дөбөгө чыксам, төмөнкү бөлмөнүн терезеси көрүнөт. "
     "Кимдир бирөө чай куюп жатат го. Чоочун жарыктан да үйдүн жылуулугу сезилет."),
    ("Чоң энемдин күүсү", "Чоң энем күү чертерден мурун көпкө унчукчу эмес. "
     "Колдору кылга тийгенде, ошол жымжырттык да күүгө кошулгусу келгендей болчу."),
    ("Күзгү алма", "Алма жерге түшүп, жалбырактардын арасында жоголду. "
     "Чоң атам аны издебеди. Бир кездери ушул бакты өзү издеп тапканын айтып берди."),
    ("Карагайдын көлөкөсү", "Түштө баары карагайдын көлөкөсүнө чогулду. "
     "Ар ким өз жаңылыгын айтып бүтмөйүнчө, чайдан эч ким даам татпады."),
    ("Бороон алдында", "Бороон чыгаарда тоо жактан көк түтүн сыяктуу булут келди. "
     "Мен эшикти жапканча, короодогу ит басаңдап, бут алдыма жата калды."),
    ("Бир чыны чай", "Эжем келген конокко чыныны эки колдоп берди. "
     "Конок үн катпай жылмайганда, мага ошол кыймыл баарын айтып тургандай болду."),
    ("Жылдыз эсептеген бала", "Бала жылдыздарды санап жатып токтоду: бирөө өчүп калгандай көрүндү. "
     "Анда чоң атасы отту козгоп: «Башынан баштоо да эсептин бир бөлүгү», — деди."),
    ("Жолдун боюнда", "Мектепке барчу жолдун боюна бүгүн гүл чыгыптыр. "
     "Кечээ мен ушул жерден шашып өтүп, топуракты эле көргөм."),
    ("Кышкы көпүрө", "Көпүрөдөн өткөндө тактайлар кар астынан кычырайт. "
     "Артымда эч ким жок болсо да, мен баскан сайын башка бирөө жооп бергендей болот."),
    ("Коңур таң", "Коңур таңда короз али үн сала элек. "
     "Короонун четиндеги эски чылапчынга бир тамчы түшөт. Дагы бир күн ушинтип башталат."),
    ("Капчыгайдагы шамал", "Капчыгай шамалды өзүнө батырбай койду. "
     "Шамал таштан ташка уруна берди да, акыры биздин үйдүн чатырын таап алды."),
    ("Күн карама", "Карындашым күн караманы үйдүн түндүк жагына тикти. "
     "Жай бою ал гүлдү эмес, күндү кайдан көрүүгө болорун сурап жүрдү."),
)
RU_TEXTS = (
    ("Окно над рекой", "Закат забрал у реки цвет, но оставил ей блеск. Из окна казалось, будто по воде "
     "движется чистая строка и ждёт последнего слова."),
    ("Сад в конце улицы", "Сад запирали на ночь, а запах яблок выходил через решётку. "
     "Мы знали это и летом сворачивали с большой улицы раньше."),
    ("Последний трамвай", "К остановке я пришёл за минуту до трамвая. Потом мне показалось, "
     "что именно этой минуты не хватило нашему разговору."),
    ("Между страницами", "В школьной книге лежала травинка. На обоих листах осталась одна и та же "
     "тонкая линия, как если бы лето сделало себе закладку."),
    ("Под снегом", "За вечер снег скрыл все тропинки во дворе. Мой сосед вышел с лопатой и устроил "
     "первую дорожку к кормушке, а уже потом к подъезду."),
    ("Разговор на крыше", "Мы перебрались на крышу и увидели, что люди напротив тоже не спят. "
     "Кто-то ставил на стол чашки, и город вдруг стал похож на одну большую кухню."),
    ("Бумажный фонарь", "Бумага на фонаре дрожала от ветра, пятно света перетекало по стене. "
     "Племянница подошла поближе и тихо сказала, что это её море."),
    ("Запах хлеба", "За старым хлебом шли к полудню. К вечеру в пекарне всё равно пахло так, "
     "словно хлеб здесь только что вынули из печи."),
    ("Измерение тишины", "На часах не было секундной стрелки. Мы измеряли тишину звуком воды, "
     "падавшей с крыши ровно в середину пустого ведра."),
    ("Три ступени", "До крыльца не хватало трёх ступеней. Отец поставил одну за другой: "
     "на первой отдохнул, на второй оглянулся, на третьей позвал меня домой."),
    ("Соль на ладони", "Соль рассыпалась, и бабушка собрала крупинки в ладонь. "
     "«На кухне, — сказала она, — любую вещь можно отпустить дважды»."),
    ("Синяя корзина", "Корзина стояла на дороге, где никто не мог её забыть. "
     "Но все обходили её, пока один мальчик не поднял за ручку и не спросил, чья она."),
    ("Открытая форточка", "При открытой форточке в комнату входили прохлада и чужая музыка. "
     "Мне нравилось не знать, где играют: так она принадлежала всему дому."),
    ("Тень от палатки", "К вечеру тень от палатки вытянулась через весь склон. "
     "Мы шагнули в неё, будто в собственный дом, и только потом заметили потухший костёр."),
    ("Белая нитка", "Мать вдевала в иглу белую нитку, хотя куртка была чёрной. "
     "Я до сих пор быстро нахожу её стежок, когда ищу в кармане ключи."),
    ("Стол у дороги", "Старый стол вынесли к дороге. Через неделю на нём поставили ящик для книг, "
     "а через месяц мы уже знали, кто возвращает романы со следами дождя."),
    ("Чужой голос", "Голос в записи показался мне знакомым. Лишь на второй фразе я понял, "
     "что это я сам рассказываю историю, которую давно помнил в другом порядке."),
    ("Час перед автобусом", "До автобуса оставался час. Мы дошли до конца моста и вернулись. "
     "Больше всего мне запомнилось, что никто ни разу не посмотрел на часы."),
)
POEMS = (
    ("ky", "Таңдагы терезе",
     "Кыр артынан күн көтөрүлүп,\n"
     "Короого нур тарады.\n"
     "Алманын жаш жалбырагынан\n"
     "Бир тамчы шүүдүрүм кулады.\n\n"
     "Апам терезени ачканда,\n"
     "Үйгө салкын жел кирди.\n"
     "Алма бактан кошо угулду\n"
     "Тааныш куштун таңкы үнү."),
    ("ru", "Свет в вагоне",
     "В вагоне включили свет,\n"
     "и окно стало зеркалом.\n"
     "Только редкие фонари\n"
     "проплывали сквозь наши лица.\n\n"
     "Я заслонил стекло ладонями\n"
     "и увидел луну\n"
     "над единственной крышей\n"
     "посреди пустого поля."),
    ("ky", "Көлгө түшкөн ай",
     "Көл бетинде ай термелет,\n"
     "Жээктеги майда таштар ным.\n"
     "Биз кайыктын үнүн уктук,\n"
     "Калак сууга тийгенде.\n\n"
     "Айдын нуру бөлүнүп,\n"
     "Толкундарга тарады.\n"
     "Кайык ары узаганда,\n"
     "Көл бетинде кайра бир ай калды."),
    ("ru", "После ливня",
     "Дождь ушёл за соседний дом.\n"
     "На ступеньках осталось небо.\n"
     "Из пекарни тянет теплом\n"
     "и корочкой свежего хлеба.\n\n"
     "Девочка пустила кораблик\n"
     "по ручью у края дороги,\n"
     "а потом бежала за ним\n"
     "до последней лужи во дворе."),
    ("ky", "Кардагы из",
     "Түнү жааган аппак карга\n"
     "Таранчынын изи түшүптүр.\n"
     "Терезенин түбүнөн башталып,\n"
     "Тосмонун жанында бүтүптүр.\n\n"
     "Эртең менен чыгып карасам,\n"
     "Тосмонун ары жагы да аппак.\n"
     "Куштун кайда учуп кеткенин\n"
     "Кар айтып бере албайт."),
    ("ru", "Черновик весны",
     "На крыше тает вчерашний снег.\n"
     "Подставили старое ведро.\n"
     "Утром капли вели свой счёт,\n"
     "а к обеду сбились со счёта.\n\n"
     "У забора открылся асфальт,\n"
     "весь в песке и осколках льда.\n"
     "Мама свернула перчатки\n"
     "и убрала их в карман."),
)


class Command(BaseCommand):
    help = "Load fictional demonstration data in local development."

    def add_arguments(self, parser):
        parser.add_argument("--password-env", default="CHYGARMA_DEMO_PASSWORD")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG or os.getenv("DJANGO_SETTINGS_MODULE") != "config.settings.development":
            raise CommandError("Demonstration data is available only in development.")
        call_command("provision_moderators")
        password = os.getenv(options["password_env"]) or secrets.token_urlsafe(18)
        created_logins = []
        user_model = get_user_model()

        def account(username, name, *, staff=False):
            user, created = user_model.objects.get_or_create(
                username=username,
                defaults={
                    "email": f"{username}@chygarma.example", "display_name": name,
                    "bio": "Көрсөтмө профиль · Демонстрационный профиль",
                    "is_staff": staff, "is_superuser": staff,
                },
            )
            if user.email != f"{username}@chygarma.example":
                raise CommandError(f"Username {username} is in use.")
            if created:
                user.set_password(password)
                user.save(update_fields=["password"])
                created_logins.append(username)
            return user

        authors = [account(f"demo-author-{index + 1:02}", name) for index, name in enumerate(AUTHORS)]
        reader = account("demo-reader", "Китеп окурман")
        translator = account("demo-translator", "Күндүз Котормочу")
        admin = account("demo-admin", "Chygarma Demo Admin", staff=True)
        languages = {item.code: item for item in Language.objects.all()}
        genres = list(Genre.objects.order_by("slug"))
        lyric_genre = Genre.objects.get(slug="lyric")
        sample_texts = [("ky", *entry) for entry in KY_TEXTS] + [("ru", *entry) for entry in RU_TEXTS]
        works = []
        for index, (code, title, text) in enumerate([*sample_texts, *POEMS]):
            is_poem = index >= len(sample_texts)
            genre = lyric_genre if is_poem else genres[index % len(genres)]
            kind = Work.Kind.POETRY if is_poem else Work.Kind.values[index % len(Work.Kind.values)]
            work, created = Work.objects.get_or_create(
                id=uuid5(NAMESPACE_URL, f"chygarma.example/demo/work/{code}/{title}"),
                defaults={
                    "author": authors[index % len(authors)], "language": languages[code],
                    "genre": genre, "kind": kind,
                },
            )
            if created:
                draft = WorkDraft.objects.create(
                    work=work, title=title,
                    description="Көрсөтмө текст" if code == "ky" else "Демонстрационный текст",
                    text=text,
                )
                work = publish_work(work.pk, work.author, draft.revision)
            works.append(work)
            if created and not is_poem:
                for liker in [reader, *authors[: index % 5]]:
                    Like.objects.get_or_create(work=work, user=liker)
                if index % 3 == 0:
                    Review.objects.create(
                        work=work, author=reader,
                        body="Жакшы окуя экен." if code == "ky" else "Хочется вернуться к этому тексту ещё раз.",
                    )
        Bookmark.objects.get_or_create(work=works[0], user=reader)
        for index, work in enumerate(works[:8]):
            if work.status != Work.Status.PUBLISHED or work.translation_requests.exists():
                continue
            demand, _ = request_translation(work_id=work.pk, target_language=languages["ru"], user=reader)
            for supporter in authors[: (8 - index) % 5]:
                TranslationVote.objects.get_or_create(request=demand, user=supporter)
            if index == 7:
                continue
            translation, _ = apply_for_translation(translation_request=demand, translator=translator)

            def move(action, actor, note="", expected_updated_at=None):
                return transition_translation(
                    translation=translation, user=actor, action=action,
                    note=note, expected_updated_at=expected_updated_at,
                )

            if index == 6:
                continue
            reviewer = admin if work.kind == Work.Kind.FOLKLORE else work.author
            move("authorize", reviewer)
            if index == 5:
                continue
            title, text = RU_TRANSLATIONS[index]
            edit_translation(translation=translation, user=translator, title=title, text=text)
            submission = move("submit", translator)
            if index < 3:
                move("approve", reviewer, expected_updated_at=submission.updated_at)
            elif index == 3:
                move("request_changes", reviewer, "Проверьте последнюю фразу.", submission.updated_at)
        if created_logins:
            self.stdout.write(f"New demonstration accounts: {', '.join(created_logins)}")
            self.stdout.write(f"Local demonstration password: {password}")
        self.stdout.write(self.style.SUCCESS(f"Demonstration library ready ({len(works)} works)."))


RU_TRANSLATIONS = (
    ("Голос долины", "Вечером ветер в долине звучит везде по-разному. В одном ущелье он ржёт жеребёнком, "
     "в другом шепчет, продолжая старую мамину сказку."),
    ("Письмо под дождём", "Я открыл письмо, когда дождь кончился. Бумага была сухая. Отец поглядел "
     "на конверт и сказал: «Есть вести, которых даже дождь дожидается»."),
    ("Свет на озере", "В утреннем свете лодка на озере виднелась белым листом. Один берег уже дописал "
     "строку, а другой ещё не успел её прочесть."),
    ("Возвращение", "В детстве дорога вниз с горы казалась длинной. Теперь за каждым поворотом "
     "будто ждёт знакомый голос."),
    ("На краю света", "Говорят, солнце в деревне садится поздно. Просто белая ткань, которую мама "
     "повесила во дворе, видна и после заката."),
)
