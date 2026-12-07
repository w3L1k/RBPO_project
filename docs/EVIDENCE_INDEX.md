# Индекс свидетельств

## Связи требований с проверками

| SR / T / D | Код | Проверка |
| --- | --- | --- |
| SR-01/08, T-04/07, D-03 | security.py, login, get_current_user | test_disabled_account_cannot_login, test_signed_token_requires_lifetime_claims, test_invalid_tokens_rejected |
| SR-01/08, T-04, D-03 | dependencies.get_current_user | test_revocation_checked_after_cryptographic_validation: корректный JWT после смены роли/блокировки получает 401 |
| SR-02, T-01, D-01 | require_ticket_view, reopen_ticket | test_user_cannot_read_another_users_ticket, test_foreign_writes_denied_without_side_effects |
| SR-03, T-02, D-01 | ticket_view, require_assigned_specialist | Положительный контроль заметки у специалиста и отсутствие её текста в публичном списке/деталях |
| SR-04/05, T-03/08, D-02 | accept/close/reopen, условный UPDATE | Разрешённые переходы, конкуренция двух специалистов, запрет закрытия проигравшим |
| SR-06/07, T-05/06, D-02 | schemas, ORM, audit | Границы ввода, SQL-подобный текст как данные, корректная история аудита |

## Первичные результаты

До исправлений аутентификации: [before.txt](../evidence/regression/before.txt), [before.xml](../evidence/regression/before.xml). Основа и метод — [описание регрессии](../evidence/regression/README.md).
Новые результаты текущей истории: [CI_REVIEW](CI_REVIEW.md). Старые результаты другой версии не подменяют новый прогон.
Каждый run.json связывает команды, инструменты и исходные файлы SHA-256 с commit и URL CI. Для образа отдельно нужны image-id.txt, image.json, image-runtime.json, trivy.json, sbom-image.cdx.json и dast-image.json.

Область целевого DAST — временная SQLite, анонимный запрос, User A/User B и Specialist. Не покрывает TLS/proxy, браузерный XSS и истощение ресурсов. Это сценарная проверка, не полный pentest.

## Сохранённый новый прогон

- [Сводка и версия](../evidence/current/summary.json), [run.json](../evidence/current/run.json).
- [Тесты](../evidence/current/tests.xml), [SAST](../evidence/current/sast.json), [SCA](../evidence/current/sca.json), [секреты](../evidence/current/secrets.json).
- [DAST исходников](../evidence/current/dast.json), [DAST образа](../evidence/current/dast-image.json).
- [Trivy](../evidence/current/trivy.json), [SBOM образа](../evidence/current/sbom-image.cdx.json), [SBOM lock](../evidence/current/sbom-lock.cdx.json).
- [Image id](../evidence/current/image-id.txt), [образ](../evidence/current/image.json), [runtime](../evidence/current/image-runtime.json).

Привязка проверенного кода и образа — в CI_REVIEW; свидетельства относятся к указанным входам, а не к произвольной будущей версии.
