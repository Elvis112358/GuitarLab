"""Izvori pjesama programa (guitarlab.json)."""
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Source:
    key: str
    name: str
    training: Path
    work: Path
    gt: Path


@dataclass
class Settings:
    sources: list[Source] = field(default_factory=list)
    default_source: str | None = None
