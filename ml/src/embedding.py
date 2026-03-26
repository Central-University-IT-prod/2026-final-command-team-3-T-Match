from __future__ import annotations

import numpy as np
import onnxruntime as ort

from .vector_logic import normalize_vector


class OnnxEmbeddingModel:
    def __init__(
        self,
        model_path: str,
        *,
        output_name: str = "user_embedding",
        providers: list[str] | None = None,
    ) -> None:
        self.output_name = output_name
        self.session = ort.InferenceSession(
            model_path,
            providers=providers or ["CPUExecutionProvider"],
        )

    def encode(self, onnx_inputs: dict[str, np.ndarray]) -> np.ndarray:
        outputs = self.session.run([self.output_name], onnx_inputs)
        if not outputs:
            raise RuntimeError("ONNX session returned no outputs")

        vector = np.asarray(outputs[0][0], dtype=np.float32)
        return normalize_vector(vector)
