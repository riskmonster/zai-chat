"""Declarative route rules: rules.yaml AST, compile and hot-reload cache."""

import logging
import re
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, cast

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.capabilities.tools.base import ToolContext

logger = logging.getLogger(__name__)

RULES_PATH = Path(__file__).resolve().parents[4] / "config" / "tools" / "rules.yaml"

MAX_RULES = 100
MAX_KEYWORD_PATTERNS = 50


class RouteConfigError(ValueError):
    """Raised when rules.yaml is malformed."""


# ---------------------------------------------------------------------------
# Condition AST
# ---------------------------------------------------------------------------


class Condition(Protocol):
    def matches(self, ctx: ToolContext) -> bool: ...


@dataclass(frozen=True, slots=True)
class AllOf:
    children: tuple[Condition, ...]

    def matches(self, ctx: ToolContext) -> bool:
        return all(child.matches(ctx) for child in self.children)


@dataclass(frozen=True, slots=True)
class AnyOf:
    children: tuple[Condition, ...]

    def matches(self, ctx: ToolContext) -> bool:
        return any(child.matches(ctx) for child in self.children)


@dataclass(frozen=True, slots=True)
class NotOf:
    child: Condition

    def matches(self, ctx: ToolContext) -> bool:
        return not self.child.matches(ctx)


@dataclass(frozen=True, slots=True)
class SkillIn:
    skill_ids: frozenset[str]

    def matches(self, ctx: ToolContext) -> bool:
        return ctx.skill_id in self.skill_ids


@dataclass(frozen=True, slots=True)
class SubSkillIs:
    sub_skill_id: str | None

    def matches(self, ctx: ToolContext) -> bool:
        return ctx.sub_skill_id == self.sub_skill_id


@dataclass(frozen=True, slots=True)
class ParamExists:
    key: str

    def matches(self, ctx: ToolContext) -> bool:
        return self.key in ctx.params


@dataclass(frozen=True, slots=True)
class ParamEq:
    key: str
    value: object

    def matches(self, ctx: ToolContext) -> bool:
        return ctx.params.get(self.key) == self.value


@dataclass(frozen=True, slots=True)
class KeywordAny:
    patterns: tuple[re.Pattern[str], ...]

    def matches(self, ctx: ToolContext) -> bool:
        return any(pattern.search(ctx.question) for pattern in self.patterns)


def _compile_condition(raw: object, *, source: str) -> Condition:
    if not isinstance(raw, dict):
        raise RouteConfigError(f"{source}: 'when' must be a mapping")
    raw_map = cast("dict[str, object]", raw)
    if len(raw_map) != 1:
        raise RouteConfigError(f"{source}: condition must have exactly one operator")
    op, value = next(iter(raw_map.items()))
    child_source = f"{source}.{op}"
    if op == "all":
        children = _compile_condition_list(value, source=child_source)
        return AllOf(children=tuple(children))
    if op == "any":
        children = _compile_condition_list(value, source=child_source)
        return AnyOf(children=tuple(children))
    if op == "not":
        return NotOf(child=_compile_condition(value, source=child_source))
    if op == "skill_in":
        items = cast("list[object]", value) if isinstance(value, list) else []
        if not items or not all(isinstance(item, str) for item in items):
            raise RouteConfigError(f"{child_source}: expected list of skill ids")
        return SkillIn(skill_ids=frozenset(cast("list[str]", items)))
    if op == "sub_skill_is":
        if value is not None and not isinstance(value, str):
            raise RouteConfigError(f"{child_source}: expected string or null")
        return SubSkillIs(sub_skill_id=value)
    if op == "param_exists":
        if not isinstance(value, str):
            raise RouteConfigError(f"{child_source}: expected param key string")
        return ParamExists(key=value)
    if op == "param_eq":
        mapping = cast("dict[str, object]", value) if isinstance(value, dict) else {}
        if len(mapping) != 1:
            raise RouteConfigError(f"{child_source}: expected {{key: value}} mapping")
        key, expected = next(iter(mapping.items()))
        return ParamEq(key=key, value=expected)
    if op == "keyword_any":
        items = cast("list[object]", value) if isinstance(value, list) else []
        if not items:
            raise RouteConfigError(f"{child_source}: expected non-empty pattern list")
        if len(items) > MAX_KEYWORD_PATTERNS:
            raise RouteConfigError(f"{child_source}: too many patterns")
        patterns: list[re.Pattern[str]] = []
        for item in items:
            if not isinstance(item, str):
                raise RouteConfigError(f"{child_source}: patterns must be strings")
            try:
                patterns.append(re.compile(item))
            except re.error as error:
                raise RouteConfigError(f"{child_source}: bad regex {item!r}") from error
        return KeywordAny(patterns=tuple(patterns))
    raise RouteConfigError(f"{source}: unknown condition operator {op!r}")


def _compile_condition_list(raw: object, *, source: str) -> list[Condition]:
    if not isinstance(raw, list) or not raw:
        raise RouteConfigError(f"{source}: expected non-empty condition list")
    return [
        _compile_condition(item, source=f"{source}[{index}]")
        for index, item in enumerate(cast("list[object]", raw))
    ]


