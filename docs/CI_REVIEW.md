# Результаты CI текущей истории

Дата проверки: 7 декабря 2026 г.
Проверенный commit: `d4809ce0a294336e9f30699b48f8fcefdfc08fa5`.
[Успешный запуск GitHub Actions](https://github.com/w3L1k/RBPO_project/actions/runs/47898538060).
Image id: `sha256:850981dc1a5210d7503906c2303fccbbe5ace4d4fa2c68f91f89145e8342fb53`.

## Версия и первичные результаты

Файлы из artifact 16096235694 сохранены без изменения в evidence/current/.
ZIP SHA-256 `c704592d75da69dfc3c46a23daaac1705497c6f80a2e2c52d151fb031535aa2c` совпал с digest GitHub.
[run.json](../evidence/current/run.json) содержит commit, URL CI, версии инструментов,
команды и SHA-256 входных файлов. Git checkout при проверке был чистым (dirty=false).
Хеши Dockerfile, requirements.lock, app/*.py и scripts/dast.py сверены с Git-blob
проверенного commit. Последующие изменения только документов не меняют эти входы.
Пересборка образа требует нового image id и сканирования.

| Проверка | Реальный результат | Первичный файл |
| --- | --- | --- |
| pytest | 23 passed | [tests.xml](../evidence/current/tests.xml) |
| SAST Bandit | Нет срабатываний в app/ | [sast.json](../evidence/current/sast.json) |
| Python SCA | Нет известных advisory для runtime lock | [sca.json](../evidence/current/sca.json) |
| Поиск секретов | 7 сигналов, разбор ниже | [secrets.json](../evidence/current/secrets.json) |
| DAST исходников | 28/28 | [dast.json](../evidence/current/dast.json) |
| DAST образа | 28/28 | [dast-image.json](../evidence/current/dast-image.json) |
| Состав образа | 109 компонентов | [SBOM](../evidence/current/sbom-image.cdx.json) |
| Trivy | 0 CRITICAL, 0 исправимых HIGH/CRITICAL, 0 Python-сигналов | [trivy.json](../evidence/current/trivy.json) |

[image-runtime.json](../evidence/current/image-runtime.json) подтверждает Python
3.14.10, SQLite 3.46.1, OpenSSL 3.5.10, отсутствие pip и UID 10001.
DAST образа запускает non-root контейнер с read-only rootfs, cap-drop ALL,
no-new-privileges, временным /data и портом на loopback.
summary.json содержит сводку этих файлов, а не новый результат сканера.

## Секреты: F-03

Семь сигналов: два примера переменных в PROJECT.md, два известных фиктивных
значения в tests/conftest.py, учебный пароль в tests/test_app.py, имя secrets.json
в scripts/collect.py и извлечение поля access_token в scripts/dast.py.
Контексты просмотрены: рабочих секретов в этих сигналах не выявлено. Значения
тестов относятся к одноразовой БД; их перенос в рабочую конфигурацию недопустим.
Сигналы не скрываются глобальным allowlist. Новый сигнал требует отдельного разбора.

## Состав образа и остатки: F-07

В Dockerfile пакеты Debian обновляются перед hash-verified установкой runtime lock;
ненужный pip/ensurepip удаляется. CI проверяет отсутствие установщика и блокирует
HIGH/CRITICAL с известной FixedVersion. Все остальные сигналы сохраняются.

| Уровень Trivy | Пакетные строки |
| --- | ---: |
| HIGH | 47 |
| MEDIUM | 64 |
| LOW | 72 |
| UNKNOWN | 12 |

47 HIGH-строк относятся к 11 уникальным CVE, которые повторяются для нескольких
бинарных пакетов одного источника. Сканер не указал исправление для установленной
ветки Debian. Это не означает, что CVE безопасны или формально приняты.

| CVE / группа | Предпосылки и контекст приложения | Владелец и условие пересмотра |
| --- | --- | --- |
| SQLite: CVE-2026-119373, 119374, 119379 | Требуются специальные FTS5 операции/повреждённая FTS-БД или session changeset. Модели создают обычные ORM-таблицы; API не принимает файлы БД, SQL или changeset. Тест SQL-подобного текста подтверждает сохранение строки как данных, но не безопасность произвольной SQLite-БД | M2; пересмотр при импорте БД, FTS/session-функциях или новом SQL-пути |
| util-linux: CVE-2026-76642, 78408, 78409, 78410 | Сценарии mount/nsenter/fstab и привилегированных операций. В приложении нет запуска этих команд и shell API; контейнер non-root, с ограниченными правами | M1; root/privileged/host mounts/исполнение пользовательских команд снимают предположение |
| ACL: CVE-2026-54369 | Привилегированная pathname ACL-операция с контролируемым symlink-компонентом. API не принимает пути и не меняет ACL | M1; новые файловые/ACL-операции требуют нового анализа |
| ncurses: CVE-2025-69720 | Advisory относится к infocmp; сервер не запускает этот инструмент по HTTP-вводу | M1; новый subprocess/обработка terminfo требуют пересмотра |
| systemd: CVE-2026-16742 | Нужны systemd-homed и homed-managed пользователь. Продукт запускает uvicorn, а не homed; пакетные сигналы включают библиотеки исходного пакета systemd | M1; наличие homed/host-integration меняет область |
| Perl: CVE-2026-9538 | Нужен разбор недоверенного tar в Archive::Tar. Продукт не принимает архивы и не вызывает Perl | M1; загрузка архивов/новая обработка файлов требуют пересмотра |

Это анализ предпосылок, не универсальное доказательство недостижимости. Подробные
описания, advisory URL, версии и пакеты каждого сигнала сохранены в Trivy JSON.
LOW/MEDIUM/UNKNOWN не объявляются безопасными автоматически. Срок содержательной
проверки/принятия существенных остатков — до решения о выпуске и сдачи за 48 часов.
При пересборке, новой advisory или расширении API разбор повторяется.

## Решение

Автоматизированные проверки выполнены. Текущее решение остаётся отказом до
подтверждения обработки остатков и фактических условий целевого стенда.
[Критерий и ответственность](RELEASE_DECISION.md).
