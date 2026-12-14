# 概览
实验目的是**探索 Neuro-Symbolic-Processing Agent 的语义完备性解决方案**。
1、明确 NSP-Agent 的设计思路：
Answer: 将自然语言转化成形式化 PDDL 语言，并使用PDDL语言实现逻辑推理。
2、PDDL是合适的形式化语言吧，它的语法是什么？
Answer: 域模型 + 对象 + PDDL子句？
3、PDDL 形式化的benchmark有哪些？具体每个benchmark的size/domain/score是怎样的？
Answer: 只有该游戏数据集？更常用的数据集是？
4、LLM-Prompt 的形式化能力如何？

# 11-24
### 参考文献1：Why LLM is Best for Translating Natural Language Goals to PDDL?
一、测试数据集
1、背景是塔防游戏，一份域模型描述全部游戏机制，游戏开发者手写90条自然语言测试数据；
2、每条数据有 对象清单 + 自然语言目标；
3、discriminative + generative task 判定生成型任务，输出 可表达 + PDDL子句 or 不可表达；
Example: 

二、实验设计
1、六个 LLM 模型：
2、Prompt: 
{domain} ← rovers domain.pddl 全文（IPC numeric 版，此处从略）；
{objects} ← 实例对象清单（instance-1 实录）：rover0--4 - Rover; waypoint0--14 - Waypoint;
camera0--4 - Camera; objective0--4 - Objective; colour high_res low_res - Mode；
{human_goal} ← “Successfully transmit the soil data collected at waypoint2, the rock data collected at
waypoint3, and a high resolution image of objective1.

三、实验结果(2026-11-24 读 arXiv HTML 全文补全)
1、evaluation metrics: correctness + 平均响应时间 + FP/FN + Invalid Syntax(IS)。
   - 可表达题(45 条):输出与参考 PDDL goal 完全一致→自动判对;否则 PDDL 专家人工复核语义是否正确(即 Code/Pipeline/results/annotation_pending.md 正在做的环节);
   - 不可表达题(45 条):回答以 "Goal cannot be expressed" 开头即算对,不检查解释文字质量。

2、实验结果:6 模型正确率全部 >92%;Gemini 2.5 Flash 最高 96% 且 FP 最少(仅 2 个),比 Pro 又快又准;GPT-4.1 最快但正确率垫底;全部评测仅 1 例语法错误。失败原因:语言歧义 + 域表达能力限制。
3、Prompt 工程结论(值得复用):(a) 放完整 problem.pddl 会在大 instance 上掉点("lost in the middle"),只放对象清单;(b) prompt 内置"不可表达"示例可显著压 FP;(c) 指令要求 goal 简洁(少用量词/谓词)同时提升正确率与可读性。
四、勘误:实际标题为 **Which** LLM is Best...(Filuta AI:Balyo, Chrpa, Youngblood,arXiv:2609.18731,2026-09,暂无正式 venue);数据不是单一塔防——是 **8 个域**(IPC:Rovers/Barman/Woodworking/Parking + 游戏:2×RTS、FPS、城建冒险)共 90 条(45 可/45 不可表达),公司员工众包,过半数无 PDDL 经验且看不到域模型;塔防是同组更早的回归测试论文(Balyo et al. 2024 → IJCAI-25 demo)的场景。

### 参考文献二:Planetarium(Zuo et al., NAACL 2025, arXiv:2407.03321)
[已 clone: Code/planetarium;HF: BatsResearch/planetarium]
一、任务:NL 轨迹描述 → **完整 PDDL problem**(objects + init + goal),域为 blocksworld、gripper;
二、规模:**132,037 条问题**(仓库 README 实测;论文引用约 145k),abstract/explicit 的 init×goal 四组合 × 5 档命题数规模(0~20 / 20~40 / 40~60 / 60~80 / 80+),可改 dataset_config.yaml 无限扩充;
三、语义等价指标(核心贡献,直接回答 Q1):problem → 图表示 → 补"平凡命题"(fully specified)→ **图同构判定等价,全程不需要跑 planner**;另支持 VAL + Fast Downward 做可达性验证;
四、结论:各 LLM 语义正确率普遍很低、随问题规模恶化,文本相似度指标会严重高估;与文献一"goal 翻译 >92%"的反差说明:任务越完整(problem 而非 goal 子句),LLM 形式化能力掉得越多。

