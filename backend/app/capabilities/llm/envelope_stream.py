"""Incremental display-text extraction from streaming envelope output.

The model is instructed to emit a single JSON envelope
(``{"type":"...","result":{...}}``). Raw JSON fragments are meaningless to
chat clients, so this extractor incrementally decodes the ``result.text``
string of a ``markdown`` envelope — or passes through plain-text fallback
output — and yields only the newly available display text for ``delta``
events. Non-markdown envelopes (``table``/``form``/``blocks``) are detected
early and produce no deltas; the client still receives the final persisted
message after ``done``.
"""

import re
from enum import Enum, auto

_ENVELOPE_TYPE_RE = re.compile(r'"type"\s*:\s*"([a-zA-Z]+)"')
_RESULT_RE = re.compile(r'"result"\s*:\s*\{')
_TEXT_KEY_RE = re.compile(r'"text"\s*:\s*"')
_HEX_DIGITS = frozenset("0123456789abcdefABCDEF")

_SIMPLE_ESCAPES = {
    '"': '"',
    "\\": "\\",
    "/": "/",
    "b": "\b",
    "f": "\f",
    "n": "\n",
    "r": "\r",
    "t": "\t",
}

_HIGH_SURROGATE_MIN = 0xD800
_HIGH_SURROGATE_MAX = 0xDBFF
_LOW_SURROGATE_MIN = 0xDC00
_LOW_SURROGATE_MAX = 0xDFFF


class _Mode(Enum):
    UNDETERMINED = auto()
    JSON = auto()
    PLAIN = auto()
    DISABLED = auto()


class EnvelopeDeltaExtractor:
    """Feed the accumulated raw model output; returns new display text.

    ``feed`` is called with the full raw text seen so far (not deltas), so it
    must be cheap to re-invoke: JSON string scanning resumes from a stored
    offset and plain mode only reports the unseen suffix.
    """

    def __init__(self) -> None:
        self._mode = _Mode.UNDETERMINED
        self._emitted = 0
        self._decoded: list[str] = []
        self._decoded_emitted = 0
        self._json_scan = -1
        self._json_done = False

    def feed(self, raw_text: str) -> str:
        if self._mode is _Mode.DISABLED or (
            self._json_done and self._mode is _Mode.JSON
        ):
            return ""
        stripped = raw_text.lstrip()
        if self._mode is _Mode.UNDETERMINED:
            if not stripped:
                return ""
            if stripped.startswith("{"):
                self._mode = _Mode.JSON
            elif stripped.startswith("`"):
                self._mode = _Mode.DISABLED
            else:
                self._mode = _Mode.PLAIN
        if self._mode is _Mode.PLAIN:
            suffix = raw_text[self._emitted :]
            self._emitted = len(raw_text)
            return suffix
        return self._feed_json(raw_text)

    def _feed_json(self, raw_text: str) -> str:
        type_match = _ENVELOPE_TYPE_RE.search(raw_text)
        if type_match is not None and type_match.group(1) != "markdown":
            self._mode = _Mode.DISABLED
            return ""
        result_match = _RESULT_RE.search(raw_text)
        if result_match is None:
            return ""
        text_match = _TEXT_KEY_RE.search(raw_text, result_match.end())
        if text_match is None:
            return ""
        content_start = text_match.end()
        if self._json_scan < 0:
            self._json_scan = content_start
        self._scan_json_string(raw_text)
        if self._json_done:
            self._mode = _Mode.DISABLED
        new_text = "".join(self._decoded[self._decoded_emitted :])
        self._decoded_emitted = len(self._decoded)
        return new_text

    def _scan_json_string(self, raw_text: str) -> None:
        index = self._json_scan
        length = len(raw_text)
        while index < length:
            char = raw_text[index]
            if char == "\\":
                next_index = self._scan_escape(raw_text, index)
                if next_index < 0:
                    break
                index = next_index
                continue
            if char == '"':
                self._json_done = True
                index += 1
                break
            self._decoded.append(char)
            index += 1
        self._json_scan = index

    def _scan_escape(self, raw_text: str, index: int) -> int:
        """Decode the escape starting at ``index``; return next offset or -1."""
        if index + 1 >= len(raw_text):
            return -1
        escaped = raw_text[index + 1]
        if escaped == "u":
            digits = raw_text[index + 2 : index + 6]
            if len(digits) < 4 or any(char not in _HEX_DIGITS for char in digits):
                if len(digits) < 4:
                    return -1
                self._decoded.append("\\u")
                return index + 2
            code_point = int(digits, 16)
            consumed = 6
            if _HIGH_SURROGATE_MIN <= code_point <= _HIGH_SURROGATE_MAX:
                pair = raw_text[index + 6 : index + 12]
                if len(pair) < 6:
                    return -1
                if pair.startswith("\\u") and all(char in _HEX_DIGITS for char in pair[2:]):
                    low = int(pair[2:6], 16)
                    if _LOW_SURROGATE_MIN <= low <= _LOW_SURROGATE_MAX:
                        code_point = 0x10000 + ((code_point - 0xD800) << 10) + (low - 0xDC00)
                        consumed = 12
                if consumed == 6:
                    self._decoded.append("�")
                    return index + consumed
            elif _LOW_SURROGATE_MIN <= code_point <= _LOW_SURROGATE_MAX:
                self._decoded.append("�")
                return index + consumed
            self._decoded.append(chr(code_point))
            return index + consumed
        self._decoded.append(_SIMPLE_ESCAPES.get(escaped, escaped))
        return index + 2
