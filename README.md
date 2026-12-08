# AI Data Analyst

Локальная платформа превращает задачу пользователя, выбранные методики и проверенные знания в файл Jupyter Notebook. OpenCode ведёт диалог. Python-сервисы отвечают за каталог, доступ к данным и сборку артефакта. Репозиторий поставляется с пустыми рабочими каталогами.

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
opencode.jsonc               Три локальных STDIO-сервера и разрешения
pyproject.toml, uv.lock      Пакет, команды и зафиксированные зависимости
.env.example, .gitignore     Настройки окружения и исключения Git
.opencode/skills/            Нативные навыки
knowledge/
  tables/                    YAML с описаниями таблиц
  business-logic/            YAML или Markdown с правилами
  domain-context/            Markdown с frontmatter
  schemas/                   JSON Schema четырёх форматов и плана ноутбука
  templates/                 Пустые формы table, business-logic, domain-context, skill
config/sources.yaml          Настройки адаптеров и разрешённых запросов
src/ai_data_analyst/
  config.py, models.py       Корень проекта и контракты
  knowledge/                 Обнаружение, валидация, связи и транзакционный Registry
  retrieval.py, routing.py   Поисковый backend и маршрутизация
  context.py                 Формирование ограниченного контекста
  data_sources.py            Контракты подключения, SQL и доступ
  notebooks/                 Сборка, чтение данных из ядра, отдельное исполнение
  mcp/                       Серверы knowledge, data и notebook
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
- [Подключение источника](docs/data-source-integration.md), [сборка и исполнение ноутбука](docs/notebook-generation.md).
- [Проверка реализации и ограничения](docs/verification.md).
