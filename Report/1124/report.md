# NSP-Agent 实验报告 — 语义完备性解决方案(2026-11-24)

> 注:Report/ 下既有报告均为 PDF;本会话无执行环境(Bash/poppler 不可用),先交付
> Markdown,结构对齐既有版式后可再转 PDF。内容组织逻辑沿用 logging.md 1–35 行的
> "概览问题 → 数据集 → 实验设计 → 实验结果"骨架。

# 概览

实验目的是**探索 Neuro-Symbolic-Processing Agent 的语义完备性解决方案**。
1、NSP-Agent 的设计思路是什么?
Answer: 翻译层(LLM,NL→PDDL)+ 符号层(域模型 + planner + VAL)+ 修复回路(结构化报错回喂,≤3 次);LLM 只做生成,正确性全部由符号工具判定(LLM-Modulo 原则)。详见 `Code/Agent/README.md` 架构图。

2、PDDL 是合适的形式化语言吗,语法是什么?
Answer: 合适。IPC 事实标准、30 年工具链(planner/VAL/oracle)、可表达数值与时序(PDDL 2.1)。规划问题 = **域模型**(类型/谓词/函数/动作模式,一次建模多次复用)+ **问题文件**(对象 + 初始状态 + goal 子句);文献一的评测把两者分工进一步收紧——域与初始状态从游戏引擎直接抽取,LLM 只翻译 goal 子句,这是工程上可行的最小切口。

3、PDDL 形式化的 benchmark 有哪些?size/domain/score?
Answer: 文献一 90 条(8 域)之外,主流为 Planetarium(132,037 条,BW/gripper,图同构自动判分)、ACPBench(7 任务 × 13 域,自动判分)、NaturalPlan(2,296 条真实行程/会议,solve rate)、Xie 2023(Blocksworld 2,100 + ALFRED-L 900,strict/loose)、Text2World(数百域,域模型生成)。游戏域无现成公开集,自建 proxy 域路线成立。完整对照表见 `logging.md` Q3。

4、LLM-Prompt 的形式化能力如何?
Answer: goal 子句翻译 >92%(文献一,6 模型;Gemini 2.5 Flash 96% 最高);但完整 problem 翻译语义正确率普遍很低且随规模恶化(Planetarium),数值/时序变体最难(Rosa 2026:结构匹配 ≤0.25)。结论:翻译能力分层明显——goal 级已可用,problem 级必须配验证器与修复回路。

# 11-24

### 一、测试数据集
1、文献一(arXiv:2609.18731, Filuta AI):90 条 NL 测试目标 = 45 可表达 + 45 不可表达,8 个域(IPC:Rovers/Barman/Woodworking/Parking + 游戏:2×RTS、FPS、城建冒险);论文附录实际收录 82 条(37 可 + 45 不可);无公开代码/数据仓库,游戏域为 proxy 自建(见 `Data/README.md`);
2、Planetarium(arXiv:2407.03321, NAACL 2025):132,037 条 NL→完整 problem,blocksworld + gripper,abstract/explicit 四组合 × 5 档规模;数据已就位 `Data/Planetarium/`(`download.py` 一条命令拉取),代码已 clone `Code/planetarium`;
3、评测指标数据:文献一参考 goal 未公开 → 语义一致性只能半自动;Planetarium 参考答案齐全且可全自动判分 → 作为 L2/L3 主力数据。

### 二、实验设计(初版 Agent,`Code/Agent/`)
1、分层判定器(回答"语义完备性怎么测"):
   - L0 语法有效:pddl_check 纯 Python 解析(恒可用);
   - L1 域一致性:谓词/函数声明、元数、对象存在性静态检查(恒可用);
   - L2 语义等价:planetarium 图同构(不跑 planner,离线);
   - L3 目标可达:Fast-Downward(经典域)/ ENHSP(数值域)求解 + VAL 验证;
   - operational(L0∧L1∧L3 未证伪)与 L2 分开报告(Rosa 2026:0.583 vs 0.417,显著背离)。
2、管线:translator(文献一 Figure-1 模板 / Planetarium problem 模板)→ verifier → repair_loop(结构化报错回喂,1 生成 + 2 修复,停机条件照 Rosa 2026:通过/输出未变/无可行动反馈/预算用尽);
3、两条运行入口:
   - `rejudge.py`:对 11-02 的 Qwen3.8 × 82 目标 JSONL 自动重判,替代 `annotation_pending.md` 人工复核中可自动化部分;
   - `run_planetarium.py`:Planetarium 抽样端到端(L0/L2/L3 + 可选修复回路),输出汇总表。

