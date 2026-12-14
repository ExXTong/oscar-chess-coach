# History input and policy calibration pilot

## Method

`scripts/experiment_calibration.py` evaluates the Maia-3 policy head on human
positions extracted from PGN/JSONL files:

- skip the first 10 plies of each PGN game;
- feed each position with its side-to-move / opponent Elo (clamped to 600–2600
  like the app);
- compute cross-entropy (NLL, lower is better) and Top-1 move accuracy;
- fit a per-Elo-band temperature `T` on a small grid and report the NLL gain.

The history model is the official `maia3-79m.fp16.history.onnx`; the baseline is
`maia3-79m.fp16.onnx`. Both use the same weights; the history variant exposes
the real 8-position history instead of replicating the current board.

## Sample A: 5 public Lichess blitz games (high-rated), 262 positions

| Model | NLL@T=1 | Top-1 | Best T | NLL@BestT |
| --- | ---: | ---: | ---: | ---: |
| 79M baseline fp16 | 0.9756 | 67.9% | 0.75 | 0.9618 |
| 79M history fp16 | **0.9253** | **69.5%** | 0.75 | **0.9127** |

## Sample B: 17 public Lichess blitz/rapid games across ~1100–2250 Elo, 630 positions

| Model | NLL@T=1 | Top-1 | Best T | NLL@BestT |
| --- | ---: | ---: | ---: | ---: |
| 79M baseline fp16 | 1.4670 | 51.9% | 1.25 | 1.4663 |
| 79M history fp16 | **1.4199** | **52.4%** | 1.25 | **1.4149** |

Per-Elo NLL in Sample B:

| Elo band | N | Baseline NLL | History NLL |
| --- | ---: | ---: | ---: |
| <1200 | 71 | 1.8069 | **1.6726** |
| 1200–1599 | 174 | 1.4815 | **1.4465** |
| 1600–1999 | 121 | 1.4195 | **1.4066** |
| 2000–2599 | 264 | 1.3877 | **1.3404** |

## Reading

- History input consistently lowered NLL in both samples, including every Elo
  band in the broader sample; Top-1 also improved slightly overall.
- Temperature calibration gave only a small additional NLL gain on the broader
  sample (best global `T` ≈ 1.25), so it is not yet worth changing production
  defaults from this sample alone.
- These are still small pilot samples. Before changing defaults or claiming a
  strength gain, run the same script on a larger, time-control-balanced Lichess
  sample (and separately measure self-play target-Elo calibration).

## History 4D surgery

`python scripts/setup.py maia3-79m-history` downloads the official history
ONNX and produces `models/maia3-79m.history.npu4d.onnx`. The surgery script was
updated to create fp16 scale constants for fp16 graphs, so the history variant
passes `onnx.checker` with `Einsum=0` and `Rank>=5` tensors `=0`; its CPU output
matched the original history model on the test position (Top-1 identical,
fp16 logit max diff ~0.023). Hexagon NPU hardware execution of this variant has
not yet been tested on a Snapdragon device.
