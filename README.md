# Chygarma

Chygarma — литературная платформа Кыргызстана. Авторы публикуют произведения, читатели обсуждают их и запрашивают переводы, а переводчики работают с разрешения автора или редакции. Интерфейс доступен на кыргызском и русском языках, независимо от языка текста.

Проект использует Django 5.2 LTS, Django REST Framework, PostgreSQL, Next.js, TypeScript и Tailwind CSS. Локальная сборка запускает Gunicorn, Next.js и PostgreSQL за одним Nginx. Версии Python-пакетов и npm-зависимостей закреплены.

## Локальный запуск

Нужен запущенный Docker Engine с Docker Compose v2 или новее. Выполните из корня проекта.

```bash
cp .env.example .env
docker compose up --build --wait -d
docker compose exec backend python manage.py seed_demo
```

Команда `seed_demo` печатает случайный пароль новых демонстрационных аккаунтов. Повторный запуск сохраняет существующие данные и пароли. Для заранее выбранного локального пароля передайте переменную `CHYGARMA_DEMO_PASSWORD` в контейнер командой `docker compose exec -e CHYGARMA_DEMO_PASSWORD backend python manage.py seed_demo`.

Для проверки чтения и пагинации на классике выполните в локальном окружении `docker compose exec backend python manage.py seed_classics`. Команда работает и без `seed_demo`. Она добавляет 58 произведений на кыргызском и русском, создаёт архивные профили без возможности входа и при повторном запуске пропускает уже загруженные тексты, включая скрытые. С обеими подборками в новой базе будет 100 произведений на 9 страницах.

В [подборке](backend/apps/publications/data/classics.json) у каждого текста есть адрес оригинала в [Викитеке](https://ru.wikisource.org/) или [Wikisource](https://wikisource.org/wiki/Category:Кыргызча) и номер редакции `revision`. Для народных сказок указан конкретный вариант из собрания А. Н. Афанасьева. Включены сами произведения без современных комментариев и нумерации строк. Дата в интерфейсе относится к добавлению текста в Chygarma.

| Сервис | Адрес |
| --- | --- |
| Chygarma | http://localhost:8080 |
| Swagger | http://localhost:8080/api/v1/docs/ |
| OpenAPI | http://localhost:8080/api/v1/schema/ |
| Django Admin | http://localhost:8080/admin/ |
| Health check | http://localhost:8080/health/ |

Порт меняется через `CHYGARMA_PORT`. Nginx слушает только локальный интерфейс. PostgreSQL и изображения хранятся в именованных томах. `docker compose down` останавливает платформу с сохранением томов.

Миграции применяются при старте backend. Для собственной административной учётной записи и группы модераторов выполните команды ниже. Назначьте сотруднику статус Staff и группу Moderators через Django Admin.

```bash
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py provision_moderators
```

### Django через runserver

Чтобы запустить Django из виртуального окружения и подключить его к базе проекта в Docker, поднимите PostgreSQL из корня проекта.

```bash
docker compose -f docker-compose.yml -f docker-compose.runserver.yml up -d --wait db
```

Укажите адрес этой базы в корневом `.env`. Имя базы, пользователь и пароль берутся из того же файла при запуске Compose.

```dotenv
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=55438
```

Активируйте виртуальное окружение и запустите Django. Админка и Swagger будут доступны на порту `8000`. [Django Admin](http://127.0.0.1:8000/admin/) · [Swagger](http://127.0.0.1:8000/api/v1/docs/)

```bash
source .venv/bin/activate
cd backend
python manage.py migrate
python manage.py runserver
```

## Кто проверяет переводы

Проверяющий открывает «Мой кабинет → Заявки и переводы». По умолчанию решения принимает автор. Для фольклора и общественного достояния доступ есть у групп `Editors`, `Moderators` и суперпользователей. Персональное назначение имеет приоритет. Проверять собственный перевод в роли редактора нельзя.

Суперпользователь назначает группы в Django Admin в карточке пользователя. Группа `Verified Translators` даёт отметку в профиле, заявках и переводах. Проверка текста сохраняется для всех переводчиков.

В [правилах проверки](http://localhost:8080/admin/translations/translationreviewpolicy/) выберите произведение и укажите основание. Для отсутствующего автора выберите конкретного активного участника `Editors` с подтверждёнными полномочиями. Для общественного достояния оставьте редактора пустым и поставьте отметку подтверждения. Для уже загруженной локальной классики повторите `seed_classics`, чтобы добавить правила без замены текстов. Снятие роли у назначенного редактора прекращает его доступ, после чего нужно назначить другого редактора.

Новые события появляются в «Уведомлениях» в кабинете. Индикатор в шапке обновляется при переходах между страницами, возвращении в окно и отметке о прочтении. Разные переводчики могут публиковать независимые варианты. Читатель выбирает вариант по языку, номеру редакции оригинала и имени пользователя.

## Как показать лабораторию переводов

Для роли автора используйте `demo-author-01`, для читателя — `demo-reader`, для переводчика — `demo-translator`, для администратора — `demo-admin`.

1. Откройте «Өрөөндүн үнү» в каталоге. Выберите русский перевод «Голос долины» и сравните его с первой редакцией оригинала.
2. Для демонстрации полного цикла автор создаёт и публикует новое произведение. Читатель находит его, оставляет рецензию и создаёт запрос на другой язык.
3. Переводчик открывает запрос и подаёт заявку. Автор разрешает перевод в разделе «Заявки и переводы» личного кабинета.
4. Переводчик сохраняет текст и отправляет на проверку. Автор утверждает присланную редакцию. Читатель открывает перевод на странице произведения.
5. В Django Admin выберите произведение и действие скрытия. Каталог и публичные страницы оригинала и его переводов перестанут его показывать.

## Проверки и документация

```bash
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py test --settings=config.settings.testing -v 2
docker compose exec -T backend python manage.py spectacular --validate --fail-on-warn > contracts/openapi.yaml
```

Для команд frontend нужен Node.js 22. Команды выполняются в `web`.

```bash
npm ci
npm run lint
npm run typecheck
npm run build
```

- [Продукт](docs/product.md) и [архитектура](docs/architecture.md)
- [Модели и версионирование](docs/database.md) и [API](docs/api.md)
- [Безопасность](docs/security.md) и [проверки](docs/testing.md)
- [Передача проекта](docs/handoff.md) и [переход к V1.0](docs/roadmap-v1.md)
