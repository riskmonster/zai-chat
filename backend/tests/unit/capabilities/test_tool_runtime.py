"""Unit tests for the declarative tool routing runtime."""

import asyncio
from collections.abc import Mapping
from dataclasses import replace
from typing import cast
from uuid import uuid4

import pytest

import app.capabilities.tools.runtime.dispatcher as runtime_module
from app.capabilities.tools.base import ToolContext, ToolResult
from app.capabilities.tools.runtime import (
    RouteConfigError,
    RouteTableSnapshot,
    ToolRegistry,
    compile_route_table,
    dispatch_run_tools,
    resolve_args,
    resolve_template,
)
from app.core.events import RunEventPublisher


def _ctx(**overrides: object) -> ToolContext:
    ctx = ToolContext(
        run_id=uuid4(),
        assistant_message_id=uuid4(),
        user_id=uuid4(),
        question="如何使用 FastAPI 的依赖注入？",
        skill_id="context7-docs",
        sub_skill_id=None,
        params={},
        request_id="req-1",
    )
    return replace(ctx, **overrides)


class _FakeTool:
    tool_id = "context7.query_docs"
    version = "test"
    timeout_seconds = 5.0

    def __init__(self, result: ToolResult | None = None) -> None:
        self.calls: list[tuple[ToolContext, dict[str, object]]] = []
        self._result = result or ToolResult(note="文档内容", summary={"chars": 4})

    async def invoke(
        self,
        ctx: ToolContext,
        args: Mapping[str, object],
    ) -> ToolResult:
        self.calls.append((ctx, dict(args)))
        return self._result

    async def aclose(self) -> None:
        return


class _CollectingPublisher:
    def __init__(self) -> None:
        self.events: list[dict[str, object]] = []

    async def publish(self, **kwargs: object) -> None:
        self.events.append(kwargs)


