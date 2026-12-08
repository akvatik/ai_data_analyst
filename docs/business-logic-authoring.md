# Добавление бизнес-правила

Выберите rule.yaml или rule.md в knowledge/templates/business-logic/ и сохраните копию в knowledge/business-logic/. Один ID должен иметь один исходный файл. В Markdown заполните YAML frontmatter и добавьте текст после закрывающего разделителя.

Укажите type со значением business-rule, название, описание, область, происхождение, версию и историю. В definition запишите формальное определение. В algorithm укажите шаги расчёта. В applicability и conditions опишите область и условия применения, в exceptions — исключения, в examples — подтверждённые владельцем примеры, если они существуют. Если правило определяет метрику, используйте стабильный metric для сравнения определений.

Свяжите таблицы по ID через relations с kind равным uses_table и списком fields. Связанные правила указывайте через uses_rule, замены через replaces. Проверьте `uv run --locked analyst validate`, рассмотрите conflicts и опубликуйте согласованную редакцию. [Связи и статусы](knowledge-model.md)
