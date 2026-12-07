# Исходные регрессионные проверки

Основа: commit `45da5c5abb24aa60cf3749af25bf6a3634f6c467` репозитория
w3L1k/RBPO_project. К нему были добавлены tests/test_security.py, затем до
изменения app/main.py и app/security.py выполнена команда:

```text
python -m pytest tests/test_security.py -k "disabled_account or requires_lifetime" -v --tb=short --junitxml=evidence/regression/before.xml
```

Результат: три падения с фактическим HTTP 200 вместо ожидаемого 401.
before.txt и before.xml — первичные результаты, не воспроизведённые моделью.
Затем исправлены проверка is_active при login и обязательные JWT claims.
Текущий успешный прогон находится в ../local/tests.xml и run.json.
Остальные изменения тестового файла после разделения задач M1/M2 не меняют
три показанных сценария. Before использовал исходную fixture; актуальная fixture
улучшена для изоляции временной БД и освобождения Windows file handles.
