"""Unit tests for incremental envelope delta extraction."""

from app.capabilities.llm.envelope_stream import EnvelopeDeltaExtractor


def feed_all(raw: str, chunk_size: int = 3) -> str:
    extractor = EnvelopeDeltaExtractor()
    emitted: list[str] = []
    for index in range(0, len(raw), chunk_size):
        emitted.append(extractor.feed(raw[: index + chunk_size]))
    emitted.append(extractor.feed(raw))
    return "".join(emitted)


def test_markdown_envelope_streams_decoded_text() -> None:
    payload = '{"type":"markdown","result":{"text":"你好，世界"}}'
    assert feed_all(payload) == "你好，世界"


def test_markdown_envelope_with_escapes() -> None:
    payload = '{"type":"markdown","result":{"text":"第一行\\n第二行 \\"引号\\" \\u0041"}}'
    assert feed_all(payload) == '第一行\n第二行 "引号" A'


def test_markdown_envelope_with_surrogate_pair() -> None:
    payload = '{"type":"markdown","result":{"text":"emoji \\ud83c\\udf83 end"}}'
    assert feed_all(payload) == "emoji 🎃 end"


def test_non_markdown_envelope_produces_no_deltas() -> None:
    payload = '{"type":"table","result":{"columns":["a"],"rows":[["b"]]}}'
    assert feed_all(payload) == ""


def test_blocks_envelope_produces_no_deltas() -> None:
    payload = '{"type":"blocks","result":{"blocks":[{"type":"markdown","text":"内层"}]}}'
    assert feed_all(payload) == ""


def test_plain_text_fallback_streams_raw() -> None:
    assert feed_all("这是一段没有 JSON 包裹的回答") == "这是一段没有 JSON 包裹的回答"


def test_fenced_json_produces_no_deltas() -> None:
    payload = '```json\n{"type":"markdown","result":{"text":"x"}}\n```'
    assert feed_all(payload) == ""


def test_incomplete_escape_waits_for_more_data() -> None:
    extractor = EnvelopeDeltaExtractor()
    prefix = '{"type":"markdown","result":{"text":"abc\\'
    assert extractor.feed(prefix) == "abc"
    assert extractor.feed(prefix + 'n"}}') == "\n"


def test_whitespace_prefix_before_json() -> None:
    payload = '  \n{"type":"markdown","result":{"text":"延迟开始"}}  '
    assert feed_all(payload) == "延迟开始"
