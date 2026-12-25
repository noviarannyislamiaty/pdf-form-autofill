"""YAML mapping config: which CSV column (or expression) feeds which PDF field."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

SOURCE_KEYS = ("column", "template", "expr", "value")


class ConfigError(ValueError):
    pass


@dataclass
class FieldSpec:
    name: str
    column: str | None = None
    template: str | None = None
    expr: str | None = None
    value: Any = None
    default: Any = None
    transforms: list = field(default_factory=list)
    required: bool = False
    regex: str | None = None
    max_len: int | None = None
    choices: list[str] | None = None
    regex_message: str | None = None

    @classmethod
    def from_dict(cls, name: str, d: dict | str | None) -> "FieldSpec":
        if d is None:
            d = {"column": name}
        if isinstance(d, str):  # shorthand  `pdf_field: csv_column`
            d = {"column": d}
        if not isinstance(d, dict):
            raise ConfigError(f"field {name!r}: spec must be a mapping or a column name")
        unknown = set(d) - (set(cls.__dataclass_fields__) - {"name"})
        if unknown:
            raise ConfigError(f"field {name!r}: unknown keys {sorted(unknown)}")
        sources = [k for k in SOURCE_KEYS if d.get(k) is not None]
        if len(sources) > 1:
            raise ConfigError(f"field {name!r}: use only one of {SOURCE_KEYS}, got {sources}")
        if not sources:
            d = {**d, "column": name}
        tr = d.get("transforms") or []
        if not isinstance(tr, list):
            raise ConfigError(f"field {name!r}: transforms must be a list")
        return cls(name=name, **{**d, "transforms": tr})


@dataclass
class MappingConfig:
    template: Path
    fields: dict[str, FieldSpec]
    output_name: str = "{row_number}.pdf"
    flatten: bool = False
    key_column: str | None = None
    where: str | None = None
    base_dir: Path = Path(".")
    name: str = "mapping"

    @classmethod
    def from_dict(cls, d: dict, base_dir: str | Path = ".") -> "MappingConfig":
        if not isinstance(d, dict):
            raise ConfigError("mapping file must contain a mapping at the top level")
        if "template" not in d:
            raise ConfigError("mapping needs a 'template' path")
        if not d.get("fields"):
            raise ConfigError("mapping needs at least one entry under 'fields'")
        base_dir = Path(base_dir)
        tpl = Path(d["template"])
        if not tpl.is_absolute():
            tpl = (base_dir / tpl).resolve()
        fields = {str(k): FieldSpec.from_dict(str(k), v) for k, v in d["fields"].items()}
        return cls(
            template=tpl,
            fields=fields,
            output_name=d.get("output_name", "{row_number}.pdf"),
            flatten=bool(d.get("flatten", False)),
            key_column=d.get("key_column"),
            where=d.get("where"),
            base_dir=base_dir,
            name=d.get("name", "mapping"),
        )

    @classmethod
    def load(cls, path: str | Path) -> "MappingConfig":
        path = Path(path)
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
        return cls.from_dict(data, base_dir=path.parent)

    def check_against(self, pdf_fields: dict) -> list[str]:
        """Return config problems: mapped fields that the PDF does not have."""
        return [f"mapping refers to unknown PDF field {n!r}" for n in self.fields if n not in pdf_fields]