### 参考文献三:Rosa et al. 2026 "Grounded Evaluation and Repair for NL-to-PDDL Problem Generation"(arXiv:2609.09898)
与本项目最直接相关:评估指标 + 修复回路一套齐全。
一、流水线:LLM 生成 problem.pddl → PDDL 解析 → 域一致性静态检查(对象/谓词/元数/类型)→ planner(FD / TFD / ENHSP,数值域用 ENHSP)→ VAL 验证 → LLM critic(NL 原文与生成 problem 对照);
二、双层指标:
1、operational(部署可用,无需参考答案):parse ∧ domain-check ∧ solve ∧ VAL ∧ critic 五关通过率,各关分开报告;
2、reference(离线):改名不变的结构精确匹配(:objects/:init/:goal/:metric 在对象双射下一致)+ 语义等价(有 oracle 的域用 Planetarium 方法);
三、关键发现:operational 通过 ≠ 语义正确(0.583 vs 0.417);LLM critic 与人工一致性仅 13/24(假阴假阳都有);修复回路(同一生成器回喂结构化报错,1 生成 + 2 修复)对 operational 提升明显、对结构匹配提升有限甚至为负;数值/时序 PDDL2.1 变体最难(结构匹配 ≤0.25,即使 gpt-5.5 / opus-4.7 已近饱和 operational);
四、数据:Planetarium 子集、AutoPlanBench(域文本模板 verbalize 生成)、IPC-2002 depot/driverlog/rovers 的 numeric/time 变体。

### 参考文献四:ACPBench(Kokel et al., AAAI 2025, arXiv:2410.05669;扩展版 ACPBench Hard 为开放生成式)
把"规划语义"拆成 7 个可自动判分的 QA 原子任务 × 13 域(11 经典 PDDL 域 + Alfworld + 自建 Swap;boolean + 多选两种格式):
1、App:动作前置条件是否满足;2、Prog:动作后状态如何;3、Reach:事实/子目标可达否;4、AReach:动作最终可应用否;5、Val:动作序列是否为有效计划;6、Just:计划中动作是否必要;7、Land:路标(所有计划必经事实)。
评估了 22 个 LLM + o1:推理模型只在多选上有提升,boolean 无进步。
→ 对 Q1 的意义:完备性可拆成原子能力分别诊断,定位 NSP-Agent 缺陷在翻译层还是符号层。

### 参考文献五:设计范式与综述线索(均出自文献一 reference list)
1、LLM+P(Liu et al. 2023, arXiv:2304.11477):NL→PDDL→Fast Downward 求最优解→回译 NL,神经符号翻译范式的原型;
2、LLM-Modulo(Kambhampati et al. 2024, arXiv:2402.01817):LLM 只当生成器,正确性全部交给外部验证器批判迭代("LLMs can't plan, but can help planning");
3、TIC(Agarwal & Sreepathy 2024, arXiv:2402.06608):Translate-Infer-Compile 三段式;
4、Xie et al. 2023(arXiv:2302.05128):goal 翻译评测原型——Blocksworld 2,100 + ALFRED-L 900 条,strict/loose 双档规则评分 + 解析检查 + 物理可构性图检查(没用 VAL);
5、综述:Cao et al. 2025(arXiv:2505.19683,LLM for planning 系统综述);Tantakoun et al. 2025(arXiv:2503.18971,LLM as planning modelers:域模型/问题/目标获取三分支);Vallati et al. 2025(ICAPS-25:域模型获取现阶段仍离不开专家);
6、同组工业线:Balyo et al. 塔防游戏回归测试(2024 arXiv → IJCAI-25 demo,与 Unity 等游戏引擎编辑器集成):域模型一次建模、初始状态从游戏直接抽取、LLM 翻译测试目标、planner 生成测试脚本——NSP-Agent 在工业界的落地形态;
7、End-to-end PDDL Planning with Hardcoded and Dynamic Agents(La Malfa et al. 2025, arXiv:2512.09629):orchestrator + 硬编码修复 agent(语法/时序约束)+ 动态 agent + 外部规划引擎(FD/LPG/POPF/VAL/uVAL)+ NL 回译,全程无人工;评测 NaturalPlan / PlanBench / Sokoban / Blocksworld / Hanoi——目前最接近"NSP-Agent 完整形态"的公开设计;
8、Text2World(BatsResearch 2025, arXiv:2502.13092):NL→PDDL 域模型(世界模型)基准,数百个域,执行式多准则指标 + 训练数据污染检查;同组另有 test-time scaling 生成符号世界模型的工作(arXiv:2502.04728)。

