from __future__ import annotations

import argparse
import json
from pathlib import Path

from kyc_agent.pipeline.agent import KYCAgent
from kyc_agent.pipeline.storage import ResultStore, StorageConfig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Path to image/PDF")
    ap.add_argument("--out_json", default=None, help="Optional path to write a single JSON result")
    ap.add_argument("--save_jsonl", action="store_true", help="Append result to data/results/parsed_results.jsonl")
    args = ap.parse_args()

    p = Path(args.input)
    if not p.exists():
        raise SystemExit(f"Input not found: {p}")

    agent = KYCAgent()
    result = agent.parse(str(p), original_filename=p.name, request_id="cli")

    if args.save_jsonl:
        store = ResultStore(StorageConfig(results_dir=Path("data") / "results"))
        store.write_jsonl(result)

    payload = result.model_dump()
    if args.out_json:
        Path(args.out_json).write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"Wrote: {args.out_json}")
    else:
        print(json.dumps(payload, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

