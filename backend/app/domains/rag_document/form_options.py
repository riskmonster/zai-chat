"""Dynamic option resolvers for skill collect-form ``options_from`` sources.

Resolvers take a plain selections mapping (skill params already chosen by the
user, or ancestor picks inside a cascade picker) and return option strings.
They are evaluated lazily — at form-emit time for flat ``select`` fields via
:func:`app.domains.chat.generation.sop.collect_form_for_run`, and per level
through ``POST /api/v1/form-options`` for ``cascade`` fields — so cascaded
selections (e.g. corpus discipline → document) stay deterministic instead of
being frozen into ``skill.yaml``.
"""

from collections.abc import Callable, Mapping

from app.domains.rag_document import catalog
from app.domains.rag_document.catalog import DocumentSpec

# Skill params carry display values (中文/日本語); the corpus registry uses
# normalized layer codes (zh/ja). Unknown values fall back to the unfiltered
# layer. ``其他`` is a registry bucket without a params_schema enum member,
# so it is never offered as a selectable discipline.
PARAM_LANG_TO_CODE = {"中文": "zh", "日本語": "ja"}
_EXCLUDED_DISCIPLINES = frozenset({"其他"})

_KIND_LABELS = {
    "textbook": "教材",
    "guideline": "指南",
    "paper": "论文",
    "drug-label": "药品说明书",
    "surveillance": "监测资料",
    "wiki": "百科",
    "other": "其他",
}

OptionsResolver = Callable[[Mapping[str, object]], list[str]]


def _param_lang_code(params: Mapping[str, object]) -> str | None:
    value = params.get("lang")
    if not isinstance(value, str):
        return None
    return PARAM_LANG_TO_CODE.get(value)


def resolve_corpus_disciplines(params: Mapping[str, object]) -> list[str]:
    """Discipline names that own at least one catalog item in the chosen lang."""
    lang = _param_lang_code(params)
    names: list[str] = []
    for group in catalog.corpus_catalog():
        if group.name in _EXCLUDED_DISCIPLINES:
            continue
        if lang is None or any(spec.lang == lang for spec in group.items):
            names.append(group.name)
    return names


def _document_option(spec: DocumentSpec) -> str:
    meta = _KIND_LABELS.get(spec.kind, spec.kind)
    if spec.year is not None:
        meta = f"{meta}·{spec.year}"
    return f"{spec.book_title}（{meta}）"


def resolve_corpus_documents(params: Mapping[str, object]) -> list[str]:
    """Document options for the chosen ``discipline`` (+ ``lang`` when set)."""
    discipline = params.get("discipline")
    if not isinstance(discipline, str) or not discipline.strip():
        return []
    lang = _param_lang_code(params)
    for group in catalog.corpus_catalog():
        if group.name != discipline:
            continue
        options = [
            _document_option(spec)
            for spec in group.items
            if lang is None or spec.lang == lang
        ]
        return list(dict.fromkeys(options))
    return []


# ``options_from`` sources shared by SOP emit-time resolution (flat select
# fields) and the lazy ``POST /api/v1/form-options`` endpoint (cascade levels).
FORM_OPTIONS_RESOLVERS: dict[str, OptionsResolver] = {
    "corpus.disciplines": resolve_corpus_disciplines,
    "corpus.documents": resolve_corpus_documents,
}


def resolve_form_options(source: str, selections: Mapping[str, object]) -> list[str]:
    """Resolve one ``options_from`` source against caller-provided selections."""
    resolver = FORM_OPTIONS_RESOLVERS.get(source)
    if resolver is None:
        raise KeyError(source)
    return resolver(selections)
