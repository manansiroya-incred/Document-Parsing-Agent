from __future__ import annotations

import argparse
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True, help="Filename key to store (e.g., pan_01.jpg)")
    ap.add_argument("--out", default="data/ground_truth_pan.json", help="Output GT json file")
    args = ap.parse_args()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if out_path.exists():
        data = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        data = {}

    print("Enter ground truth values (leave blank if unknown).")
    name = input("Full name: ").strip() or None
    dob = input("DOB (any format, e.g. 14-05-1990 or --/--/1990): ").strip() or None
    id_number = input("ID number (Aadhaar 12 digits / PAN 10 chars): ").strip() or None
    doc_type = input("Doc type (PAN/AADHAAR_FRONT/AADHAAR_BACK): ").strip().upper() or "UNKNOWN"

    data[args.image] = {"doc_type": doc_type, "name": name, "dob": dob, "id_number": id_number}
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Updated {out_path}")


if __name__ == "__main__":
    main()

