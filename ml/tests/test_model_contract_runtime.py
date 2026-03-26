from pathlib import Path

from src.model_contract import load_runtime_model_contract


def test_runtime_model_contract_loads_sidecar_manifest() -> None:
    model_path = Path(__file__).resolve().parents[1] / "data" / "model.onnx"

    contract = load_runtime_model_contract(str(model_path))

    assert contract.max_cat_id == 54
    assert contract.month_pad_id == 12
