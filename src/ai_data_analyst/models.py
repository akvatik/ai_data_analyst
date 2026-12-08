from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Id = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,95}$")]
Version = Annotated[str, Field(pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")]
Kind = Literal["table", "business-rule", "domain", "skill"]
Status = Literal["draft", "review", "approved", "deprecated", "archived"]
EdgeKind = Literal["uses_table", "uses_rule", "defines_metric", "belongs_to", "contains", "relates_to", "replaces", "contradicts"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Relation(Model):
    kind: EdgeKind
    target: Id
    fields: list[Text] = []


class Revision(Model):
    version: Version
    date: AwareDatetime
    summary: Text


class Metadata(Model):
    id: Id
    type: Kind
    name: Annotated[Text, Field(max_length=128)]
    description: Annotated[Text, Field(max_length=1024)]
    domain: Text
    category: Text | None = None
    tags: list[Text] = []
    aliases: list[Text] = []
    status: Status
    version: Version
    created_at: AwareDatetime
    updated_at: AwareDatetime
    source: Text
    relations: list[Relation] = []
    applicability: list[Text] = []
    history: Annotated[list[Revision], Field(min_length=1)]
    concept: Id | None = None

    @model_validator(mode="after")
    def chronology(self):
        versions = [tuple(map(int, rev.version.split("."))) for rev in self.history]
        dates = [rev.date for rev in self.history]
        if versions != sorted(set(versions)) or self.version != self.history[-1].version:
            raise ValueError("История должна содержать возрастающие версии до текущей включительно")
        if dates != sorted(dates) or self.created_at > dates[0] or dates[-1] > self.updated_at:
            raise ValueError("Нарушена хронология изменений")
        return self


class Column(Model):
    name: Text
    data_type: Text
    nullable: StrictBool
    description: Text


class Table(Metadata):
    type: Literal["table"]
    grain: Text
    data_source: Id
    storage_type: Text
    primary_key: list[Text] = []
    unique_keys: list[list[Text]] = []
    partition_by: list[Text] = []
    columns: Annotated[list[Column], Field(min_length=1)]
    recommendations: list[Text] = []
    constraints: list[Text] = []
    verified_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def column_references(self):
        names = {column.name for column in self.columns}
        keys = [self.primary_key, self.partition_by, *self.unique_keys]
        if len(names) != len(self.columns) or any(set(key) - names or len(set(key)) != len(key) for key in keys):
            raise ValueError("Имена полей должны быть уникальны, ключи должны ссылаться на существующие поля")
        if [] in self.unique_keys:
            raise ValueError("Пустой уникальный ключ")
        return self


class Rule(Metadata):
    type: Literal["business-rule"]
    definition: Text
    algorithm: Text
    metric: Id | None = None
    conditions: list[Text] = []
    exceptions: list[Text] = []
    examples: list[Text] = []


class Domain(Metadata):
    type: Literal["domain"]
    terminology: list[Text] = []
    glossary: dict[Text, Text] = {}
    entities: list[Text] = []
    relationships: list[Text] = []
    processes: list[Text] = []
    tasks: list[Text] = []
    constraints: list[Text] = []


class Skill(Metadata):
    type: Literal["skill"]


MODELS = {"table": Table, "business-rule": Rule, "domain": Domain, "skill": Skill}
