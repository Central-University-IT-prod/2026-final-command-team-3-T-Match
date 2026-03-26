from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


DEFAULT_MAX_CAT_ID = 54
DEFAULT_MONTH_PAD_ID = 12


@dataclass(frozen=True, slots=True)
class RuntimeModelContract:
    max_cat_id: int = DEFAULT_MAX_CAT_ID
    month_pad_id: int = DEFAULT_MONTH_PAD_ID


def load_runtime_model_contract(model_path: str) -> RuntimeModelContract:
    manifest_path = Path(model_path).with_suffix(".manifest.json")
    if not manifest_path.exists():
        return RuntimeModelContract()

    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return RuntimeModelContract()

    runtime_contract = payload.get("runtime_contract", {})
    category_contract = payload.get("category_contract", {})

    max_cat_id = runtime_contract.get("max_cat_id", category_contract.get("max_category_id", DEFAULT_MAX_CAT_ID))
    month_pad_id = runtime_contract.get("month_pad_id", DEFAULT_MONTH_PAD_ID)

    try:
        return RuntimeModelContract(
            max_cat_id=int(max_cat_id),
            month_pad_id=int(month_pad_id),
        )
    except (TypeError, ValueError):
        return RuntimeModelContract()
