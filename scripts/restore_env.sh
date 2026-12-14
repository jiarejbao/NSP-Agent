#!/usr/bin/env bash
# NSP-Agent 环境复原 — fresh clone 后把被 .gitignore 的内容补回来(2026-12-14 方案,讲解见 logging.md # 12-14)。
# 用法: bash scripts/restore_env.sh [--with-pddl-instances]
# 幂等:已存在的目标自动跳过,可重复执行。
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "== [1/5] Python 依赖(user-site;PEP 668 受管环境需 --break-system-packages) =="
python3 -m pip install --user --break-system-packages \
  datasets huggingface_hub pddl rustworkx networkx pyyaml jinja2 tqdm aenum cmake
# planetarium 只兼容作者的 pddl fork(LenientProblemParser),必须用 fork 覆盖安装
python3 -m pip install --user --break-system-packages \
  "git+https://github.com/maxzuo/pddl.git"

echo "== [2/5] clone 第三方代码 Code/planetarium =="
[ -d Code/planetarium/.git ] || git clone https://github.com/BatsResearch/planetarium.git Code/planetarium

echo "== [3/5] Planetarium 数据快照(~68MB,HuggingFace) =="
if [ ! -d Data/Planetarium/planetarium-hf/data ]; then
  python3 Data/Planetarium/download.py   # 无外网直连时加前缀: HF_ENDPOINT=https://hf-mirror.com
fi

echo "== [4/5] .env(密钥不入仓库,从模板生成) =="
for d in Code/Agent Code/Pipeline; do
  if [ ! -f "$d/.env" ]; then
    cp "$d/.env.example" "$d/.env"
    echo "  已生成 $d/.env —— 请填入 IAH_API_KEY(https://hub.ruciah.com/info/ 的 llms.txt)"
  fi
done

echo "== [5/5] 第三方数据 Code/pddl-instances =="
if [ "${1:-}" = "--with-pddl-instances" ]; then
  [ -d Code/pddl-instances/.git ] || git clone https://github.com/potassco/pddl-instances.git Code/pddl-instances
else
  echo "  跳过(2.3G)。跑 Pipeline 全量 / L3 用 IPC 原始 instance 时: bash $0 --with-pddl-instances"
fi

cat <<'NOTE'
剩余手工步骤(仓库之外,无法脚本化):
 1. IAH_API_KEY 填入 Code/Agent/.env 与 Code/Pipeline/.env;
 2. L3 规划工具按 Code/Agent/README.md "安装"节重建(源码构建,装在 ~/.local 下,不属于本仓库):
    - VAL : ~/.local/lib/val/Validate(+ libVAL.so),wrapper 为 ~/.local/bin/Validate
    - FD  : ~/.local/share/downward(cmake 构建),wrapper 为 ~/.local/bin/downward(lama-first 别名)
    未装时 L0/L1/L2 照常可跑,仅 L3 跳过并记入 notes,不会误判。
NOTE