## 三个问题的回答(2026-11-24)
### Q1 语义完备性测试指标:文献中没有单一指标,但拼起来是一套分层体系
| 层 | 指标 | 判定工具(全自动) | 来源 |
|---|---|---|---|
| L0 | 语法有效 | PDDL parser / VAL 解析 | Rosa、Xie |
| L1 | 域一致性(对象/谓词/元数/类型) | 静态检查器 | Rosa |
| L2 | **语义等价**(对参考答案) | Planetarium 图同构(无需 planner)/ 改名不变结构匹配 | Planetarium、Rosa |
| L3 | 目标可达性(对域模型) | planner 求解 + VAL 验证 | Rosa、LLM+P |
| L4 | 不可表达判别(该拒的要拒) | FP / FN 统计 | 文献一 |
| L5 | 规划推理原子能力 | ACPBench 7 任务(有标准答案) | ACPBench |
| L6 | 稳健性 | 重复运行方差、prompt 敏感性、数据污染检查 | 文献一、Text2World |
要点:
1、operational(L0+L1+L3+LLM critic)通过 ≠ 语义正确(L2),两族指标必须分开报告(Rosa 实证:0.583 vs 0.417);
2、LLM 当裁判不可靠(critic 与人工仅 13/24),语义判定必须落在符号工具上;
3、落地到本项目:annotation_pending.md 的 23 条人工复核,可先用 L0/L1/L3 自动化过滤,人工只裁 L2 边界案例;Planetarium oracle 现成覆盖 BW/gripper/floor-tile,自建游戏域需按 EXTENDING.md 写自己的 oracle,或退回 VAL 方案。

### Q2 NSP-Agent 设计:收敛为"翻译层 + 符号层 + 修复回路"
1、最小闭环(文献三、七的共识架构):NL 目标 → LLM 翻译层(带域模型 + 对象清单的模板,文献一 prompt)→ 符号层(域模型 + planner + VAL)→ 分层判定 → 结构化报错回喂 LLM 修复(≤3 次)→ 计划/NL 回译;
2、分工原则(LLM-Modulo):LLM 只做生成与翻译,不承担正确性;一切语义判定走符号工具;
3、表达性判别器(文献一特有,游戏测试必需):先判"可表达/不可表达",不可表达转澄清对话(论文 future work 方向),压 FP;
4、域模型单独分层(Tantakoun/Vallati):专家+LLM 协同建模,一次建域多次复用——游戏测试场景成立(初始状态从游戏引擎直抽);
5、本项目路线:现有 Qwen3.8 复现 Pipeline → 接 VAL+FD 本地自动判定(替代人工复核)→ 加修复回路 → 换 Planetarium 大数据集跑通 L2/L3。