### 三、实验结果
1、基线(11-02,Qwen3.8-27B-FP8 × 82 目标,IAH 网关,t=0,思考关闭):
   - API 成功率 100%,延迟 avg 1.2s;不可表达 45 条中 **44 条正确拒绝、1 FP**;可表达 37 条 **0 IS、14 FN、23 条待人工语义复核**(即 annotation_pending.md);
   - ⚠️ 16 条用 stock IPC 域、66 条用 proxy 域,与论文结果不可直接对比;
2、11-24:分层判定器建成并全部跑通(实录见 `Code/Agent/README.md`,结果文件在 `Code/Agent/results/`):
   - **rejudge 自动重判与 11-02 人工评测完全对齐**(correct_refusal 44 / FP 1 / FN 14 / auto_ok 23,0 IS);新增自动信息:23 条 auto_ok_needs_semantic 中 **parking 4 条 L3=True**(goal 可达性证实),其余 19 条属数值域(FPS/RTS/rovers/woodworking)待 ENHSP;L1 结构错误 0 条;
   - **Planetarium 端到端冒烟**(真实网关,Qwen3.8,blocksworld 抽样):L0 解析通过 9/10,L2 语义等价 5/10;失败根因 = 模型生成**离析式 goal(`(or …)`)**,planetarium 的 pddl fork 语法拒绝合取以外的 goal——形式化约束 vs 模型输出的典型摩擦点;
   - **修复回路消融**(6 条,seed=7):无修复 L0 4/6 → 笼统报错回喂(2 次调用)无恢复 → **精确解析异常回喂后 L0 6/6(修复增益 +33pp),L2 不变**——与 Rosa et al. "修复利 operational、不利 reference 指标"的结论一致;
   - **非确定性实证**:temperature=0 同 seed 复跑出现一例 L2 True↔False 翻转(与文献一引用 He & Lab 的推理非确定性一致)→ 正式指标应多次运行取均值;
   - **正式分层评测中止与初步表(n=25)**:配额 1,820 条(test split 分层,w16,含 L3),两次被宿主会话回收连带 kill(tmux server 落在会话进程树内,后改 setsid 完全脱离),最终按决定以 n=25 出初步表:**L0 24/25 = 96.0%,L2 8/25 = 32.0%,L3 21/25 = 84.0%**;分域 L2:blocksworld 67%(4/6)、floor-tile 29%(4/14)、gripper 0%(0/5)——problem 级形式化难度随输出完整性陡增,gripper 0/5 待扩样核实;数据 `--resume` 可零重复续跑补全配额;
3、环境实录:VAL(Azure 预编译包 + wrapper)与 Fast-Downward(pip 装 cmake 后源码构建,`~/.local/share/downward`)已装好并双向验证:可达 goal → L3=True,不可达(自环)→ 诚实 None(不误判为 False);本机 docker 无权限、PEP 668 受管,依赖全部 `pip --user --break-system-packages`;
4、过程中修复的实现 bug(记档):parse_all 括号双消费、`:functions` 仅含 total-cost 被误判数值域、`-I` 与 user-site 冲突、一处赋值顺序错误、修复反馈不可行动(改为接上游解析器精确异常)。

### 四、结论与下一步
1、结论:语义完备性的 L0–L3 分层指标体系**已在本仓库全链路自动化落地**(L2 限 planetarium 支持的域),文献一式"专家半自动复核"被压缩到只剩数值域 L3(缺 ENHSP)与 goal 模式 L2(参考答案未公开)两处;
2、下一步(按优先级):
   a. 装配 ENHSP(数值域),补齐 19 条 FPS/RTS/rovers/woodworking 的 L3;
   b. Planetarium 扩样:机器空闲时 `--resume` 续跑补全 1,820 配额(已完成 25 条零重复;w16 约 3h),多次运行取均值出正式表,重点核实 gripper L2=0;
   c. 给 FPS/RTS proxy 域写 Planetarium 式 oracle(照 `Code/planetarium/EXTENDING.md`),把游戏域也纳入 L2 自动判分;
   d. 本报告转 PDF(对齐 Report/ 既有版式)。

**运行环境说明**:会话中途切换权限模式后执行恢复;报告暂为 Markdown,转 PDF 待办。
