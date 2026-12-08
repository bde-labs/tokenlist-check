from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class Finding:
    index: str
    check_id: str
    severity: str
    message: str


@dataclass
class Report:
    findings: List[Finding] = field(default_factory=list)
    tokens: int = 0

    @property
    def has_error(self) -> bool:
        return any(f.severity == 'error' for f in self.findings)

    def count(self, severity: str) -> int:
        return sum(f.severity == severity for f in self.findings)
