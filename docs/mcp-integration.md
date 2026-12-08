# Интеграция MCP с OpenCode

Проектная конфигурация рассчитана на OpenCode 1.19.6 для Windows. После uv sync --locked в .venv/Scripts появляются три исполняемых файла. OpenCode запускает их из корня проекта, обмениваясь сообщениями STDIO официального Python SDK. Команда `opencode mcp list` должна показать три соединения. Для диагностики пустого каталога вызовите get_catalog_overview.

| Сервер | Инструмент | Результат |
| --- | --- | --- |
| knowledge | search_knowledge | Карточки, ранжированные по relevance |
| knowledge | get_knowledge_item | Выбранное знание по ID и статусу или not_found |
| knowledge | get_related_knowledge | Карточки и направленные типизированные связи |
| knowledge | find_relevant_skills | Карточки нативных Skills |
| knowledge | list_knowledge_domains | Области с видимыми знаниями |
| knowledge | get_catalog_overview | Состав, статусы и число конфликтов |
| knowledge | retrieve_context | Маршрут, кандидаты, связи, конфликты и ограниченное раскрытие |
| data | get_source_metadata | Метаданные доступного источника |
| data | get_table_schema | Схема разрешённой таблицы |
| data | execute_approved_query | Результат зарегистрированного запроса |
| notebook | build_notebook | Путь проверенного файла, число ячеек и источники |

В OpenCode перед именем инструмента добавляется имя сервера с подчёркиванием. Notebook MCP имеет отдельное право записи артефактов. Ошибки входных контрактов MCP маркируются как ошибки инструментов. Data MCP возвращает структурированный код ошибки для отсутствующего источника, запрета доступа, недоступного адаптера и сбоя драйвера.

Для отключения Data MCP установите enabled равным false в его записи. Поставщика LLM пользователь выбирает в OpenCode. Параметры проектного файла проверялись по документации **того же тега**, поскольку у OpenCode V2 другой формат конфигурации. [Локальные MCP](https://github.com/anomalyco/opencode/blob/v1.19.6/packages/web/src/content/docs/mcp-servers.mdx) · [SDK Python](https://github.com/modelcontextprotocol/python-sdk/tree/v1.x)
