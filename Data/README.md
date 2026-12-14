# Data — arXiv:2609.18731 基准数据

**论文**: Which LLM is Best for Translating Natural Language Goals to PDDL
**作者**: Tomáš Balyo, Lukáš Chrpa, G. Michael Youngblood（Filuta AI, Inc.）
**发表**: arXiv:2609.18731v1 [cs.AI], 2026-09-16
**链接**: https://arxiv.org/abs/2609.18731

## 测试集规模

- **共 90 个自然语言测试目标**（论文正文声明），平衡设计：45 个可用 PDDL 表达（translatable）+ 45 个不可表达（inexpressible）
- **8 个领域**：
  - 4 个标准 IPC 领域：Rovers、Barman、Woodworking、Parking
  - 4 个游戏启发领域：2 个即时战略（RTS）游戏、1 个第一人称射击（FPS）、1 个城市建造冒险
- **6 个 LLM** 被评测：GPT-4.1、o3、Gemini 2.5 Pro、Gemini 2.5 Flash、Claude Opus 4、Claude Sonnet 4
- ⚠️ 论文附录（Tables 2–4）实际只列出 **82 个目标**（37 可表达 + 45 不可表达）；城市建造冒险领域及第二个 RTS 游戏的可表达目标未收录进附录（缺 8 个）

## GitHub 项目规模

**该论文没有官方公开代码/数据仓库。** 已核实：

- 论文全文（含摘要、正文、附录、参考文献）未给出任何 GitHub/代码链接
- GitHub 按论文标题精确搜索：0 个仓库；按 arXiv ID `2609.18731` 搜索：0 个仓库
- 第一作者 Tomáš Balyo 的 GitHub（`biotomas`）21 个仓库均为 SAT/规划工具，无本论文配套仓库
- 作者公司 Filuta AI 组织（`FilutaAI`）6 个仓库（fastapi-users、painter-challenge、unified-planning、synthesis-benchmarks、KeyFramer、downward）均与本论文基准无关

因此 `Code/` 目录无需下载任何仓库。

## 文件清单

| 文件 | 说明 |
|---|---|
| `paper/2609.18731.pdf` | 论文原文（从 arXiv 下载, 139 KB） |
| `prompt_template.txt` | **Figure 1 完整 prompt 模板逐字转录**（含 {domain}/{objects}/{human_goal} 三个占位符及填写说明） |
| `benchmark_goals.json` | 82 个目标的结构化数据（id/领域/可表达性/文本）+ 元信息 + Table 1 结果 |
| `benchmark_goals.csv` | 同上目标的 CSV 版 |
| `results_table1.csv` | 6 个 LLM 的实验结果（正确率/平均响应时间/FP/FN/语法错误数） |

## 如何使用本基准

单条数据 **不是** 独立测试用例。每次评测的输入是一个三元组，填入 `prompt_template.txt` 的三个占位符：

```
(domain.pddl 完整内容)  ->  {domain}
(该问题实例的对象及类型列表)  ->  {objects}
(benchmark_goals 中某条 goal 文本)  ->  {human_goal}
```

期望输出二选一：可表达目标 → 仅 `(:goal ...)` 子句；不可表达目标 → 以 "Goal cannot be expressed" 开头的 2–3 句解释。

## 完整数据 schema（目标格式）

| 字段 | 含义 | 状态 | 来源 |
|---|---|---|---|
| `id` | 唯一编号 | ✅ 已有 | 本目录 CSV/JSON |
| `nl_goal`（自然语言目标，即用户所说的 text/goal，二者是同一字段） | 原始测试指令 | ✅ 已有 82/90 | 论文附录 Tables 2–4 |
| `domain` | 领域名 | ✅ 已有 | 同上 |
| `translatable` | 可表达标签 | ✅ 已有 | 同上（T/N T 分栏） |
| `domain_pddl` | domain.pddl 内容 | 🔶 IPC 4 域可取，游戏 4 域专有 | `Code/pddl-instances`（见下） |
| `objects` | 对象及类型列表（{objects} 实参） | ❌ 论文未给，需从实例抽取或按 NL 反推 | 同上 |
| `ref_pddl` | 参考 PDDL goal（可表达条目） | ❌ 未公开，需人工重建+校验 | 手工撰写，对照实例 goal 语法 |
| `reason` | 不可表达原因分类（time/probability/invariant/missing-predicate/ambiguous/meta） | ❌ 可自行标注 | NL 文本分析 |
| `expected_behavior` | 期望输出类型（goal_clause / refusal） | 可由 `translatable` 推出 | — |

