from pathlib import Path

import numpy as np

from src.contracts import TransactionProcessRequest
from src.embedding import OnnxEmbeddingModel
from src.preprocessing import DataPreprocessor
from src.tokenizer import CharTokenizer

MODEL_PATH = Path(__file__).resolve().parents[1] / "data" / "model.onnx"


def test_service_model_loads_in_onnxruntime() -> None:
    model = OnnxEmbeddingModel(str(MODEL_PATH))

    assert [item.name for item in model.session.get_inputs()] == [
        "mcc",
        "cat",
        "merch_chars",
        "hour",
        "dow",
        "month",
    ]
    assert [item.name for item in model.session.get_outputs()] == ["user_embedding"]


def test_service_model_encodes_preprocessed_request() -> None:
    preprocessor = DataPreprocessor(
        tokenizer=CharTokenizer(),
        max_seq_len=50,
        max_char_len=35,
    )
    request = TransactionProcessRequest(
        user_id="user-1",
        mcc=[5411, 5814],
        cat=[2, 3],
        raw_merchants=["", "Surf Coffee"],
        hour=[10, 18],
        dow=[1, 5],
        month=[2, 2],
    )

    model = OnnxEmbeddingModel(str(MODEL_PATH))
    vector = model.encode(preprocessor.prepare_onnx_inputs(request))

    assert vector.shape == (196,)
    assert vector.dtype == np.float32
    assert np.isfinite(vector).all()
    assert np.isclose(np.linalg.norm(vector), 1.0, atol=1e-5)
