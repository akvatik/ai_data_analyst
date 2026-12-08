"""Обновление публикуемых JSON Schema после изменения моделей."""
import json
from pathlib import Path

from ai_data_analyst.models import MODELS
from ai_data_analyst.notebooks.builder import Plan

root = Path(__file__).resolve().parents[1]
folder = root / "knowledge/schemas"
folder.mkdir(exist_ok=True)
for kind, model in dict(MODELS, **{"notebook-plan": Plan}).items():
    schema = model.model_json_schema()
    if kind == "skill":
        for key in ("name", "description"):
            del schema["properties"][key]
            schema["required"].remove(key)
    (folder / f"{kind}.schema.json").write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", "utf-8")
