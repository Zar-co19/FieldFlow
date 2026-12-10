"""Serializable IEC-style PLC project model.

This module establishes the project structure used by the upcoming POU editor.
It deliberately does not claim to be a complete IEC 61131-3 compiler.
"""
from dataclasses import dataclass, field
from pathlib import Path
import json

POU_TYPES = {"PROGRAM", "FUNCTION_BLOCK", "FUNCTION"}

@dataclass
class POU:
    name: str
    pou_type: str = "PROGRAM"
    language: str = "ST"  # ST or LD
    source: str = ""

    def __post_init__(self):
        self.pou_type = self.pou_type.upper()
        self.language = self.language.upper()
        if self.pou_type not in POU_TYPES:
            raise ValueError(f"POU type tidak didukung: {self.pou_type}")
        if self.language not in {"ST", "LD"}:
            raise ValueError(f"Bahasa POU tidak didukung: {self.language}")
        if not self.name or not self.name.replace("_", "").isalnum():
            raise ValueError("Nama POU harus berupa identifier")

@dataclass
class PLCProject:
    name: str = "FieldFlow_Project"
    pous: dict[str, POU] = field(default_factory=dict)
    gvls: dict[str, str] = field(default_factory=dict)
    duts: dict[str, str] = field(default_factory=dict)
    tasks: list[dict] = field(default_factory=lambda: [{"name": "MainTask", "interval_ms": 50, "programs": ["MAIN"]}])

    def add_pou(self, pou: POU):
        if pou.name in self.pous:
            raise ValueError(f"POU sudah ada: {pou.name}")
        self.pous[pou.name] = pou

    def to_dict(self):
        return {
            "schema_version": 1,
            "name": self.name,
            "pous": [vars(p) for p in self.pous.values()],
            "gvls": self.gvls,
            "duts": self.duts,
            "tasks": self.tasks,
        }

    @classmethod
    def from_dict(cls, data):
        if data.get("schema_version") != 1:
            raise ValueError("PLC project schema_version tidak didukung")
        project = cls(name=data.get("name", "FieldFlow_Project"))
        for item in data.get("pous", []):
            project.add_pou(POU(**item))
        project.gvls = dict(data.get("gvls", {}))
        project.duts = dict(data.get("duts", {}))
        project.tasks = list(data.get("tasks", []))
        return project

    def save(self, path):
        Path(path).write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path):
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

@dataclass
class LDNetwork:
    """Initial Ladder rung representation: series contacts feeding one coil."""
    name: str
    contacts: list[dict]
    coil: str

    def to_st(self):
        if not self.contacts:
            raise ValueError("LD network harus memiliki minimal satu contact")
        terms = []
        for contact in self.contacts:
            symbol = str(contact.get("symbol", "")).strip()
            kind = str(contact.get("kind", "NO")).upper()
            if not symbol or not symbol.replace("_", "").isalnum():
                raise ValueError(f"Symbol contact tidak valid: {symbol}")
            if kind not in {"NO", "NC"}:
                raise ValueError(f"Jenis contact tidak didukung: {kind}")
            terms.append(symbol if kind == "NO" else f"NOT {symbol}")
        coil = str(self.coil).strip()
        if not coil or not coil.replace("_", "").isalnum():
            raise ValueError(f"Coil tidak valid: {coil}")
        return f"{coil} := {' AND '.join(terms)};"
