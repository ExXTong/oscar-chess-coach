# Oscar Chess Coach — 本地动态 Elo 国际象棋 AI 陪练

受多邻国（Duolingo）国际象棋教练 **Oscar** 启发的本地国际象棋陪练与复盘系统。完全本地离线运行，融合 **Maia-3（5M / 23M）拟人神经网络 + Allie 风格自适应 MCTS + 全强度 Stockfish 19 裁判**，并针对高通骁龙 **Hexagon NPU（QNN HTP）** 做了 ONNX 纯 4D 图手术加速（普通 x64 / ARM64 CPU 亦可无缝运行）。

## 核心特性

* **拟人化动态 Elo 陪练（200–2600 Elo）**
  * 底层采用开源 **Maia-3 ONNX**（`maia3-23m` / `maia3-5m`），覆盖 600–2600 Elo，并对 200–599 新手分段做了温度与候选池平滑外推。
  * **高通 Hexagon NPU 4D 图手术**（`scripts/surgery_maia3_npu.py`）：消除原图 `Einsum`、动态 `Shape` 与 Rank ≥ 5 高维张量，将 8 层多头注意力重写为静态纯 4D 图；在骁龙 X Elite Hexagon NPU 上实现 **5M 仅 1.95 ms / 23M 仅 2.37 ms** 推理（相比原生 CPU 提速 **8.5×**），无 NPU 时自动回退 CPU。
* **Allie 风格轻搜索与拟人行为**
  * 借鉴 ICLR 2025 论文 *Allie*：用 **Maia-3 自身人类策略头 + 人类 WDL 价值头** 驱动自适应 PUCT 蒙特卡洛树搜索（按目标 Elo 与局面策略熵动态分配节点数），既减少低级漏算又保留人类棋风；
  * 局内动态难度控盘（DDA）+ 拟人化主动认输提示（允许初学者选择继续练将杀）。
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

| 后端 / 模型 | 平均耗时 (ms) | P50 (ms) | QPS | 相对 FP32 最大误差 |
| :--- | ---: | ---: | ---: | ---: |
| CPU (4T) · `maia3-5m.fp32` | 7.60 | 7.56 | 131.6 | 0.0000 |
| **Hexagon NPU · `maia3-5m.npu4d`** | **1.95** | **1.92** | **512.9** | 0.0725 |
| CPU (4T) · `maia3-23m.fp32` | 20.03 | 19.20 | 49.9 | 0.0000 |
| CPU (4T) · `maia3-23m.npu4d` | 15.22 | 15.05 | 65.7 | **0.0000** |
| **Hexagon NPU · `maia3-23m.npu4d`** | **2.37** | **2.35** | **421.5** | 0.1013 |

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
python scripts/setup.py maia3-23m
# 如果想用更轻量的 5M 模型：
# python scripts/setup.py maia3-5m
```

**方式 B（直接从本仓库 GitHub Releases 下载成品 NPU 4D 模型）：**

前往 [Releases](https://github.com/ExXTong/oscar-chess-coach/releases) 下载 `maia3-23m.npu4d.onnx`（或 `maia3-5m.npu4d.onnx`）放到 `models/` 目录，再运行 `python scripts/download_stockfish.py` 获取 Stockfish。

### 3. 启动服务

```powershell
# Windows 一键启动（自动打开浏览器）
.\start.ps1

# 或通用方式：
uvicorn backend.server:app --host 127.0.0.1 --port 8765
```

浏览器访问：<http://127.0.0.1:8765>

---

## 致谢

* [Maia Chess / Maia-3](https://maiachess.com/) & [bqrio/maia3-onnx](https://huggingface.co/bqrio/maia3-onnx)
* [Allie: Human-Aligned Chess With a Bit of Search](https://github.com/y0mingzhang/allie)
* [Stockfish](https://stockfishchess.org/) & [python-chess](https://python-chess.readthedocs.io/)
* 棋子矢量素材源自开源社区 Lichess / Cburnett 等风格集

## License

MIT License
