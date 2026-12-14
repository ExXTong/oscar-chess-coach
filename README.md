# Oscar Chess Coach — 本地动态 Elo 国际象棋 AI 陪练

受多邻国（Duolingo）国际象棋教练 **Oscar** 启发的本地国际象棋陪练与复盘系统。完全本地离线运行，融合 **Maia-3（5M / 23M / 79M）拟人神经网络 + 受 Allie 启发的自适应轻搜索 MCTS + 全强度 Stockfish 19 裁判**，并针对高通骁龙 **Hexagon NPU（QNN HTP）** 做了 ONNX 纯 4D 图手术加速（普通 Windows x64 / macOS / Linux CPU 亦可无缝运行）。

## 核心特性

* **拟人化动态 Elo 陪练（200–2600 Elo）**
  * 底层采用开源 **Maia-3 ONNX**（`maia3-79m` / `maia3-23m` / `maia3-5m`），主体均匀分箱覆盖 600–2600 Elo，并对 200–599 新手分段做了温度与候选池平滑外推。
  * **高通 Hexagon NPU 4D 图手术**（`scripts/surgery_maia3_npu.py`）：消除原图 9 个 `Einsum`、动态 `Shape` 与 Rank ≥ 5 高维张量，将 8 层多头注意力重写为数学等价的静态纯 4D 图；在骁龙 X Elite Hexagon NPU 上实现单次前向 **5M 1.92 ms / 23M 2.38 ms / 79M 5.30 ms**（相比原生 CPU 提速 **9.5×–13.0×**），无 NPU 时自动回退 CPU（CPU 亦可提速 27%–30%）。
* **受 Allie 启发的轻搜索与拟人行为**
  * 借鉴 ICLR 2025 论文 *Allie*：用 **Maia-3 自身人类策略头 + 人类 WDL 价值头** 驱动轻量 PUCT 蒙特卡洛树搜索（结合手写 Elo 分档与局面策略熵动态分配节点数），既减少低级漏算又保留人类棋风；
  * 局内动态难度控盘（DDA）+ 阈值触发的拟人化主动认输提示（允许初学者选择继续练将杀）。
* **多邻国风格「实战定级赛」**
  * 一局自适应对局测出初始 Elo：从 600 Elo 起步，每步根据 Stockfish 准确度动态升降对手强度，自动关闭防送子红标，并内置**唯一合法步跳过**与**光杆王/垃圾时间冻结涨分**防虚高机制。
* **全强度 Stockfish 19 实时点评与逐手复盘**
  * 每步自动分级（绝杀 / 妙手 / 好棋 / 稳健 / 缓手 / 失误 / 漏着），踩入对手必杀线时直接点出对手的必杀招法与步数；
  * **逐手复盘模式**：支持绿箭头（引擎推荐）+ 红箭头（对手反击/必杀）、胜率曲线点击跳转、「下个漏着」一键定位与历史对局随时复盘。
* **Stockfish 双线推演对比 & 自由摆棋沙盘**
  * **双线推演对比**：对比「你想走的 A」vs「引擎推荐的 B」，双方全强度 Stockfish 自动向下演进，胜率跌破阈值或将杀时提前终止，支持自动播放看清差距；
  * **自由摆棋沙盘**：随时从对局或复盘切入，同时操控白黑双方随意试走，实时显示 Stockfish 前 3 条候选线与评分。
* **多档案独立成长画像 & 12 道初学者闯关题**
  * 支持多棋手档案切换、开/中/残局准确度画像、防白送子危险预警、多套棋子皮肤（含多邻国风 SVG）与明暗主题切换。

---

## 本地实测性能（Snapdragon X Elite · Batch=1）

> 测试环境：Windows 11 ARM64 · Python `3.14.7` · `onnxruntime 1.32.0` · `onnxruntime-qnn 2.9.0` · `warmup=5 / iters=40` · CPU 4T / NPU `burst` + `fp16`；一致性基于 20 个实战局面统计。

| 后端 / 模型 | 单次前向 Avg (ms) | P50 (ms) | QPS | `max\|Δlogit\|` | 20 个局面 Top-1 一致率 | `max\|Δwp\|` |
| :--- | ---: | ---: | ---: | ---: | :---: | ---: |
| CPU (4T) · `maia3-5m.fp32` | 8.22 | 8.10 | 121.7 | 0.0000 | 20/20 | 0.0000 |
| CPU (4T) · `maia3-5m.npu4d` | 5.87 | 5.88 | 170.3 | 0.0000 | 20/20 | 0.0000 |
| **Hexagon NPU · `maia3-5m.npu4d`** | **1.92** | **1.88** | **521.8** | 0.1267 | **20/20 (100%)** | 0.0032 |
| CPU (4T) · `maia3-23m.fp32` | 22.63 | 20.85 | 44.2 | 0.0000 | 20/20 | 0.0000 |
| CPU (4T) · `maia3-23m.npu4d` | 16.37 | 16.34 | 61.1 | **0.0000** | 20/20 | **0.0000** |
| **Hexagon NPU · `maia3-23m.npu4d`** | **2.38** | **2.38** | **420.0** | 0.1013 | **20/20 (100%)** | 0.0033 |
| CPU (4T) · `maia3-79m.fp32` | 68.91 | 67.93 | 14.5 | 0.0000 | 20/20 | 0.0000 |
| CPU (4T) · `maia3-79m.npu4d` | 48.39 | 47.08 | 20.7 | **0.0000** | 20/20 | **0.0000** |
| **Hexagon NPU · `maia3-79m.npu4d`** | **5.30** | **5.17** | **188.6** | 0.1260 | **20/20 (100%)** | 0.0040 |

