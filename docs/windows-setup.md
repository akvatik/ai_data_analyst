# Установка на Windows

1. Установите Python 3.11 или новее, uv и OpenCode версии 1.19.6. Если используется npm, выполните `npm install --global opencode-ai@1.19.6`. Для установки uv доступна команда `py -m pip install uv`. Убедитесь, что uv и opencode доступны в PATH.
2. Откройте PowerShell в корне проекта. Запустите `.\scripts\setup.ps1`. При ограничении запуска скриптов выполните непосредственно `uv sync --locked` и `uv run --locked analyst doctor`. Необязательный файл .env.example описывает переменные процесса. Значения задаются через $env: в PowerShell.
3. Проверьте `uv run --locked analyst validate`, затем `uv run --locked analyst reindex --full`. Для пустого каталога ожидается count, равный нулю. Производная SQLite-база появляется в state/.
4. Выполните `opencode mcp list`, откройте `opencode` и настройте выбранного вами провайдера средствами OpenCode. Запросите состав каталога. Поставщик модели и ключ в проекте не заданы.
5. Для фонового обновления запустите в отдельном терминале `uv run --locked analyst watch`. Изменения также подхватываются при следующем запросе MCP.

### Тестирование

```powershell
uv sync --locked --extra runtime
$env:OPENCODE_TEST_BIN = (Get-Command opencode).Source
.\.venv\Scripts\python.exe -m pytest -q
```

Для OPENCODE_TEST_BIN предпочтителен путь к исполняемому бинарнику opencode.exe. Тест нативного обнаружения использует временный каталог. Без OpenCode пропускается эта интеграционная проверка. Без ipykernel пропускается только запуск реального ядра. Базовые тесты работают после uv sync --locked. Для просмотра списка ядер используйте `.\.venv\Scripts\jupyter-kernelspec.exe list` после установки runtime.

Служебное состояние OpenCode и зависимости uv локальны для установки. Для доступа к сети при первой установке требуются разрешения среды. [Установка uv](https://docs.astral.sh/uv/getting-started/installation/) · [OpenCode 1.19.6](https://github.com/anomalyco/opencode/releases/tag/v1.19.6)
