# Data/Planetarium — Planetarium 基准数据

**论文**: Planetarium: A Rigorous Benchmark for Translating Text to Structured Planning Languages
(Zuo et al., NAACL 2025, arXiv:2407.03321) · 代码已 clone 于 `Code/planetarium`
**来源**: HuggingFace `BatsResearch/planetarium` · **规模 132,037 条问题**(blocksworld + gripper)

## 下载(已完成,2026-11-24)

```bash
pip install --user --break-system-packages "datasets" huggingface_hub  # 仅首次(PEP 668 环境需 --user --break-system-packages)
python3 download.py                            # → ./planetarium-hf/ (parquet 快照, 13 文件 68.1MB)
```

无外网直连时可走 HF 镜像:`HF_ENDPOINT=https://hf-mirror.com python3 download.py`

**本地实际内容**:`planetarium-hf/data/` 下 2 个 parquet = **145,918 条全量正本**(与论文 ~145k 一致);
`abstraction/`(4 文件)、`size/`(5 文件)、`placeholder/`(2 文件)是同一批问题按切分维度再导出的副本,**不要全目录混载**(会重复计行)。`run_planetarium.py` 已优先读 `data/`。

## 内容与字段

每条 = 一段自然语言问题描述(初始状态 + 目标)+ 参考完整 PDDL problem。关键字段:

| 字段 | 含义 |
|---|---|
| `natural_language` | NL 描述(init 段 + goal 段拼接;abstract/explicit 两种粒度) |
| `problem` | 参考 PDDL problem(objects + init + goal) |
| `domain` | blocksworld / gripper |
| `init_is_abstract` / `goal_is_abstract` | init/goal 的 NL 抽象度(4 组合) |
| `init_num_propositions` / `goal_num_propositions` | 命题数(5 档规模切分依据) |
| `is_placeholder` | False = 严格等价判定;True = 宽松(placeholder)判定 |
| `name` / `init` / `goal` | 任务类型(如 tower_to_invert)+ 布局参数 |

(列名以实际下载后 `ds.column_names` 为准;`run_planetarium.py` 会自动探测。)

## 评测方式(本项目的 L2)

参考答案与模型输出均转成图表示 → 补"平凡命题"(fully specify)→ **图同构**判定等价,
无需跑 planner:`planetarium.evaluate(gt, pred)` 返回 `(parseable, L3_solveable, L2_equivalent)`。
扩展域见 `Code/planetarium/EXTENDING.md`(需实现 Oracle 的 reduce/inflate/fully_specify)。

## 自产数据

改 `Code/planetarium/dataset_config.yaml` 后运行
`python3 -I dataset_generator.py -c dataset_config.yaml`(在 Code/planetarium/ 下)可无限扩充,
或新增域 oracle(RoverSingle/FloorTile 已内置,另有 rover-single/floor-tile 生成器可启用)。
