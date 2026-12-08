# Добавление предметной области

Скопируйте knowledge/templates/domain-context/domain.md в knowledge/domain-context/. Заполните frontmatter с type равным domain. В domain задайте метку области, которую будут использовать остальные знания. В основном тексте изложите границы и назначение области.

В terminology перечислите термины, в glossary задайте словарь термин → определение. В entities, relationships и processes опишите сущности, взаимосвязи и процессы. В tasks перечислите типичные аналитические задачи, в constraints — ограничения. В relations укажите связанные знания с типами contains или relates_to.

Запустите `uv run --locked analyst validate`. После согласования сделайте элемент approved. Проверьте list_knowledge_domains и поиск по области. [Общая модель](knowledge-model.md)
