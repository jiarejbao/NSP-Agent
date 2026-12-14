# Code/Agent — NSP-Agent v0.1(翻译层 + 符号层 + 修复回路)

对应 `logging.md`(2026-11-24)Q2 的最小闭环设计:

```
自然语言目标/描述
      │
      ▼
┌───────────────┐  prompt(文献一模板 / Planetarium problem 模板)
│  translator   │  ← gateway.py(IAH 网关, CA 固定, 思考模式关闭)
└───────┬───────┘
        ▼ (:goal ...) 或 完整 problem.pddl
┌───────────────┐
│   verifier    │  L0 语法        pddl_check(纯 Python, 恒可用)
│  (分层判定)   │  L1 域一致性    pddl_check(谓词/函数/元数/对象)
│               │  L2 语义等价    planetarium 图同构(不跑 planner)
│               │  L3 目标可达    FD(经典域)/ ENHSP(数值域) + VAL 验证
└───────┬───────┘
        ▼ 结构化报错(errors 列表)
┌───────────────┐
│  repair_loop  │  回喂修复, ≤3 次调用; 停机: 通过/输出未变/无可行动反馈/预算用尽
└───────────────┘
```

分工原则(LLM-Modulo):LLM 只做生成,正确性全部由符号工具判定;`Verdict.operational_pass`
= L0∧L1∧(L3 未证伪),与 L2(语义)分开报告(Rosa et al. 2026 实证两者显著背离)。

## 文件

| 文件 | 作用 | 依赖 |
|---|---|---|
| `config.json` | 网关/路径/域映射/工具/修复参数 | `.env`(默认复用 `../Pipeline/.env`) |
| `gateway.py` | IAH 网关客户端(自 `run_pipeline.py` 重构,可 import) | 仅标准库 |
| `pddl_check.py` | s-expr 解析 + 域索引 + L0/L1 检查 + goal 子句抽取/拼接 | 仅标准库 |
| `verifier.py` | `verify_goal_response`(goal 模式)/ `verify_problem_pair`(problem 模式) | FD/VAL 可选;planetarium 可选 |
| `translator.py` | 两种模式的 prompt 构造 + 修复 prompt | 仅标准库 |
| `repair_loop.py` | 修复回路(停机条件照 Rosa 2026) | 仅标准库 |
| `rejudge.py` | 自动重判 Pipeline 产出的 JSONL(替代 `annotation_pending.md` 人工环节) | 仅标准库 |
| `run_planetarium.py` | Planetarium 端到端:NL→problem→L0/L2/L3→汇总表 | `datasets`;L2 需 planetarium 包 |

## 安装(2026-11-24 本机已完成的实录)

本机为 PEP 668 受管环境(无 venv ensurepip、无 sudo、docker 无权限),实际采用 `pip install --user --break-system-packages`:

```bash
pip install --user --break-system-packages datasets pddl rustworkx networkx pyyaml jinja2 tqdm aenum cmake
pip install --user --break-system-packages git+https://github.com/maxzuo/pddl.git   # planetarium 锁定作者 fork(LenientProblemParser)
```

L3 工具(已装好,勿重装):
- **VAL**:二进制 `~/.local/lib/val/Validate`(+ `libVAL.so` 同目录),`~/.local/bin/Validate` 是设 LD_LIBRARY_PATH 的 wrapper;
- **Fast-Downward**:源码构建于 `~/.local/share/downward`(cmake 由 pip 提供),`~/.local/bin/downward` 是 wrapper;经典域用,`lama-first` 别名;
- **ENHSP**(数值域,未装):rovers-numeric/FPS/RTS/woodworking 的 L3 需要它,路径填 `config.json → tools.enhsp_cmd`;未配置时这些域自动跳过 L3(记入 notes,不会误判)。

注意:`run_planetarium.py` 依赖 user-site 包,**用 `python3`(不加 `-I`)运行**;`rejudge.py` 纯标准库,`-I` 可用。

## 用法

```bash
cd Code/Agent
# 1) 重判 11-02 的 Qwen3.8 复现结果(替代 annotation_pending.md 的 23 条人工复核中的可自动部分)
python3 -I rejudge.py                # 默认取 ../Pipeline/results 最新 jsonl
python3 -I rejudge.py --no-planner   # 只跑 L0/L1, 不调规划器
# 2) 下载 Planetarium 数据(依赖 user-site 的 huggingface_hub, 不加 -I)
python3 ../../Data/Planetarium/download.py
# 3) Planetarium 冒烟(不加 -I; L2 需要 planetarium 依赖已装好)
python3 run_planetarium.py --limit 20
python3 run_planetarium.py --limit 100 --repair      # 带修复回路
python3 run_planetarium.py --limit 100 --no-solve    # 只要 L2, 速度快得多
```

输出落在 `results/`:`auto_rejudge_*.{jsonl,md}`、`planetarium_*_{jsonl,summary.md}`。

## 状态与已知限制(2026-11-24,首轮冒烟已跑通)

- 已验证:rejudge(L0/L1 与 11-02 人工评测完全对齐)、run_planetarium 端到端(真实网关)、FD+VAL 端到端(可达→L3=True)、修复回路(精确解析报错回喂后 2/2 恢复 L0)。见 `Report/1124/report.md`。
- goal 模式的 **L2(与 NL 语义一致)仍需人工**:论文参考 goal 未公开(见 `../../Data/README.md`);
  `rejudge.py` 只把 L0/L1/L3 能自动裁掉的部分裁掉,剩余条目标 `auto_ok_needs_semantic`。
- 数值域(rovers-numeric、FPS/RTS proxy、woodworking)的 L3 需要 ENHSP;未配置时跳过并记 note,不会误判。
  `:functions` 仅含 `total-cost` 的域(parking/barman)按经典域走 FD,不算数值域。
- planetarium 的 pddl fork **拒绝离析式 goal**(`(or ...)` 报语法错)——模型生成合取即可;修复回路的精确解析报错已覆盖此类修复。
- temperature=0 下网关输出仍非确定(同 seed 复跑 L2 翻转一例,与文献一引用的 He & Lab 非确定性一致)→ 指标报告应多次运行取均值。
- proxy 游戏域与论文原域不同(论文域未公开),结果不可直接对比论文 Table 1(见 `../../Data/README.md` 复现注记)。
