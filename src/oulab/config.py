"""Transition configuration (design 13.2).

The transition (for example 19.0 to 20.0) is runtime data, never code or a repository directory.
The GitHub token is read only from the GITHUB_TOKEN environment variable and is never logged.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

DEFAULT_COVERAGE_TEMPLATE = "docsource/modules{from_n}0-{to_n}0.rst"

DEFAULT_CONFLICT_CLASSES: dict[str, list[str]] = {
    "generated": ["**/upgrade_analysis.txt", "**/noupdate_changes.xml"],
    "shared": ["openupgrade_framework/**", "openupgrade_scripts/apriori.py"],
    "claim": ["docsource/modules*.rst"],
    "ci": [".github/**"],
    "module_hand": ["openupgrade_scripts/scripts/**"],
}


class ConfigError(ValueError):
    """Invalid or unreadable configuration (exit code 1)."""


class ExternalPolicy(StrEnum):
    ASSUME_UNKNOWN = "assume_unknown"
    REQUIRE_DECLARED = "require_declared"
    IGNORE = "ignore"


class Transition(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_: str = Field(alias="from", pattern=r"^\d+\.\d+$")
    to: str = Field(pattern=r"^\d+\.\d+$")

    @property
    def from_major(self) -> int:
        return int(self.from_.split(".")[0])

    @property
    def to_major(self) -> int:
        return int(self.to.split(".")[0])

    @model_validator(mode="after")
    def _consecutive(self) -> Transition:
        # Upstream migrates from the previous version only; skipping versions is unsupported.
        if self.to_major != self.from_major + 1:
            raise ValueError(
                f"transition {self.from_} to {self.to} must be between consecutive major versions"
            )
        return self

    def expand(self, template: str) -> str:
        """Expand {from}, {to}, {from_n} and {to_n} (major numbers) in a template string."""
        return template.format(
            **{
                "from": self.from_,
                "to": self.to,
                "from_n": self.from_major,
                "to_n": self.to_major,
                "from_major": self.from_major,
                "to_major": self.to_major,
            }
        )


class Upstream(BaseModel):
    repo: str = "OCA/OpenUpgrade"
    target_branch: str = "{to}"
    previous_branch: str = "{from}"


class OdooSource(BaseModel):
    repo: str = "odoo/odoo"
    old_ref: str = "{from}"
    new_ref: str = "{to}"
    extra_addons_paths: list[str] = Field(default_factory=list)


class Tracker(BaseModel):
    title: str = "Migration to version {to}"


class PrScope(BaseModel):
    """PRs in scope for metadata: tracker-listed PRs plus PRs numbered at least min_number.

    When min_number is None the tracker issue number is used, because the PRs of a transition are
    opened after its tracker issue.
    """

    min_number: int | None = Field(default=None, ge=1)


class RunnerProfile(BaseModel):
    python: str | None = None
    postgres: str | None = None
    image: str | None = None


class SourceDump(BaseModel):
    url_or_path: str | None = None
    sha256: str | None = None


class TransitionConfig(BaseModel):
    transition: Transition
    upstream: Upstream = Field(default_factory=Upstream)
    odoo: OdooSource = Field(default_factory=OdooSource)
    coverage_file: str = DEFAULT_COVERAGE_TEMPLATE
    tracker: Tracker = Field(default_factory=Tracker)
    pr_scope: PrScope = Field(default_factory=PrScope)
    artifact_rules: str | None = None
    conflict_classes: dict[str, list[str]] = Field(
        default_factory=lambda: {k: list(v) for k, v in DEFAULT_CONFLICT_CLASSES.items()}
    )
    external_policy: ExternalPolicy = ExternalPolicy.ASSUME_UNKNOWN
    external_declared: list[str] = Field(default_factory=list)
    stale_after_days: int = Field(default=14, ge=1)
    min_n: int = Field(default=3, ge=1)
    carry_forward: bool = False
    runner_profile: RunnerProfile = Field(default_factory=RunnerProfile)
    source_dump: SourceDump = Field(default_factory=SourceDump)

    def coverage_path(self) -> str:
        return self.transition.expand(self.coverage_file)

    def target_branch(self) -> str:
        return self.transition.expand(self.upstream.target_branch)

    def previous_branch(self) -> str:
        return self.transition.expand(self.upstream.previous_branch)

    def tracker_title(self) -> str:
        return self.transition.expand(self.tracker.title)


def load_config(path: Path) -> TransitionConfig:
    """Load and validate a transition configuration file."""
    try:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(f"cannot read configuration {path}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ConfigError(f"invalid YAML in {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"configuration {path} must be a mapping")
    try:
        return TransitionConfig.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"invalid configuration {path}: {exc}") from exc


class SecretToken:
    """A credential that never reveals itself in repr, str or logs."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return "SecretToken(***)"

    __str__ = __repr__


def github_token(env: Mapping[str, str] | None = None) -> SecretToken | None:
    """Return the GitHub token from GITHUB_TOKEN, or None for anonymous mode.

    Basic Git operations never require a token (design 7.5); anonymous mode degrades explicitly.
    """
    source = os.environ if env is None else env
    value = source.get("GITHUB_TOKEN", "").strip()
    return SecretToken(value) if value else None
