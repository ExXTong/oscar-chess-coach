from __future__ import annotations

import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"


def surgery_maia3(src: Path, dst: Path) -> None:
    model = onnx.load(str(src))
    graph = model.graph

    # 1. Fix dynamic batch_size -> 1 on graph inputs & outputs
    for vi in list(graph.input) + list(graph.output):
        t = vi.type.tensor_type
        if t.HasField("shape") and len(t.shape.dim) > 0:
            d0 = t.shape.dim[0]
            if d0.dim_param or d0.dim_value <= 0:
                d0.ClearField("dim_param")
                d0.dim_value = 1

    init_map = {init.name: init for init in graph.initializer}

    # Shared static constants for our clean 4D MHA blocks
    def add_const_i64(name: str, vals: list[int]) -> str:
        if name not in init_map:
            t = numpy_helper.from_array(np.array(vals, dtype=np.int64), name=name)
            graph.initializer.append(t)
            init_map[name] = t
        return name

    def add_const_float(name: str, val: float, dtype: np.dtype) -> str:
        if name not in init_map:
            t = numpy_helper.from_array(np.array(val, dtype=dtype), name=name)
            graph.initializer.append(t)
            init_map[name] = t
        return name

    # Auto-detect model dimensions (supports 5M: d=256/h=8, 23M: d=512/h=16, etc.)
    layer_ids = sorted(
        {int(m) for n in graph.node for m in re.findall(r"/layers\.(\d+)/self_attn/mha/", n.name)}
    )
    first_prefix = f"/model/transformer/layers.{layer_ids[0]}/self_attn/mha/"
    first_mha = [n for n in graph.node if first_prefix in n.name]
    w_qkv_0 = [n.input[1] for n in first_mha if n.name == first_prefix + "MatMul"][0]
    d_model = int(init_map[w_qkv_0].dims[0])
    act_dtype = numpy_helper.to_array(init_map[w_qkv_0]).dtype
    mul_node = [n for n in first_mha if n.name == first_prefix + "Mul"][0]
    num_heads = int(numpy_helper.to_array(init_map[mul_node.input[1]]).item())
    head_dim = d_model // num_heads

    c_split_qkv = add_const_i64("npu4d_split_qkv", [d_model, d_model, d_model])
    c_shape_4d = add_const_i64("npu4d_shape_1_64_h_d", [1, 64, num_heads, head_dim])
    c_shape_gab = add_const_i64("npu4d_shape_1_h_64_64", [1, num_heads, 64, 64])
    c_shape_out = add_const_i64("npu4d_shape_1_64_d", [1, 64, d_model])
    c_scale = add_const_float(
        "npu4d_attn_scale",
        1.0 / math.sqrt(float(head_dim)),
        act_dtype,
    )

    # Pre-transpose model.gab_shared_weight [4096, 64] -> [64, 4096] once
    gab_w_t_name = "npu4d_gab_shared_weight_T"
    if "model.gab_shared_weight" in init_map:
        w = numpy_helper.to_array(init_map["model.gab_shared_weight"])
        wt = np.ascontiguousarray(w.T)
        t = numpy_helper.from_array(wt, name=gab_w_t_name)
        graph.initializer.append(t)
        init_map[gab_w_t_name] = t

    # Extract each layer's MHA boundary before mutating
    layer_specs = []
    for layer in layer_ids:
        prefix = f"/model/transformer/layers.{layer}/self_attn/mha/"
        mha_nodes = [n for n in graph.node if prefix in n.name]
        x_in = [n.input[0] for n in mha_nodes if n.name == prefix + "Transpose"][0]
        w_qkv = [n.input[1] for n in mha_nodes if n.name == prefix + "MatMul"][0]
        w_out = [n.input[1] for n in mha_nodes if n.name == prefix + "MatMul_3"][0]
        gab_in = [n.input[0] for n in mha_nodes if n.name == prefix + "Reshape_6"][0]
        y_out = [n.output[0] for n in mha_nodes if n.name == prefix + "Transpose_7"][0]
        layer_specs.append((layer, prefix, x_in, gab_in, w_qkv, w_out, y_out))

    # Build new node list
    new_nodes = []
    y_out_to_spec = {spec[6]: spec for spec in layer_specs}

    for node in graph.node:
        # Rewrite Einsum nodes
        if node.op_type == "Einsum":
            eq = ""
            for attr in node.attribute:
                if attr.name == "equation":
                    eq = attr.s.decode("utf-8").replace(" ", "")
            if eq == "bhi,oi->bho" and node.input[1] == "model.gab_shared_weight":
                new_nodes.append(
                    helper.make_node(
                        "MatMul",
                        inputs=[node.input[0], gab_w_t_name],
                        outputs=list(node.output),
                        name=f"{node.name}_npu_matmul",
                    )
                )
                continue
            if eq == "bid,bjd->bij":
                t_name = f"{node.name}_b_T"
                new_nodes.append(
                    helper.make_node(
                        "Transpose",
                        inputs=[node.input[1]],
                        outputs=[t_name],
                        name=f"{node.name}_npu_transpose",
                        perm=[0, 2, 1],
                    )
                )
                new_nodes.append(
                    helper.make_node(
                        "MatMul",
                        inputs=[node.input[0], t_name],
                        outputs=list(node.output),
                        name=f"{node.name}_npu_matmul",
                    )
                )
                continue

        # Replace each layer's MHA final output node with clean pure-4D static MHA
        if len(node.output) == 1 and node.output[0] in y_out_to_spec:
            layer, _, x_in, gab_in, w_qkv, w_out, y_out = y_out_to_spec[node.output[0]]
            p = f"npu4d_L{layer}"

            # Keep old node output renamed so dead-code elimination drops old mha subgraph cleanly
            node.output[0] = f"{y_out}_DEAD"
            new_nodes.append(node)

            new_nodes.extend(
                [
                    helper.make_node("MatMul", [x_in, w_qkv], [f"{p}_qkv"], name=f"{p}_qkv_mm"),
                    helper.make_node(
                        "Split",
                        [f"{p}_qkv", c_split_qkv],
                        [f"{p}_q", f"{p}_k", f"{p}_v"],
                        name=f"{p}_split",
                        axis=2,
                    ),
                    helper.make_node("Reshape", [f"{p}_q", c_shape_4d], [f"{p}_q4r"], name=f"{p}_q_res"),
                    helper.make_node("Transpose", [f"{p}_q4r"], [f"{p}_q4"], name=f"{p}_q_tr", perm=[0, 2, 1, 3]),
                    helper.make_node("Reshape", [f"{p}_k", c_shape_4d], [f"{p}_k4r"], name=f"{p}_k_res"),
                    helper.make_node("Transpose", [f"{p}_k4r"], [f"{p}_k4t"], name=f"{p}_k_tr", perm=[0, 2, 3, 1]),
                    helper.make_node("Reshape", [f"{p}_v", c_shape_4d], [f"{p}_v4r"], name=f"{p}_v_res"),
                    helper.make_node("Transpose", [f"{p}_v4r"], [f"{p}_v4"], name=f"{p}_v_tr", perm=[0, 2, 1, 3]),
                    helper.make_node("MatMul", [f"{p}_q4", f"{p}_k4t"], [f"{p}_qk"], name=f"{p}_qk_mm"),
                    helper.make_node("Mul", [f"{p}_qk", c_scale], [f"{p}_qks"], name=f"{p}_scale"),
                    helper.make_node("Reshape", [gab_in, c_shape_gab], [f"{p}_gab4"], name=f"{p}_gab_res"),
                    helper.make_node("Add", [f"{p}_qks", f"{p}_gab4"], [f"{p}_scores"], name=f"{p}_add_gab"),
                    helper.make_node("Softmax", [f"{p}_scores"], [f"{p}_attn"], name=f"{p}_softmax", axis=-1),
                    helper.make_node("MatMul", [f"{p}_attn", f"{p}_v4"], [f"{p}_ctx4"], name=f"{p}_av_mm"),
                    helper.make_node("Transpose", [f"{p}_ctx4"], [f"{p}_ctx4t"], name=f"{p}_ctx_tr", perm=[0, 2, 1, 3]),
                    helper.make_node("Reshape", [f"{p}_ctx4t", c_shape_out], [f"{p}_ctx"], name=f"{p}_ctx_res"),
                    helper.make_node("MatMul", [f"{p}_ctx", w_out], [y_out], name=f"{p}_out_mm"),
                ]
            )
            continue

        new_nodes.append(node)

    # Dead-code elimination from graph.output backwards
    producer_of = {}
    for idx, n in enumerate(new_nodes):
        for o in n.output:
            if o:
                producer_of[o] = idx

    needed_tensors = {o.name for o in graph.output}
    queue = list(needed_tensors)
    kept_indices = set()
    while queue:
        t = queue.pop()
        if t in producer_of:
            idx = producer_of[t]
            if idx not in kept_indices:
                kept_indices.add(idx)
                for inp in new_nodes[idx].input:
                    if inp and inp not in needed_tensors:
                        needed_tensors.add(inp)
                        queue.append(inp)

    pruned_nodes = [n for idx, n in enumerate(new_nodes) if idx in kept_indices]
    del graph.node[:]
    graph.node.extend(pruned_nodes)

    # Prune unused initializers
    used_inits = {inp for n in pruned_nodes for inp in n.input}
    kept_inits = [i for i in graph.initializer if i.name in used_inits]
    del graph.initializer[:]
    graph.initializer.extend(kept_inits)

    # Clear stale value_info and re-infer shapes cleanly
    del graph.value_info[:]
    model = onnx.shape_inference.infer_shapes(model)
    onnx.checker.check_model(model)
    onnx.save(model, str(dst))

    ops = Counter(n.op_type for n in model.graph.node)
    high_rank = [
        (vi.name, [d.dim_value or d.dim_param for d in vi.type.tensor_type.shape.dim])
        for vi in model.graph.value_info
        if len(vi.type.tensor_type.shape.dim) >= 5
    ]
    print(f"[OK] Saved pure-4D Maia-3 ONNX -> {dst}")
    print(f"     Nodes: {len(model.graph.node)} (down from ~1500+)")
    print(f"     Rank >= 5 tensors: {len(high_rank)}")
    print(f"     Remaining Einsum: {ops.get('Einsum', 0)}, Shape: {ops.get('Shape', 0)}, Unsqueeze: {ops.get('Unsqueeze', 0)}")
    print(f"     Op breakdown: {dict(ops)}")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        src_p = Path(sys.argv[1])
        dst_p = Path(sys.argv[2])
    elif len(sys.argv) == 2:
        stem = sys.argv[1]
        src_p = MODELS_DIR / f"{stem}.fp32.onnx"
        dst_p = MODELS_DIR / f"{stem}.npu4d.onnx"
    else:
        src_p = MODELS_DIR / "maia3-5m.fp32.onnx"
        dst_p = MODELS_DIR / "maia3-5m.npu4d.onnx"
    surgery_maia3(src_p, dst_p)
