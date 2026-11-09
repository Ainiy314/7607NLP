"""Shared text helpers. Token counts use tiktoken cl100k_base as a uniform proxy;
actual API prompt tokens are taken from the ledger instead."""
from __future__ import annotations

try:
    import tiktoken

    _ENC = tiktoken.get_encoding("cl100k_base")

    def count_tokens(text: str) -> int:
        return len(_ENC.encode(text))
except Exception:  # pragma: no cover
    def count_tokens(text: str) -> int:
        return len(text) // 4
