from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from .contracts import TransactionProcessRequest
from .tokenizer import CharTokenizer


class DataPreprocessor:
    def __init__(
        self,
        *,
        tokenizer: CharTokenizer,
        max_seq_len: int,
        max_char_len: int,
        max_cat_id: int = 54,
        month_pad_id: int = 12,
    ) -> None:
        self.tokenizer = tokenizer
        self.max_seq_len = max_seq_len
        self.max_char_len = max_char_len
        self.max_cat_id = max_cat_id
        self.month_pad_id = month_pad_id

    def _pad_0d(self, seq: Sequence[int] | None, pad_value: int) -> list[int]:
        items = list(seq) if seq is not None else []
        return (items[: self.max_seq_len] + [pad_value] * self.max_seq_len)[
            : self.max_seq_len
        ]

    def _sanitize_cat(self, seq: Sequence[int] | None) -> list[int]:
        items = list(seq) if seq is not None else []
        sanitized: list[int] = []
        for item in items[: self.max_seq_len]:
            try:
                value = int(item)
            except (TypeError, ValueError):
                sanitized.append(0)
                continue
            sanitized.append(value if 0 <= value <= self.max_cat_id else 0)
        return sanitized

    def _pad_1d(self, seq_of_lists: Sequence[Sequence[int]] | None) -> list[list[int]]:
        items = list(seq_of_lists) if seq_of_lists is not None else []
        padded = [
            list(encoded[: self.max_char_len])
            + [0] * (self.max_char_len - len(encoded[: self.max_char_len]))
            for encoded in items[: self.max_seq_len]
        ]
        empty = [0] * self.max_char_len
        padded += [empty] * (self.max_seq_len - len(padded))
        return padded

    def prepare_onnx_inputs(
        self, request: TransactionProcessRequest
    ) -> dict[str, np.ndarray]:
        merchant_chars = [
            self.tokenizer.encode(str(item)) for item in request.raw_merchants
        ]
        return {
            "mcc": np.array([self._pad_0d(request.mcc, 0)], dtype=np.int64),
            "cat": np.array(
                [self._pad_0d(self._sanitize_cat(request.cat), 0)], dtype=np.int64
            ),
            "merch_chars": np.array([self._pad_1d(merchant_chars)], dtype=np.int64),
            "hour": np.array([self._pad_0d(request.hour, 24)], dtype=np.int64),
            "dow": np.array([self._pad_0d(request.dow, 7)], dtype=np.int64),
            "month": np.array([self._pad_0d(request.month, self.month_pad_id)], dtype=np.int64),
        }
