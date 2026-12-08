# AI Data Analyst

OpenCode предоставляет LLM диалог, Skills и штатные файловые инструменты. LLM использует бизнес-знания из Knowledge MCP и технические схемы из Metadata MCP, затем создаёт или редактирует Jupyter Notebook в `notebooks/`. CLI проверяет структуру через nbformat. Внешний каталог предоставляет только метаданные.

## Запуск в Windows PowerShell

Из корня проекта с Python 3.11+, uv и OpenCode **1.19.6** выполните:

```powershell
.\scripts\setup.ps1
uv run --locked analyst validate
opencode mcp list
opencode
```

Команда setup создаёт окружение из uv.lock и запускает диагностику. Для нового окружения и необязательного ядра см. [установку Windows](docs/windows-setup.md).

## Структура

```text
AGENTS.md                    Правила работы агента OpenCode
opencode.jsonc               Два локальных STDIO-сервера и разрешения
pyproject.toml, uv.lock      Пакет, команды и зафиксированные зависимости
.env.example, .gitignore     Настройки окружения и исключения Git
.opencode/skills/            Нативные навыки
knowledge/
  tables/                    YAML с описаниями таблиц
  business-logic/            YAML или Markdown с правилами
  domain-context/            Markdown с frontmatter
  schemas/                   JSON Schema четырёх форматов знаний
  templates/                 Пустые формы table, business-logic, domain-context, skill
config/catalogs.yaml         Подключения адаптеров Data Catalog
src/ai_data_analyst/
  config.py, models.py       Корень проекта и контракты
  knowledge/                 Обнаружение, валидация, связи и транзакционный Registry
  retrieval.py, routing.py   Поисковый backend и маршрутизация
  context.py                 Формирование ограниченного контекста
  metadata_catalog.py        Контракты адаптеров и технических метаданных
  notebooks/                 Проверка структуры и просмотр ноутбуков
  mcp/                       Серверы knowledge и metadata
  cli.py                     Администрирование
scripts/                     PowerShell-команды и экспорт схем
state/                       Восстанавливаемый индекс
notebooks/                   Результаты последующих аналитических задач
tests/                       Временные фикстуры и интеграционные проверки
docs/                        Архитектура и руководства
```

## Руководства

- [Компоненты и диаграммы](docs/architecture.md), [модель знаний](docs/knowledge-model.md), [ведение реестра и CLI](docs/knowledge-management.md).
- [Поиск, маршрутизация, контекст](docs/retrieval-and-routing.md), [инструменты MCP](docs/mcp-integration.md), [границы доступа](docs/security.md).
- Добавление [Skill](docs/skill-authoring.md), [таблицы](docs/table-authoring.md), [бизнес-правила](docs/business-logic-authoring.md) и [предметной области](docs/domain-context-authoring.md).
- [Подключение Data Catalog](docs/data-source-integration.md), [редактирование и проверка ноутбука](docs/notebook-generation.md).
- [Проверка реализации и ограничения](docs/verification.md).
