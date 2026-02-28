from __future__ import annotations

import argparse
import json
from pathlib import Path

from kyc_agent.pipeline.agent import KYCAgent
from kyc_agent.eval.scorer import load_ground_truth, normalized_name_match, semantic_dob_match, strict_aadhaar_match


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images_dir", required=True)
    ap.add_argument("--ground_truth", required=True)
    ap.add_argument("--output", default="data/results/eval_report.json")
    args = ap.parse_args()

    gt = load_ground_truth(args.ground_truth)
    agent = KYCAgent()

    images_dir = Path(args.images_dir)
    report = {
        "total": 0,
        "scored": 0,
        "invalid_gt": 0,
        "field_pass_counts": {"full_name": 0, "dob": 0, "aadhaar_number": 0},
        "field_total_counts": {"full_name": 0, "dob": 0, "aadhaar_number": 0},
        "items": [],
    }

    for img_path in sorted(images_dir.iterdir()):
        if not img_path.is_file():
            continue
        if img_path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue

        filename = img_path.name
        gt_item = gt.get(filename)
        if not gt_item:
            continue

        report["total"] += 1
        result = agent.parse(str(img_path), original_filename=filename, request_id="eval")

        name_score = normalized_name_match(result.aadhaar.full_name.value, gt_item.get("name"))
        id_score = strict_aadhaar_match(result.aadhaar.aadhaar_number.value, gt_item.get("id_number"))
        dob_score = semantic_dob_match(result.aadhaar.dob.value, gt_item.get("dob"))

        if id_score.reason == "invalid_gt":
            report["invalid_gt"] += 1
        else:
            report["scored"] += 1

        # field-level totals/passes (skip invalid GT for aadhaar_number only)
        report["field_total_counts"]["full_name"] += 1
        report["field_total_counts"]["dob"] += 1
        if id_score.reason != "invalid_gt":
            report["field_total_counts"]["aadhaar_number"] += 1

        if name_score.passed:
            report["field_pass_counts"]["full_name"] += 1
        if dob_score.passed:
            report["field_pass_counts"]["dob"] += 1
        if id_score.passed:
            report["field_pass_counts"]["aadhaar_number"] += 1

        report["items"].append(
            {
                "filename": filename,
                "pred": {
                    "name": result.aadhaar.full_name.value,
                    "dob": result.aadhaar.dob.value,
                    "id_number": result.aadhaar.aadhaar_number.value,
                },
                "gt": gt_item,
                "scores": {
                    "full_name": name_score.__dict__,
                    "aadhaar_number": id_score.__dict__,
                    "dob": dob_score.__dict__,
                },
            }
        )

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote report to {out_path}")


if __name__ == "__main__":
    main()

