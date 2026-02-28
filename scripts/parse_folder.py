from __future__ import annotations

import argparse
from pathlib import Path

from kyc_agent.pipeline.agent import KYCAgent
from kyc_agent.pipeline.storage import ResultStore, StorageConfig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input_dir", required=True)
    ap.add_argument("--glob", default="*.jpg")
    ap.add_argument("--results_dir", default="data/results")
    args = ap.parse_args()

    input_dir = Path(args.input_dir)
    if not input_dir.exists():
        raise SystemExit(f"Input dir not found: {input_dir}")

    agent = KYCAgent()
    store = ResultStore(StorageConfig(results_dir=Path(args.results_dir)))

    files = sorted(input_dir.glob(args.glob))
    if not files:
        raise SystemExit(f"No files matched {args.glob} in {input_dir}")

    for p in files:
        result = agent.parse(str(p), original_filename=p.name, request_id="batch")
        store.write_jsonl(result)
        print(f"Parsed {p.name} -> doc_type={result.doc_type} status={result.status}")


if __name__ == "__main__":
    main()