### Q3 数据集:文献一的 90 条确实是窄的,现成替代品很多
| 数据集 | 规模 | 域/类型 | 评测方式 | 备注 |
|---|---|---|---|---|
| 文献一(90 条) | 90 | 8 域(4 IPC + 4 游戏),45/45 | 专家半自动 | 最贴游戏测试场景;NL 全文在论文附录 Tables 2-4 |
| **Planetarium** | **132,037** | BW/gripper,NL→problem | 图同构,全自动 | 规模主力,已 clone,可再生成 |
| ACPBench | 7 任务 × 13 域 | 规划推理 QA(boolean/多选/Hard 生成式) | 自动 | 能力诊断 |
| NaturalPlan(Google) | 2,296 | 真实 trip/meeting/calendar | solve rate | 无 PDDL;GPT-4 仅 31.1%(trip),真实 NL 难度参照 |
| Xie et al. BW/ALFRED-L | 3,000 | goal 翻译 | strict/loose 规则 | 历史原型,自带子任务诊断 |
| Text2World | 数百域 | NL→域模型(世界模型) | 执行式多准则 | 域模型获取方向 |
| Proc2PDDL | 小规模 | wikiHow 开放域过程文本→PDDL | 专家标注 | 数据类型多样性 |
| pddl-instances(IPC 1998-2023) | 数千 instance | 纯 PDDL,无 NL | — | 本地已有;可用 Text2World/verbalize 方法自造 NL 配对 |
结论:通用大规模用 Planetarium,推理诊断用 ACPBench;游戏域没有现成公开集,自建 proxy 域的路线正确,可借文献一附录 90 条 NL + 同组塔防论文扩充。

### 实施记录(11-24 下午,Code/Agent v0.1 → 初步指标)
1、分层判定器全链路实测通过:rejudge 与 11-02 人工完全对齐(44/1/14/23);修复回路消融:精确解析报错回喂 → L0 4/6→6/6(+33pp),L2 不变(复现 Rosa 结论);temperature=0 复跑出现 L2 翻转 → 需多次运行;
2、环境:FD 源码构建 + VAL wrapper 落地(~/.local/bin);planetarium 依赖作者 fork pddl,其 problem 语法拒绝 (or) goal;本机无 sudo/docker,全走 pip --user --break-system-packages;
3、Planetarium 145,918 条落地(test 15,943/train 129,975);正式分层评测(配额 1,820,w16,含 L3)两度被宿主会话回收连带 kill(教训:tmux server 若由会话拉起会被整树清掉 → 长任务用 setsid nohup 脱离),按决定以 n=25 出初步表:**L0 96.0% / L2 32.0% / L3 84.0%**;分域 L2:BW 67%、floor-tile 29%、gripper 0%(待扩样);
4、报告:Report/1124/report.pdf(ctexbeamer,12 页,版式对齐 1102);回填脚本 summary_to_latex.py 可复用。

### report version 2
1、报告是向老师展示本周工作，原则一是按逻辑讲解本周的成果、还未做的点，不展示无关内容；
2、原则二：文字不要太累赘，按点讲解一定要分行；
3、报告逻辑修改：
> 本次工作总览：测试数据选择，测试指标构建，Agent初版搭建；
> 文献补全：参考文献一 前沿LLM在PDDL Translating任务已经效果不错；参考文献二、三 构建测试数据集和指标，评测 Translating 的语义完备性；（PS: 使用引用格式，完整论文标题列在最后一页slide: Reference）
> 测试数据介绍：size, domain, 数据结构等；
> 测试指标： L0--L6；如何让通过指标解释语义完备性；
> Agent架构1 Translator页：prompt模板；
> Agent架构2 Verifier
> Agent架构3 
> Agent分工情况，Agent循环逻辑；
> 第一次实验，Experiment Setup；不介绍本地环境，只介绍数据筛选、并发数选择；
> 实验意外：实验运行过程服务器 CPU 占用一直满载，误以为是正常运行。检查后发现其他进程同时运行挤占CPU，导致内存波动，CPU一直在处理内存，没有真正运行nsp进程；
> 实验结果：20条，先走完流程。
> 下一步：跑完完整数据集；与LLM结果对比；改进Agent架构。