def compile_condition(raw: object, *, source: str) -> Condition:
    """Compile one condition AST node.

    Shared by route rules and skill ``sop`` ``when`` clauses so both layers
    use the exact same operator semantics (``all``/``any``/``not``/
    ``param_exists``/``param_eq``/``keyword_any``/``skill_in``/
    ``sub_skill_is``).
    """
    return _compile_condition(raw, source=source)


# ---------------------------------------------------------------------------
# Action AST + rule schema
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class InvokeAction:
    tool_id: str
    args: Mapping[str, object]
    note_template: str | None
    error_note: str | None
    direct: bool = False


@dataclass(frozen=True, slots=True)
class RouteRule:
    rule_id: str
    description: str
    when: Condition
    actions: tuple[InvokeAction, ...]


class InvokeSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: str = Field(min_length=1, max_length=128)
    args: dict[str, object] = Field(default_factory=dict)
    note_template: str | None = Field(default=None, max_length=4000)
    error_note: str | None = Field(default=None, max_length=2000)
    direct: bool = False


class RuleSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")
    description: str = Field(default="", max_length=500)
    enabled: bool = True
    when: dict[str, object]
    then: list[dict[str, object]] = Field(min_length=1)


class RouteTableSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Literal[1] = 1
    rules: list[RuleSpec] = []


def _compile_actions(raw: object, *, source: str) -> tuple[InvokeAction, ...]:
    if not isinstance(raw, list):
        raise RouteConfigError(f"{source}: 'then' must be a list")
    actions: list[InvokeAction] = []
    for index, item in enumerate(cast("list[object]", raw)):
        item_source = f"{source}.then[{index}]"
        if not isinstance(item, dict) or set(cast("dict[str, object]", item)) != {"invoke"}:
            raise RouteConfigError(f"{item_source}: action must be an 'invoke' mapping")
        try:
            spec = InvokeSpec.model_validate(cast("dict[str, object]", item)["invoke"])
        except ValidationError as error:
            raise RouteConfigError(f"{item_source}: invalid invoke spec: {error}") from error
        actions.append(
            InvokeAction(
                tool_id=spec.tool,
                args=spec.args,
                note_template=spec.note_template,
                error_note=spec.error_note,
                direct=spec.direct,
            )
        )
    return tuple(actions)


def compile_route_table(text: str, *, source: str) -> tuple[RouteRule, ...]:
    raw = cast("object", yaml.safe_load(text) or {})
    if not isinstance(raw, dict):
        raise RouteConfigError(f"{source}: top-level must be a mapping")
    raw_map = {
        key: value
        for key, value in cast("dict[str, object]", raw).items()
        if not key.startswith("x-")
    }
    try:
        spec = RouteTableSpec.model_validate(raw_map)
    except ValidationError as error:
        raise RouteConfigError(f"{source}: invalid rules: {error}") from error
    if len(spec.rules) > MAX_RULES:
        raise RouteConfigError(f"{source}: too many rules (max {MAX_RULES})")
    rules: list[RouteRule] = []
    seen: set[str] = set()
    for rule in spec.rules:
        rule_source = f"{source}.rules[{rule.id}]"
        if rule.id in seen:
            raise RouteConfigError(f"{rule_source}: duplicate rule id")
        seen.add(rule.id)
        rules.append(
            RouteRule(
                rule_id=rule.id,
                description=rule.description,
                when=_compile_condition(rule.when, source=f"{rule_source}.when"),
                actions=_compile_actions(rule.then, source=rule_source),
            )
        )
    return tuple(rules)


@dataclass(frozen=True, slots=True)
class RouteTableSnapshot:
    rules: tuple[RouteRule, ...]


def load_route_table(path: Path) -> RouteTableSnapshot:
    text = path.read_text(encoding="utf-8")
    return RouteTableSnapshot(rules=compile_route_table(text, source=str(path)))


class RouteTableCache:
    """mtime hot-reload cache; keeps the last good table on failure."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._stamp: tuple[int, int] | None = None
        self._snapshot: RouteTableSnapshot | None = None

    def snapshot(self) -> RouteTableSnapshot:
        with self._lock:
            try:
                stat = self._path.stat()
            except OSError:
                if self._snapshot is None:
                    raise
                logger.exception("route table unreadable, keeping previous: %s", self._path)
                return self._snapshot
            stamp = (stat.st_mtime_ns, stat.st_size)
            if self._snapshot is not None and self._stamp == stamp:
                return self._snapshot
            try:
                snapshot = load_route_table(self._path)
            except Exception:
                if self._snapshot is None:
                    raise
                logger.exception(
                    "route table reload failed, keeping previous: %s",
                    self._path,
                )
                return self._snapshot
            self._snapshot = snapshot
            self._stamp = stamp
            logger.info("route table loaded: %d rules", len(snapshot.rules))
            return snapshot


_route_table = RouteTableCache(RULES_PATH)


def get_route_table() -> RouteTableSnapshot:
    return _route_table.snapshot()


# ---------------------------------------------------------------------------
# Template resolution
# ---------------------------------------------------------------------------


