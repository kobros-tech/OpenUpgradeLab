"""Parse the OpenUpgrade coverage file, an RST grid table (verified format V3).

Rows look like `| |del| name | status | extra |`; the header uses a `+` between its last two cells.
The status column is a human-maintained claim and is never evidence by itself.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

DEL_MARK = "|del|"
NEW_MARK = "|new|"


@dataclass(frozen=True)
class CoverageRow:
    name: str
    status: str
    extra: str
    flag: str  # existing, new or del

    @property
    def claim(self) -> str:
        """Normalized claim: none, nothing_to_do, done, or other:<text>."""
        status = self.status.strip()
        if not status:
            return "none"
        lowered = status.lower()
        if lowered.startswith("nothing to do"):
            return "nothing_to_do"
        if lowered.startswith("done"):
            return "done"
        return f"other:{status}"


def parse_coverage(text: str) -> list[CoverageRow]:
    rows: list[CoverageRow] = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue  # separators, title and directives
        flag = "del" if DEL_MARK in line else "new" if NEW_MARK in line else "existing"
        cells = line.replace(DEL_MARK, "").replace(NEW_MARK, "").split("|")
        if len(cells) < 4:
            continue
        name, status, extra = cells[1].strip(), cells[2].strip(), cells[3].strip()
        if not name or name == "Module":
            continue
        rows.append(CoverageRow(name=name, status=status, extra=extra, flag=flag))
    return rows


def summarize(rows: list[CoverageRow]) -> dict:
    flags = Counter(r.flag for r in rows)
    claims = Counter(r.claim for r in rows if r.flag == "existing")
    return {
        "rows": len(rows),
        "existing": flags["existing"],
        "new": flags["new"],
        "deleted": flags["del"],
        "status_counts": dict(sorted(claims.items())),
    }
