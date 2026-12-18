# Chygarma

- Сохраняй модульный монолит Django, PostgreSQL, Next.js и контракты `/api/v1/`. Правила доступа и переходов принадлежат backend.
- Публичные запросы фильтруй по состоянию произведения и активности участников. Для веба сохраняй Django Session Authentication и CSRF на изменяющих запросах, включая вход.
- Опубликованные версии неизменяемы. Добавляй последовательные миграции, проверяй ограничения на PostgreSQL. При изменении произведения или связанных сущностей блокируй строку произведения до блокировки дочерних строк.
- Проверь `python manage.py check`, `makemigrations --check --dry-run`, `test --settings=config.settings.testing` из `backend/` и `npm run lint`, `npm run typecheck`, `npm run build` из `web/`. После изменений API пересобирай `contracts/openapi.yaml` с `spectacular --validate --fail-on-warn`.
- Храни пользовательские строки интерфейса в `web/messages/`. Проверяй обе локали, приватность материалов и критический сценарий лаборатории.
- Команды запуска в [README](README.md). Решения и границы MVP в [архитектуре](docs/architecture.md), [базе данных](docs/database.md) и [безопасности](docs/security.md).
