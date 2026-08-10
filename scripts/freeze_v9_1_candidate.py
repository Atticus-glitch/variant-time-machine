"""Freeze explicit reporting and final-validation locks onto V9.1 metadata."""

from pathlib import Path

from variant_time_machine.final_validation import freeze_candidate_manifest
from variant_time_machine.v9_1_finalize import freeze_existing_v9_1_registry


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    registry = freeze_existing_v9_1_registry(root)
    manifest = freeze_candidate_manifest(root)
    print(f"Frozen {registry['model_id']} as {registry['status']}.")
    print(f"Candidate manifest: {manifest['status']}.")
    print("Official model: false. Independent final test: false.")


if __name__ == "__main__":
    main()