## 补充 text→PDDL 数据的三条路线

**Route A — 补齐本基准（部分复现）**
- IPC 4 域（barman/rovers/woodworking/parking）的 domain.pddl + 实例：已克隆至 `Code/pddl-instances`
  - rovers → `ipc-2002/domains/rovers-{numeric,strips,time}-*`（含 numeric 变体，与论文风格吻合）
  - barman/parking/woodworking → `ipc-2011/domains/{barman,parking,woodworking}-sequential-*`
  - 每变体 20 个实例，`instances/instance-x.pddl` 内含对象列表与参考 goal 语法
- ⚠️ stock IPC 域不保证与论文专有的（可能改动过的）领域模型逐字一致；游戏 4 域（FPS/RTS×2/城市建造）无公开来源
- `objects` 抽取：从实例 `(:objects ...)` 段直接提取；或按 NL 文本反推最小对象集
- `ref_pddl` 重建示例（rovers，已对照实例语法验证）：
  ```lisp
  ;; NL: "Transmit soil data from waypoint2, transmit rock data from waypoint0,
  ;;      and transmit a color image of objective0."
  (:goal (and
      (communicated_soil_data waypoint2)
      (communicated_rock_data waypoint0)
      (communicated_image_data objective0 colour)))
  ```
  校验建议：VAL（KCL-Planning/VAL）做语法+可达性检查

**Route B — 现成大规模 text→PDDL 数据集**
- **Planetarium**（论文引用 [Zuo et al. 2025]）：已克隆至 `Code/planetarium`；HuggingFace `BatsResearch/planetarium`，**132,037 条**（blocksworld + gripper），含 NL 描述 + 参考 PDDL，评测用图同构而非精确匹配，且可用 `dataset_generator.py` 自行扩产
- 其他（论文引用，未下载）：PDDLego+ (arXiv:2505.13126)、PDDLEG (arXiv:2302.05128)、TIC (arXiv:2402.06608)

**Route C — 自建生成管道（论文风格）**
论文 IPC 域目标明显是"实例 → goal 状态 → 多条 NL 改写"生成的（如 parking 4 条近乎同义改写）。管道：随机实例 → 提取 goal → 模板/LLM 改写出多条 NL → 记录 `(instance, ref_pddl, nl)`；负例可按失败类型合成（时间约束/概率/不变式等），规模可控。

**关键结果**（Table 1）：全部模型正确率 > 92%；Gemini 2.5 Flash 最高 96% 且误报最少（2）；GPT-4.1 响应最快（平均 1.61s）；全部 540 次评测中仅 1 次语法无效（Claude Opus 4）。

## 复现运行（2026-11-02）

**Qwen3.8-27B-FP8 × 82 目标**（IAH 网关 `llm.ruciah.com/v1`，temperature=0，思考模式关闭），流水线见 `../Code/Pipeline/`，结果 `../Code/Pipeline/results/Qwen3.8-27B-FP8_20261102_161706.jsonl`：

- API 成功率 100%（82/82），延迟 avg 1.2s（0.37–3.39s），总耗时 24.7s（并发 4）
- 自动评测：45 条不可表达目标中 **44 条正确拒绝、1 FP**；37 条可表达目标中 **0 IS**（语法全有效）、14 FN、23 条需人工语义复核（论文参考 goal 未公开，无法自动判分）
- ⚠️ 领域来源：16 条用 stock IPC 域，66 条用**代理域**（按论文 Table 2/4 的一句话描述自建，输出记录含 `domain_source` 标注）——与论文结果不可直接对比
- ⚠️ barman 5 条、woodworking 3 条 FN 为**实例对象集不匹配**：stock instance-1 只有 cocktail1–3/shot1–4、5 色 2 种木，论文目标却引用 cocktail4/5、mauve/blue——论文真实实例更大且未公开；模型对所给实例的拒绝在语义上正确

数据从论文 PDF 附录逐条转录（2026-11-02），转录脚本见 `/tmp/pddl_paper/make_data.py`。
