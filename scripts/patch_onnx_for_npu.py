from __future__ import annotations

from pathlib import Path

import numpy as np
import onnx
from onnx import helper, numpy_helper

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"


def patch_model(src: Path, dst: Path) -> None:
    model = onnx.load(str(src))
    graph = model.graph

    # Fix dynamic batch_size -> 1 for static NPU/GPU compilation
    for vi in list(graph.input) + list(graph.output):
        t = vi.type.tensor_type
        if t.HasField("shape") and len(t.shape.dim) > 0:
            d0 = t.shape.dim[0]
            if d0.dim_param or d0.dim_value <= 0:
                d0.ClearField("dim_param")
                d0.dim_value = 1

    init_map = {init.name: init for init in graph.initializer}
    new_nodes = []
    replaced = 0

    for node in graph.node:
        if node.op_type == "Einsum":
            eq = ""
            for attr in node.attribute:
                if attr.name == "equation":
                    eq = attr.s.decode("utf-8").replace(" ", "")
            if eq == "bhi,oi->bho" and len(node.input) == 2 and len(node.output) == 1:
                a_name, b_name = node.input[0], node.input[1]
                out_name = node.output[0]
                bt_name = f"{node.name}_bt"
                if b_name in init_map:
                    w = numpy_helper.to_array(init_map[b_name])
                    wt = np.ascontiguousarray(w.T)
                    graph.initializer.append(numpy_helper.from_array(wt, name=bt_name))
                else:
                    new_nodes.append(
                        helper.make_node(
                            "Transpose",
                            inputs=[b_name],
                            outputs=[bt_name],
                            name=f"{node.name}_transpose",
                            perm=[1, 0],
                        )
                    )
                new_nodes.append(
                    helper.make_node(
                        "MatMul",
                        inputs=[a_name, bt_name],
                        outputs=[out_name],
                        name=f"{node.name}_matmul",
                    )
                )
                replaced += 1
                continue
        new_nodes.append(node)

    del graph.node[:]
    graph.node.extend(new_nodes)

    onnx.checker.check_model(model)
    onnx.save(model, str(dst))
    print(f"[OK] Patched {replaced} Einsum(bhi,oi->bho) nodes -> Transpose+MatMul, saved to {dst}")


if __name__ == "__main__":
    patch_model(MODELS_DIR / "maia3-5m.fp32.onnx", MODELS_DIR / "maia3-5m.fp32.qnn.onnx")
