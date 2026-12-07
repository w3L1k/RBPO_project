# Воспроизведение

## Исходники и тесты

Нужны Python 3.14 и uv 0.13.13. Из корня репозитория:

```powershell
python -m pip install uv==0.13.13
uv sync --frozen --group dev --group security
uv run --frozen --group security python scripts/collect.py evidence/local
```

Ожидаемый признак тестового набора — 23 passed. Фактические команды, exit code, версии, время, Git commit и SHA-256 входных файлов записываются в run.json.
Каждый шаг ограничен 240 с. Для SCA нужны доступ к advisory API и сеть; ошибка сети считается ошибкой проверки. detect-secrets scan возвращает 0 даже при сигналах: смотреть results и реестр находок.

pytest использует отдельный временный SQLite-файл и освобождает соединения перед удалением. DAST создаёт другой временный стенд uvicorn с тремя учебными аккаунтами и случайными секретами. Ожидается 28 успешных HTTP/содержательных проверок. Рабочая БД не используется.

## Контейнер

Нужен работающий Docker с Linux-контейнерами. На локальном компьютере подготовки Docker отсутствует; контейнерные проверки выполняются в GitHub Actions.

```powershell
docker build --pull --iidfile image-id.txt -t campus-helpdesk:ek3 .
$env:DAST_IMAGE = 'campus-helpdesk:ek3'
uv run --frozen --group security python scripts/dast.py evidence/image/dast.json
Remove-Item Env:DAST_IMAGE
```

DAST запускает контейнер от пользователя образа с read-only rootfs, cap-drop ALL, no-new-privileges и временным /data. Порт опубликован только на 127.0.0.1. Ожидается 28 успешных проверок.
Для ручной демонстрации задайте JWT_SECRET/SEED_PASSWORD по README и выполните docker compose up --build. Пароли создаются только при первоначальном заполнении базы.

## GitHub Actions

Workflow EK3 security evidence запускается на push в main или ek3/**, pull_request и вручную через workflow_dispatch.
Он проверяет исходники, собирает образ, фиксирует image id/окружение (UID 10001 и отсутствие pip), сохраняет Trivy, SBOM фактического образа и контейнерный DAST. HIGH/CRITICAL с известной FixedVersion блокируют CI. Остальные находки сохраняются полностью, без .trivyignore.

Artifact называется ek3-evidence-<полный commit>. Он сохраняется и при сбое. Первичные результаты для выбранной версии нужно скачать и связать с решением о выпуске. Изменяемый базовый python:3.14-slim при пересборке может дать другой image id; новый образ сканируется заново.

SBOM lock описывает разрешённые Python-компоненты и платформенные ветви. SBOM образа описывает фактический установленный состав. Ни один SBOM не является отчётом об отсутствии CVE. Предупреждение о неполном графе root-компонента SBOM lock сохраняется в stderr.

## Фиксация к защите

Перед сдачей проверить доступность материалов, выбрать полный commit/tag ek3 и image id, разобрать результаты и актуализировать решение/вклад. Не перемещать уже сданный тег. Срок и канал устанавливает преподаватель; регламент предусматривает предварительную сдачу за 48 часов.
