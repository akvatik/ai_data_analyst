# Интеграция MCP с OpenCode

Проектная конфигурация рассчитана на OpenCode 1.19.6 для Windows. После `uv sync --locked` в .venv/Scripts доступны команды двух серверов. OpenCode запускает их из корня Git-репозитория по STDIO официального Python SDK. Команда `opencode mcp list` показывает соединения knowledge и metadata.

| Сервер | Инструмент | Результат |
| --- | --- | --- |
| knowledge | search_knowledge | Карточки, ранжированные по relevance |
| knowledge | get_knowledge_item | Выбранное знание по ID и статусу или not_found |
| knowledge | get_related_knowledge | Карточки и направленные типизированные связи |
| knowledge | find_relevant_skills | Карточки нативных Skills |
| knowledge | list_knowledge_domains | Области с видимыми знаниями |
| knowledge | get_catalog_overview | Состав, статусы и число конфликтов |
| knowledge | retrieve_context | Маршрут, кандидаты, связи, конфликты и ограниченное раскрытие |
| metadata | list_catalog_tables | Технические карточки доступных таблиц постранично |
| metadata | search_catalog_tables | Поиск по имени, полному имени и описанию |
| metadata | get_table_schema | Техническая структура по ID объекта каталога |
| metadata | get_catalog_overview | Каталоги и доступные пространства имён |

В OpenCode перед именем инструмента добавляется имя сервера с подчёркиванием. `knowledge_get_catalog_overview` показывает состояние реестра знаний. `metadata_get_catalog_overview` показывает подключения Data Catalog и их пространства имён. Metadata MCP возвращает структурированные ошибки конфигурации, доступности адаптера и схемы ответа.

Поставщика LLM пользователь выбирает в OpenCode. Проект использует формат конфигурации OpenCode V1. [Локальные MCP](https://github.com/anomalyco/opencode/blob/v1.19.6/packages/web/src/content/docs/mcp-servers.mdx) · [SDK Python](https://github.com/modelcontextprotocol/python-sdk/tree/v1.x)
