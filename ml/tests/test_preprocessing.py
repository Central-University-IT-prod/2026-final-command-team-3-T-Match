import numpy as np

from src.contracts import TransactionProcessRequest
from src.preprocessing import DataPreprocessor
from src.tokenizer import CharTokenizer


def test_prepare_onnx_inputs_pads_and_truncates() -> None:
    preprocessor = DataPreprocessor(
        tokenizer=CharTokenizer(),
        max_seq_len=3,
        max_char_len=4,
        max_cat_id=54,
        month_pad_id=12,
    )
    request = TransactionProcessRequest(
        user_id="user-1",
        mcc=[5411, 5814, 1111, 2222],
        cat=[2],
        raw_merchants=["ABCD123", "xy"],
        hour=[10, 11],
        dow=[1],
        month=[2, 3, 4, 5],
    )

    inputs = preprocessor.prepare_onnx_inputs(request)

    assert set(inputs) == {"mcc", "cat", "merch_chars", "hour", "dow", "month"}
    assert inputs["mcc"].shape == (1, 3)
    assert inputs["merch_chars"].shape == (1, 3, 4)
    assert inputs["mcc"].dtype == np.int64
    assert inputs["mcc"][0].tolist() == [5411, 5814, 1111]
    assert inputs["cat"][0].tolist() == [2, 0, 0]
    assert inputs["hour"][0].tolist() == [10, 11, 24]
    assert inputs["dow"][0].tolist() == [1, 7, 7]
    assert inputs["month"][0].tolist() == [2, 3, 4]
    assert inputs["merch_chars"][0][2].tolist() == [0, 0, 0, 0]


def test_prepare_onnx_inputs_clamps_legacy_category_ids() -> None:
    preprocessor = DataPreprocessor(
        tokenizer=CharTokenizer(),
        max_seq_len=4,
        max_char_len=4,
        max_cat_id=54,
        month_pad_id=12,
    )
    request = TransactionProcessRequest(
        user_id="user-1",
        cat=[25, 15090, -1, 36],
    )

    inputs = preprocessor.prepare_onnx_inputs(request)

    assert inputs["cat"][0].tolist() == [25, 0, 0, 36]


def test_prepare_onnx_inputs_uses_runtime_month_padding() -> None:
    preprocessor = DataPreprocessor(
        tokenizer=CharTokenizer(),
        max_seq_len=4,
        max_char_len=4,
        max_cat_id=54,
        month_pad_id=12,
    )
    request = TransactionProcessRequest(
        user_id="user-1",
        month=[2],
    )

    inputs = preprocessor.prepare_onnx_inputs(request)

    assert inputs["month"][0].tolist() == [2, 12, 12, 12]