@pytest.fixture(autouse=True)
def _skip_invocation_persistence(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _noop(**kwargs: object) -> None:
        return

    monkeypatch.setattr(runtime_module, "_record_invocation", _noop)


VALID_RULES = """
version: 1
rules:
  - id: docs
    when:
      skill_in: [context7-docs]
    then:
      - invoke:
          tool: context7.query_docs
          args:
            query: "{{question}}"
          note_template: "摘录：\\n{{result}}"
"""


def test_compile_route_table_builds_rules() -> None:
    rules = compile_route_table(VALID_RULES, source="test")
    assert len(rules) == 1
    assert rules[0].rule_id == "docs"
    assert len(rules[0].actions) == 1
    action = rules[0].actions[0]
    assert action.tool_id == "context7.query_docs"
    assert action.args == {"query": "{{question}}"}


@pytest.mark.parametrize(
    "text",
    [
        "rules: []\nversion: 2\n",
        "rules:\n  - id: Bad_ID!\n    when: {skill_in: [chat]}\n    then: []\n",
        "rules:\n  - id: dup\n    when: {skill_in: [chat]}\n    then: [{invoke: {tool: t}}]\n"
        "  - id: dup\n    when: {skill_in: [chat]}\n    then: [{invoke: {tool: t}}]\n",
        "rules:\n  - id: bad-op\n    when: {unknown_op: 1}\n    then: [{invoke: {tool: t}}]\n",
        "rules:\n  - id: bad-regex\n"
        "    when: {keyword_any: ['[']}\n"
        "    then: [{invoke: {tool: t}}]\n",
        "rules:\n  - id: bad-action\n    when: {skill_in: [chat]}\n    then: [{call: {tool: t}}]\n",
    ],
)
def test_compile_route_table_rejects_invalid(text: str) -> None:
    with pytest.raises(RouteConfigError):
        compile_route_table(text, source="test")


def test_condition_operators() -> None:
    ctx = _ctx(skill_id="wear", params={"budget": 500})

    def match(when: str) -> bool:
        rules = compile_route_table(
            "version: 1\nrules:\n"
            "  - id: t\n"
            f"    when: {when}\n"
            "    then: [{invoke: {tool: t}}]\n",
            source="test",
        )
        return rules[0].when.matches(ctx)

    assert match("{skill_in: [wear, food]}") is True
    assert match("{skill_in: [chat]}") is False
    assert match("{param_exists: budget}") is True
    assert match("{param_exists: missing}") is False
    assert match("{param_eq: {budget: 500}}") is True
    assert match("{param_eq: {budget: 100}}") is False
    assert match('{keyword_any: ["用法", "api"]}') is False
    assert match('{keyword_any: ["FastAPI"]}') is True
    assert match("{any: [{skill_in: [chat]}, {param_exists: budget}]}") is True
    assert match("{all: [{skill_in: [wear]}, {param_exists: budget}]}") is True
    assert match("{not: {skill_in: [wear]}}") is False
    assert match("{sub_skill_is: null}") is True


def test_resolve_template() -> None:
    ctx = _ctx(params={"library_hint": "fastapi"})
    assert resolve_template("{{question}}", ctx) == ctx.question
    assert resolve_template("库: {{params.library_hint}}", ctx) == "库: fastapi"
    assert resolve_template("{{params.missing}}", ctx) is None
    assert resolve_template("{{unknown}}", ctx) is None
    assert resolve_template(42, ctx) == 42
    assert resolve_template("plain", ctx) == "plain"


def test_resolve_args_drops_none() -> None:
    ctx = _ctx(params={"library_hint": "x"})
    resolved = resolve_args(
        {"query": "{{question}}", "hint": "{{params.library_hint}}", "opt": "{{params.nope}}"},
        ctx,
    )
    assert resolved == {"query": ctx.question, "hint": "x"}


@pytest.mark.asyncio
async def test_dispatch_invokes_matched_tool_and_templates_note() -> None:
    tool = _FakeTool()
    registry = ToolRegistry([tool])
    publisher = _CollectingPublisher()

    result = await dispatch_run_tools(
        _ctx(),
        registry=registry,
        publisher=cast("RunEventPublisher", publisher),
    )

    assert len(tool.calls) == 1
    _, args = tool.calls[0]
    assert args["query"] == "如何使用 FastAPI 的依赖注入？"
    assert result.notes == ["以下是相关技术文档摘录，请据此回答：\n\n文档内容"]
    assert result.direct_answer is None
    assert len(publisher.events) == 1
    data = publisher.events[0]["data"]
    assert isinstance(data, dict)
    assert data["status"] == "succeeded"
    assert data["tool"] == "context7.query_docs"


@pytest.mark.asyncio
async def test_dispatch_skips_when_skill_not_allowed() -> None:
    tool = _FakeTool()
    registry = ToolRegistry([tool])
    publisher = _CollectingPublisher()

    result = await dispatch_run_tools(
        _ctx(skill_id="food", params={"library_hint": "fastapi"}),
        registry=registry,
        publisher=cast("RunEventPublisher", publisher),
    )

    assert tool.calls == []
    assert result.notes == []
    assert result.direct_answer is None
    assert publisher.events[0]["data"]["code"] == "TOOL_NOT_ALLOWED"  # type: ignore[index]


@pytest.mark.asyncio
async def test_dispatch_failed_tool_returns_error_note() -> None:
    tool = _FakeTool(
        ToolResult(
            note=None,
            status="failed",
            error_code="CONTEXT7_UNAVAILABLE",
            summary={"code": "CONTEXT7_UNAVAILABLE"},
        )
    )
    registry = ToolRegistry([tool])
    publisher = _CollectingPublisher()

    result = await dispatch_run_tools(
        _ctx(),
        registry=registry,
        publisher=cast("RunEventPublisher", publisher),
    )

    assert result.notes == ["文档检索服务暂时不可用，以下回答不包含最新文档依据。"]
    assert result.direct_answer is None
    data = publisher.events[0]["data"]
    assert isinstance(data, dict)
    assert data["status"] == "failed"
    assert data["code"] == "CONTEXT7_UNAVAILABLE"


@pytest.mark.asyncio
async def test_dispatch_tool_timeout() -> None:
    class _SlowTool(_FakeTool):
        timeout_seconds = 0.01

        async def invoke(self, ctx: ToolContext, args: Mapping[str, object]) -> ToolResult:
            await asyncio.sleep(1)
            return ToolResult(note="late")

    registry = ToolRegistry([_SlowTool()])
    publisher = _CollectingPublisher()

    result = await dispatch_run_tools(
        _ctx(),
        registry=registry,
        publisher=cast("RunEventPublisher", publisher),
    )

    assert result.notes == ["文档检索服务暂时不可用，以下回答不包含最新文档依据。"]
    assert result.direct_answer is None
    data = publisher.events[0]["data"]
    assert isinstance(data, dict)
    assert data["code"] == "TOOL_TIMEOUT"


def test_converge_tool_notes_dedupes_and_truncates(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    import app.capabilities.tools.runtime.dispatcher as rt

    monkeypatch.setattr(
        rt,
        "get_settings",
        lambda: SimpleNamespace(tool_note_max_chars=10, tool_notes_total_chars=100),
    )
    notes = rt.converge_tool_notes(
        [
            ("tool.a", "x" * 50),
            ("tool.a", "duplicate"),
            ("tool.b", "short"),
        ]
    )
    assert len(notes) == 2
    assert notes[0].endswith("…[已截断]")
    assert notes[1] == "short"


def test_converge_tool_notes_budget_drops_tail(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    import app.capabilities.tools.runtime.dispatcher as rt

    monkeypatch.setattr(
        rt,
        "get_settings",
        lambda: SimpleNamespace(tool_note_max_chars=1000, tool_notes_total_chars=25),
    )
    notes = rt.converge_tool_notes(
        [("tool.a", "a" * 10), ("tool.b", "b" * 10), ("tool.c", "c" * 10)]
    )
    assert notes == ["a" * 10, "b" * 10]


def test_compile_invoke_direct_flag() -> None:
    rules = compile_route_table(
        "version: 1\n"
        "rules:\n"
        "  - id: direct\n"
        "    when: {skill_in: [chat]}\n"
        "    then: [{invoke: {tool: t, direct: true}}]\n",
        source="test",
    )
    assert rules[0].actions[0].direct is True


DIRECT_RULES = """
version: 1
rules:
  - id: direct-answer
    when:
      all:
        - skill_in: [chat]
        - param_eq: {direct_lookup: true}
    then:
      - invoke:
          tool: profile.get_user_profile
          args:
            query: "{{params.lookup_query}} {{question}}"
          direct: true
          error_note: "资料查询暂时不可用，请稍后再试。"
"""


def _use_direct_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    snapshot = RouteTableSnapshot(rules=compile_route_table(DIRECT_RULES, source="test"))
    monkeypatch.setattr(runtime_module, "get_route_table", lambda: snapshot)


@pytest.mark.asyncio
async def test_dispatch_direct_action_returns_direct_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _use_direct_rules(monkeypatch)
    tool = _FakeTool()
    tool.tool_id = "profile.get_user_profile"
    registry = ToolRegistry([tool])
    publisher = _CollectingPublisher()

    result = await dispatch_run_tools(
        _ctx(
            skill_id="chat",
            sub_skill_id="chat-companion",
            params={"direct_lookup": True, "lookup_query": "profile"},
            question="请介绍一下我自己",
        ),
        registry=registry,
        publisher=cast("RunEventPublisher", publisher),
    )

    assert result.direct_answer == "文档内容"
    assert result.notes == []
    assert len(tool.calls) == 1
    _, args = tool.calls[0]
    assert args["query"] == "profile 请介绍一下我自己"


LITERATURE_RULES = """
version: 1
rules:
  - id: literature-corpus
    when:
      skill_in: [literature]
    then:
      - invoke:
          tool: corpus.read_discipline_documents
          args:
            discipline: "{{params.discipline}}"
            lang: "{{params.lang}}"
            query: "{{question}}"
          note_template: "语料库片段:\\n{{result}}"
          error_note: "本地语料库暂时不可用"
"""


def _use_literature_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    snapshot = RouteTableSnapshot(
        rules=compile_route_table(LITERATURE_RULES, source="test")
    )
    monkeypatch.setattr(runtime_module, "get_route_table", lambda: snapshot)


@pytest.mark.asyncio
async def test_dispatch_literature_corpus_templates_params(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _use_literature_rules(monkeypatch)
    tool = _FakeTool()
    tool.tool_id = "corpus.read_discipline_documents"
    registry = ToolRegistry([tool])
    publisher = _CollectingPublisher()

    result = await dispatch_run_tools(
        _ctx(
            skill_id="literature",
            sub_skill_id="translate-clinical",
            params={"discipline": "内科学", "lang": "日本語"},
            question="高血压的诊断标准是什么",
        ),
        registry=registry,
        publisher=cast("RunEventPublisher", publisher),
    )

    assert len(tool.calls) == 1
    _, args = tool.calls[0]
    assert args == {
        "discipline": "内科学",
        "lang": "日本語",
        "query": "高血压的诊断标准是什么",
    }
    assert result.notes == ["语料库片段:\n文档内容"]
    assert result.direct_answer is None


@pytest.mark.asyncio
async def test_dispatch_literature_corpus_empty_params_still_invokes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """discipline/lang unset resolve to empty strings; the tool itself
    returns the discipline listing so the LLM can ask the user to pick."""
    _use_literature_rules(monkeypatch)
    tool = _FakeTool()
    tool.tool_id = "corpus.read_discipline_documents"
    registry = ToolRegistry([tool])
    publisher = _CollectingPublisher()

    await dispatch_run_tools(
        _ctx(skill_id="literature", params={}),
        registry=registry,
        publisher=cast("RunEventPublisher", publisher),
    )

    assert len(tool.calls) == 1
    _, args = tool.calls[0]
    # Unset params resolve to None and are dropped; MCP tool defaults apply.
    assert "discipline" not in args
    assert "lang" not in args
    assert args["query"] == "如何使用 FastAPI 的依赖注入？"


def test_real_route_table_literature_corpus_rule() -> None:
    """The shipped rules.yaml must wire literature -> corpus tool with the
    deterministic discipline/lang/query arg contract."""
    from app.capabilities.tools.runtime.rules import RULES_PATH, load_route_table

    snapshot = load_route_table(RULES_PATH)
    rule = next(r for r in snapshot.rules if r.rule_id == "literature-corpus")
    assert len(rule.actions) == 1
    action = rule.actions[0]
    assert action.tool_id == "corpus.read_discipline_documents"
    assert action.direct is False
    assert action.args == {
        "discipline": "{{params.discipline}}",
        "lang": "{{params.lang}}",
        "query": "{{question}}",
    }
    assert rule.when.matches(_ctx(skill_id="literature"))
    assert not rule.when.matches(_ctx(skill_id="chat"))
    assert not rule.when.matches(_ctx(skill_id="food"))


@pytest.mark.asyncio
async def test_dispatch_direct_action_failure_returns_error_note(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _use_direct_rules(monkeypatch)
    tool = _FakeTool(
        ToolResult(note=None, status="failed", error_code="TOOL_INVOKE_FAILED")
    )
    tool.tool_id = "profile.get_user_profile"
    registry = ToolRegistry([tool])
    publisher = _CollectingPublisher()

    result = await dispatch_run_tools(
        _ctx(
            skill_id="chat",
            sub_skill_id="chat-companion",
            params={"direct_lookup": True},
            question="普通问答",
        ),
        registry=registry,
        publisher=cast("RunEventPublisher", publisher),
    )

    assert result.direct_answer == "资料查询暂时不可用，请稍后再试。"
    assert result.notes == []
