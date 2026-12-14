#!/usr/bin/env python3
"""Download the complete Planetarium dataset (BatsResearch/planetarium, HF).

132,037 NL->PDDL problems (blocksworld + gripper; abstract/explicit x
init/goal; 5 size buckets). Lands in ./planetarium-hf as a parquet snapshot,
which run_planetarium.py loads via datasets.load_dataset("parquet", ...).

Usage:
  python3 -I download.py                 # huggingface_hub snapshot (preferred)
  python3 -I download.py --via-datasets  # fallback: load_dataset + save_to_disk
Requires one of: huggingface_hub / datasets (pip install datasets huggingface_hub)
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = "BatsResearch/planetarium"


def via_hub(local_dir: Path):
    from huggingface_hub import snapshot_download
    p = snapshot_download(repo_id=REPO, repo_type="dataset", local_dir=str(local_dir))
    print(f"snapshot -> {p}")


def via_datasets(local_dir: Path):
    import datasets
    ds = datasets.load_dataset(REPO)
    out = local_dir / "arrow"
    ds.save_to_disk(str(out))
    print(f"saved -> {out} (splits: {list(ds)})")
    for split, d in ds.items():
        print(f"  {split}: {len(d)} rows, columns={d.column_names}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--via-datasets", action="store_true", help="use datasets.load_dataset instead of snapshot_download")
    args = ap.parse_args()

    local_dir = HERE / "planetarium-hf"
    try:
        (via_datasets if args.via_datasets else via_hub)(local_dir)
    except ImportError as e:
        sys.exit(f"missing dependency: {e}\n"
                 f"fix: pip install -I 'datasets>=2.14' 'huggingface_hub' — or "
                 f"git clone https://huggingface.co/datasets/{REPO} {local_dir}")

    # sanity print
    files = list(local_dir.rglob("*.parquet")) + list(local_dir.rglob("*.arrow"))
    total = sum(f.stat().st_size for f in files)
    print(f"done: {len(files)} data files, {total/1e6:.1f} MB under {local_dir}")


if __name__ == "__main__":
    main()