---

## 快速开始

### 1. 克隆项目并安装依赖

```bash
git clone https://github.com/ExXTong/oscar-chess-coach.git
cd oscar-chess-coach

python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

> **高通骁龙 Windows ARM64 用户（可选 NPU 加速）**：额外执行 `pip install onnxruntime-qnn` 即可自动启用 Hexagon NPU。

### 2. 下载模型与 Stockfish

**方式 A（推荐，一键自动下载 + 图手术）：**

```bash
# 推荐：一键下载 Maia-3 23M（最均衡）或 79M（旗舰）/ 5M（最轻量）
python scripts/setup.py maia3-23m
# 其他档位：
# python scripts/setup.py maia3-79m
# 可选：带 8 步历史输入的 79M 实验版（官方 history ONNX + 4D 图手术）
# python scripts/setup.py maia3-79m-history
# python scripts/setup.py maia3-5m
```

**方式 B（直接从本仓库 GitHub Releases 下载成品 NPU 4D 模型）：**

前往 [Releases](https://github.com/ExXTong/oscar-chess-coach/releases) 下载 `maia3-79m.npu4d.onnx` / `maia3-23m.npu4d.onnx` / `maia3-5m.npu4d.onnx` 放到 `models/` 目录，再运行 `python scripts/download_stockfish.py`（自动适配 Windows / macOS / Linux）获取 Stockfish。

### 3. 启动服务

```powershell
# Windows 一键启动（自动打开浏览器）
.\start.ps1

# 或通用方式：
uvicorn backend.server:app --host 127.0.0.1 --port 8765
```

浏览器访问：<http://127.0.0.1:8765>

---

## 开发与验证

```bash
pip install -r requirements-dev.txt
python -m pytest -q                      # 单元测试
python scripts/audit_content.py          # 用 Stockfish 校验题库/定级题与解说
python scripts/benchmark.py --json benchmark.json  # 固定 benchmarks/positions.json，输出 JSON 报告
```

`scripts/audit_content.py` 在未安装 Stockfish 时会跳过引擎检查，只做 FEN/合法着法/答案静态检查；`scripts/benchmark.py` 的 20 个测试局面位于 `benchmarks/positions.json`。

### 历史输入与校准实验

- 可选历史输入：运行 `python scripts/setup.py maia3-79m-history` 可生成 `maia3-79m.history.npu4d.onnx`；也可以把官方 `maia3-79m.fp16.history.onnx` 放到 `models/`，或用 `OSCAR_MAIA_MODEL=/path/to/model.onnx` 指定模型。`Maia3OnnxEngine` 会自动检测 `history` 输入并按“旧→新、各自走子方 perspective”编码最近 8 个局面；检测到历史模型时会优先使用。
- 校准实验脚本会从 PGN/JSONL 中提取真人局面，统计策略头 NLL/Top-1，并按 Elo 段拟合温度：

```bash
python scripts/experiment_calibration.py \
  --pgn your_lichess_games.pgn --skip-plies 10 \
  --model models/maia3-79m.fp16.history.onnx \
  --json calibration-report.json
```

JSONL 每行至少包含 `fen`、`move_uci` 或 `move_san`，可选 `elo_self` / `elo_oppo` / `history_fens`。该脚本评估的是策略头的温度校准；搜索 Q 混合（`alpha/beta`）与目标 Elo 自对弈强度偏差需要单独的 match 实验。

---

## 致谢

* [Maia Chess / Maia-3](https://maiachess.com/) & [bqrio/maia3-onnx](https://huggingface.co/bqrio/maia3-onnx)
* [Allie: Human-Aligned Chess With a Bit of Search](https://github.com/y0mingzhang/allie)
* [Stockfish](https://stockfishchess.org/) & [python-chess](https://python-chess.readthedocs.io/)
* 棋子矢量素材源自开源社区 Lichess / Cburnett 等风格集

## License

本项目整体采用 **GNU Affero General Public License v3.0 (AGPL-3.0)** 开源（详见 [LICENSE](./LICENSE)），与上游 [Maia-3](https://github.com/CSSLab/maia3) / [bqrio/maia3-onnx](https://huggingface.co/bqrio/maia3-onnx) 模型权重及其图手术衍生物（`*.npu4d.onnx`）保持一致。

* **Stockfish**：遵循 GPL-3.0 协议（由用户本地通过脚本从官方 Release 自行拉取，不包含在本仓库中）。
