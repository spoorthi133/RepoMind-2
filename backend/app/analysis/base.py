from dataclasses import dataclass, field


@dataclass
class Symbol:
    kind: str
    qualname: str
    file: str
    line_start: int
    line_end: int
    bases: list[str] = field(default_factory=list)


@dataclass
class Call:
    caller: str  # qualname, or "<module>" for top-level code
    callee: str  # bare name as written
    line: int


@dataclass
class FileAnalysis:
    file: str
    language: str
    symbols: list[Symbol] = field(default_factory=list)
    calls: list[Call] = field(default_factory=list)
    imports: list[tuple[str, int]] = field(default_factory=list)  # (module, line)
    error: str | None = None