# 12-14
### .gitignore 方案与被忽略文件的复原（目标：push 到远程 → fresh clone 后可迅速复原当前工作状态）
一、方案原则：仓库只进四类东西——**源码 / 配置（不含密钥）/ 实验结果记录（jsonl+md+run.log）/ 文档与报告（.tex+.pdf+.bbl）**；大体积第三方资源、密钥、编译产物一律忽略，复原方式统一收口到 `scripts/restore_env.sh`。
二、.gitignore 清单（根目录新增，逐条讲解）：
| 忽略对象 | 体积 | 忽略原因 | 复原方式 |
|---|---|---|---|
| `.env`（Code/Agent、Code/Pipeline 两处） | — | 含 IAH_API_KEY，密钥永不进仓库 | `cp .env.example .env`（模板随仓库）+ 手工填 key |
| `__pycache__/`、`*.pyc` | — | Python 编译缓存 | 运行时自动再生 |
| `Code/planetarium/` | 2.4M | 第三方克隆自带 .git，以 gitlink 混入仓库会变成坏引用 | 脚本重新 clone（BatsResearch/planetarium） |
| `Code/pddl-instances/` | **2.3G** | 同上；IPC 1998-2023 原始 instance | 脚本 `--with-pddl-instances` 才 clone（potassco/pddl-instances），默认跳过 |
| `Data/Planetarium/planetarium-hf/` | 66M | HF 数据快照（145,918 条正本） | `python3 Data/Planetarium/download.py`；无外网直连时前缀 `HF_ENDPOINT=https://hf-mirror.com` |
| `Report/**/*.{aux,log,nav,out,snm,toc,vrb,blg,synctex.gz}` | — | LaTeX 编译产物 | 重新编译 .tex 再生 |
| `.claude/settings.local.json` | — | 个人本机配置（全局 gitignore 已覆盖，此处为换机兜底） | Claude Code 自行生成 |
三、特例与坑（决定方案正确性的四个点）：
1、`Report/**/report.bbl` **有意保留在仓库**：1013 的 report.tex 写的是 `\bibliography{../../knowledge/bibs/refs}`，.bib 源在仓库之外，fresh clone 后编译不出 .bbl——丢了它目录里的参考文献就没了；
2、`Code/Agent/results/*_run.log` 是实验运行记录，**有意不忽略**（与 Report 的 LaTeX .log 区分，故 LaTeX 规则限定 `Report/**` 前缀）；
3、`Code/Pipeline/certs/` 两个证书（叶子 + 内部 CA）是公开证书非密钥，随仓库走——cert-pinning 在 clone 后直接可用，不用重配 TLS；
4、gitignore 不溯及已 staged 的内容，须 `git rm --cached` 逐类清出（本次已清：两个 .env、__pycache__、两个克隆的 gitlink、planetarium-hf 全部 parquet、Report 全部 aux；gitlink 因无 HEAD 需 `-f`）。
四、被忽略文件的下载方式：`scripts/restore_env.sh`（fresh clone 后一键跑完；幂等，已存在的自动跳过）：
1、`python3 -m pip install --user --break-system-packages` 装依赖（datasets/huggingface_hub/pddl/rustworkx/networkx/pyyaml/jinja2/tqdm/aenum/cmake）→ 再覆盖装作者 fork pddl（maxzuo，LenientProblemParser）；
2、clone Code/planetarium → 跑 Data/Planetarium/download.py 拉数据快照 → .env.example 复制出两个 .env → `--with-pddl-instances` 才 clone pddl-instances；
3、脚本收不了的两人工项：填 IAH_API_KEY；FD/VAL 源码构建（装在 ~/.local 下本就不属于仓库，步骤在 Code/Agent/README.md 安装节；未装时仅 L3 跳过并记 notes，不误判）。
五、复原效果验证（fresh clone 模拟：把当前 index 导出到空目录 = push 后 clone 的精确内容）：147 个文件、约 3MB；config.json 引用的 proxy 域/Prompt 模板/pddl-instances 路径、certs、download.py 等被引用路径逐一命中；clone 中缺席的恰为二表前四类，全部有脚本或模板兜底。仓库本体（github.com/jiarejbao/NSP-Agent）commit+push 后即可验证闭环。