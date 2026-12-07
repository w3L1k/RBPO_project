# Campus Helpdesk

Общий проект команды 404 Security по ЕК3 курса «Разработка безопасного программного обеспечения».
M1 — Германов Артём. M2 — Двойцов Егор.

Сервис технической поддержки: пользователь создаёт обращение, специалист принимает его, ведёт переписку и закрывает. Пользователь видит свои обращения; внутренние заметки доступны ответственному специалисту.

## Материалы ЕК3

- [Паспорт](PROJECT.md), [требования SR](docs/SECURITY_REQUIREMENTS.md), [угрозы T](docs/THREAT_MODEL.md), [решения D](docs/SECURITY_DECISIONS.md).
- [Воспроизведение](docs/REPRODUCE.md), [индекс свидетельств](docs/EVIDENCE_INDEX.md), [реестр находок](docs/FINDINGS.md).
- [Результаты CI](docs/CI_REVIEW.md), [решение о выпуске](docs/RELEASE_DECISION.md).
- [Общая защита](docs/DEFENSE_COMMON.md), [подготовка M2](docs/DEFENSE_M2.md), [распределение задач](CONTRIBUTIONS.md).
- [AI_USAGE](AI_USAGE.md).

Стек: Python, FastAPI, SQLAlchemy, SQLite. Зафиксированные зависимости — uv.lock и requirements.lock. В наборе 23 тестовых случая; фактические результаты каждого прогона сохраняются отдельно.

## Запуск

Python 3.14 и uv 0.13.13. Команды PowerShell:

```powershell
python -m pip install uv==0.13.13
uv sync --frozen --group dev --group security
$env:JWT_SECRET = (uv run python -c "import secrets; print(secrets.token_urlsafe(48))")
$env:SEED_PASSWORD = (uv run python -c "import secrets; print(secrets.token_urlsafe(24))")
uv run python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Health: http://127.0.0.1:8000/health. Swagger: http://127.0.0.1:8000/docs.
Учебные аккаунты user1@campus.local, user2@campus.local и specialist@campus.local получают пароль SEED_PASSWORD при создании базы. Смена переменной не меняет существующие пароли. Рабочие секреты и .db не добавлять в Git.

```powershell
uv run --frozen --group security python scripts/collect.py evidence/local
```

Скрипт сохраняет pytest, Bandit, detect-secrets, pip-audit, SBOM runtime lock и целевой аутентифицированный HTTP DAST. GitHub Actions дополнительно собирает образ, выполняет Trivy, SBOM образа и DAST контейнера. Контейнер запускается non-root; конфигурация стенда ограничивает доступ loopback и учебными данными.

## Фактические результаты

[CI текущей истории](https://github.com/w3L1k/RBPO_project/actions/runs/47898538060) завершён успешно: 23 теста, 28/28 HTTP DAST исходников и 28/28 контейнера. Исправимых HIGH/CRITICAL нет. Первичные результаты сохранены в evidence/current; оставшиеся находки разобраны в docs/CI_REVIEW.md.

## Статус выпуска

Автоматический CI проверяет выполнение шагов и отсутствие исправимых HIGH/CRITICAL. Прочие находки требуют триажа. Успешный CI сам по себе не означает допуск к выпуску; актуальное решение находится в RELEASE_DECISION.
