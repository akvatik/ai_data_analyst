import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from yaml.events import AliasEvent

from ai_data_analyst.models import MODELS


class CatalogError(ValueError):
    pass


class Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(AliasEvent):
            raise CatalogError("YAML aliases не поддерживаются")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise CatalogError("Повторяющийся YAML-ключ")
        return result


def mapping(text):
    data = yaml.load(text, Loader=Loader)
    if not isinstance(data, dict):
        raise CatalogError("Ожидается YAML-объект")
    return data


def markdown(text):
    match = re.fullmatch(r"---\n(.*?)\n---[ \t]*(?:\n(.*)|$)", text, re.S)
    if not match or not (body := (match[2] or "").strip()):
        raise CatalogError("Markdown требует frontmatter и непустой текст")
    return mapping(match[1]), body


@dataclass
class Source:
    path: str
    kind: str
    text: str
    extra: str | None = None

    @property
    def digest(self):
        return hashlib.sha256((self.text + "\0" + (self.extra or "")).encode()).hexdigest()

    def parse(self):
        body = ""
        if self.path.endswith(".md"):
            data, body = markdown(self.text)
        else:
            data = mapping(self.text)
        if self.kind == "skill":
            name = Path(self.path).parent.name
            if (data.get("name") != name or len(name) > 64
                    or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)):
                raise CatalogError("Имя Skill должно соответствовать имени каталога")
            extension = mapping(self.extra or "")
            if {"name", "description"} & extension.keys():
                raise CatalogError("Имя и описание задаются в SKILL.md")
            data = dict(extension, name=name, description=data.get("description"))
            body = ""
        return MODELS[self.kind].model_validate(data), body


def read_text(root, path):
    if path.resolve() != path or not path.is_relative_to(root):
        raise CatalogError(f"Недопустимый путь {path.name}")
    if path.stat().st_size > 2_000_000:
        raise CatalogError(f"Слишком большой файл {path.name}")
    return path.read_text(encoding="utf-8-sig")


def discover(root):
    folders = [("knowledge/tables", "table", {".yaml", ".yml"}),
               ("knowledge/business-logic", "business-rule", {".yaml", ".yml", ".md"}),
               ("knowledge/domain-context", "domain", {".md"})]
    for folder, kind, extensions in folders:
        base = root / folder
        if not base.is_dir():
            raise CatalogError(f"Отсутствует {folder}")
        for path in sorted(base.rglob("*")):
            if path.suffix.lower() in extensions and path.is_file():
                yield Source(path.relative_to(root).as_posix(), kind, read_text(root, path))
    skills = root / ".opencode/skills"
    if not skills.is_dir():
        raise CatalogError("Отсутствует каталог Skills")
    for path in sorted(skills.glob("*/SKILL.md")):
        yield Source(path.relative_to(root).as_posix(), "skill", read_text(root, path),
                     read_text(root, path.with_name("knowledge.yaml")))
