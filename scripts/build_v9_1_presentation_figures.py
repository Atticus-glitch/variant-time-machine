"""Build presentation figures with explicit V9.1 scientific boundaries."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from variant_time_machine.v8_presentation import sha256_file

DISCLAIMER = "Internal development estimate, not clinical validation."
NAVY = "#18324a"
BLUE = "#277da1"
GOLD = "#f4a261"
RED = "#d1495b"
GREEN = "#3a7d44"
GRAY = "#6c757d"
EXPECTED_V8_REGISTRY_SHA256 = (
    "999bfb8b7823085f50958a21e2212a0e2f914d5586c2295139ed8624aa68998a"
)


def _finish(figure: plt.Figure, path: Path, *, extra: str | None = None) -> None:
    note = DISCLAIMER if extra is None else f"{DISCLAIMER}  {extra}"
    figure.text(0.5, 0.015, note, ha="center", fontsize=9, color="#522b29")
    figure.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def _bar_comparison(
    path: Path, title: str, ylabel: str, values: list[int], colors: list[str]
) -> None:
    figure, axis = plt.subplots(figsize=(7, 5))
    bars = axis.bar(["Frozen V8", "V9.1 internal"], values, color=colors, width=0.56)
    axis.set_title(title, fontweight="bold")
    axis.set_ylabel(ylabel)
    axis.spines[["top", "right"]].set_visible(False)
    axis.bar_label(bars, padding=5, fontweight="bold")
    axis.set_ylim(0, max(values) * 1.28)
    _finish(figure, path)


def build_figures(root: Path) -> list[Path]:
    output = root / "outputs/figures"
    output.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    registry_dir = root / "outputs/model_registry"
    v8_path = registry_dir / "model_v8.json"
    if sha256_file(v8_path) != EXPECTED_V8_REGISTRY_SHA256:
        raise RuntimeError("Frozen V8 registry changed; refusing to build figures.")
    development = root / "outputs/v9_1_development"
    run_manifest = json.loads(
        (development / "run_manifest.json").read_text(encoding="utf-8")
    )
    bundled_registry = development / "model_registry.json"
    published_registry = registry_dir / "model_v9_1.json"
    if (
        sha256_file(bundled_registry)
        != run_manifest["output_hashes"]["model_registry.json"]
        or bundled_registry.read_bytes() != published_registry.read_bytes()
    ):
        raise RuntimeError("Authenticated V9.1 registry copies do not match.")
    v8 = json.loads(v8_path.read_text(encoding="utf-8"))
    v9_1 = json.loads(published_registry.read_text(encoding="utf-8"))
    v8_confusion = v8["confusion_matrix"]
    v9_1_metrics = v9_1["reported_metrics"]
    v8_matrix = np.asarray(
        [
            [
                v8_confusion["actual_benign"]["predicted_benign"],
                v8_confusion["actual_benign"]["predicted_pathogenic"],
            ],
            [
                v8_confusion["actual_pathogenic"]["predicted_benign"],
                v8_confusion["actual_pathogenic"]["predicted_pathogenic"],
            ],
        ]
    )
    v9_1_matrix = np.asarray(
        [
            [v9_1_metrics["true_negatives"], v9_1_metrics["false_positives"]],
            [v9_1_metrics["false_negatives"], v9_1_metrics["true_positives"]],
        ]
    )

    figure, axes = plt.subplots(1, 2, figsize=(10, 4.8))
    for axis, matrix, title in zip(
        axes,
        (v8_matrix, v9_1_matrix),
        ("Frozen V8", "V9.1 internal"),
        strict=True,
    ):
        axis.imshow(matrix, cmap="Blues", vmin=0, vmax=740)
        for row in range(2):
            for column in range(2):
                value = matrix[row, column]
                axis.text(
                    column,
                    row,
                    str(value),
                    ha="center",
                    va="center",
                    color="white" if value > 370 else NAVY,
                    fontsize=16,
                    fontweight="bold",
                )
        axis.set_xticks([0, 1], ["Benign", "Pathogenic"])
        axis.set_yticks([0, 1], ["Benign", "Pathogenic"])
        axis.set_xlabel("Predicted direction")
        axis.set_ylabel("Later aggregate direction")
        axis.set_title(title, fontweight="bold")
    figure.suptitle("V8 vs V9.1 Confusion Matrices", fontsize=15, fontweight="bold")
    path = output / "v9_1_v8_confusion_matrices.png"
    _finish(figure, path, extra="Same 1,000 opened rows.")
    created.append(path)

    path = output / "v9_1_false_negatives.png"
    _bar_comparison(
        path,
        "V9.1 Missed Fewer Pathogenic-Direction Cases",
        "False negatives",
        [
            v8_confusion["actual_pathogenic"]["predicted_benign"],
            v9_1_metrics["false_negatives"],
        ],
        [NAVY, GREEN],
    )
    created.append(path)

    path = output / "v9_1_false_positives.png"
    _bar_comparison(
        path,
        "The Recall Gain Came With More False Alarms",
        "False positives",
        [
            v8_confusion["actual_benign"]["predicted_pathogenic"],
            v9_1_metrics["false_positives"],
        ],
        [NAVY, RED],
    )
    created.append(path)

    with (root / "outputs/v9_1_development/feature_ablation.csv").open(
        encoding="utf-8", newline=""
    ) as handle:
        ablation = {row["feature_set"]: row for row in csv.DictReader(handle)}
    ablation_names = (
        "consequence_only",
        "metadata_only",
        "consequence_metadata",
        "all_allowed_non_leaky",
    )
    ablation_labels = [
        "Consequence\nonly",
        "Metadata\nonly",
        "Consequence +\nmetadata",
        "All allowed\nnon-leaky",
    ]
    ablation_values = [
        round(float(ablation[name]["component_weighted_balanced_accuracy"]), 4)
        for name in ablation_names
    ]
    figure, axis = plt.subplots(figsize=(9, 5.2))
    bars = axis.bar(ablation_labels, ablation_values, color=[BLUE, GRAY, GOLD, GREEN])
    axis.set_title("V9.1 Feature Ablation", fontweight="bold")
    axis.set_ylabel("Component-weighted balanced accuracy")
    axis.set_ylim(0.45, 0.94)
    axis.spines[["top", "right"]].set_visible(False)
    axis.bar_label(
        bars, labels=[f"{value:.4f}" for value in ablation_values], padding=4
    )
    path = output / "v9_1_feature_ablation.png"
    _finish(figure, path)
    created.append(path)

    interval_labels = [
        "Component-weighted BA",
        "Accuracy",
        "Macro F1",
        "Pathogenic recall",
        "Benign recall",
    ]
    interval_names = (
        "component_weighted_balanced_accuracy",
        "accuracy",
        "macro_f1",
        "pathogenic_recall",
        "benign_recall",
    )
    intervals = v9_1["reported_bootstrap_intervals_95_percent"]
    points = np.asarray([v9_1_metrics[name] for name in interval_names])
    lows = np.asarray([intervals[name][0] for name in interval_names])
    highs = np.asarray([intervals[name][1] for name in interval_names])
    positions = np.arange(len(interval_labels))
    figure, axis = plt.subplots(figsize=(9, 5.2))
    axis.errorbar(
        points,
        positions,
        xerr=np.vstack((points - lows, highs - points)),
        fmt="o",
        color=NAVY,
        ecolor=BLUE,
        capsize=5,
    )
    axis.set_yticks(positions, interval_labels)
    axis.invert_yaxis()
    axis.set_xlim(0.74, 0.96)
    axis.set_xlabel("Metric estimate with component-bootstrap 95% interval")
    axis.set_title("V9.1 Internal-Development Uncertainty", fontweight="bold")
    axis.grid(axis="x", alpha=0.25)
    axis.spines[["top", "right"]].set_visible(False)
    path = output / "v9_1_bootstrap_intervals.png"
    _finish(figure, path, extra="Intervals omit full selection uncertainty.")
    created.append(path)

    versions = [f"V{number}" for number in range(1, 9)] + ["V9", "V9.1"]
    accuracies: list[float] = []
    sizes: list[int] = []
    for number in range(1, 9):
        registry = json.loads(
            (registry_dir / f"model_v{number}.json").read_text(encoding="utf-8")
        )
        accuracies.append(float(registry["metrics"]["accuracy"]))
        sizes.append(int(registry.get("number_test_records", registry["test_records"])))
    original_v9 = json.loads(
        (registry_dir / "model_v9_original.json").read_text(encoding="utf-8")
    )
    accuracies.extend([original_v9["metrics"]["accuracy"], v9_1["metrics"]["accuracy"]])
    sizes.extend([1000, 1000])
    figure, axis = plt.subplots(figsize=(11, 5.5))
    colors = [GRAY] * 7 + [NAVY, GOLD, GREEN]
    axis.plot(versions, accuracies, color="#adb5bd", linewidth=1.5, zorder=1)
    axis.scatter(versions, accuracies, color=colors, s=70, zorder=2)
    for version, accuracy, size in zip(versions, accuracies, sizes, strict=True):
        axis.annotate(
            f"{accuracy:.1%}\nn={size:,}",
            (version, accuracy),
            xytext=(0, 9),
            textcoords="offset points",
            ha="center",
            fontsize=7,
        )
    axis.set_ylim(0.45, 0.96)
    axis.set_ylabel("Recorded accuracy")
    axis.set_title("Model Version Timeline: V1 Through V9.1", fontweight="bold")
    axis.grid(axis="y", alpha=0.25)
    axis.spines[["top", "right"]].set_visible(False)
    path = output / "v9_1_model_version_timeline.png"
    _finish(
        figure,
        path,
        extra="Cohorts differ; the line is history, not a paired improvement trend.",
    )
    created.append(path)

    figure, axis = plt.subplots(figsize=(11, 4.8))
    axis.axis("off")
    boxes = [
        (0.03, "Frozen V8\nretrospective result", NAVY),
        (0.36, "V9.1 internal\ndevelopment candidate", GREEN),
        (0.69, "Sealed final validation\npending unopened data", GOLD),
    ]
    for x_position, label, color in boxes:
        axis.add_patch(
            plt.Rectangle((x_position, 0.36), 0.27, 0.28, color=color, alpha=0.94)
        )
        axis.text(
            x_position + 0.135,
            0.5,
            label,
            ha="center",
            va="center",
            color="white",
            fontsize=12,
            fontweight="bold",
        )
    axis.annotate(
        "", xy=(0.36, 0.5), xytext=(0.30, 0.5), arrowprops={"arrowstyle": "->", "lw": 2}
    )
    axis.annotate(
        "", xy=(0.69, 0.5), xytext=(0.63, 0.5), arrowprops={"arrowstyle": "->", "lw": 2}
    )
    axis.text(
        0.5,
        0.78,
        "Development Evidence Is Not Final Validation",
        ha="center",
        fontsize=16,
        fontweight="bold",
    )
    axis.text(
        0.5,
        0.2,
        "The next score must come from predictions sealed before genuinely "
        "later labels are opened.",
        ha="center",
        fontsize=10,
    )
    path = output / "v9_1_development_vs_final_status.png"
    _finish(figure, path)
    created.append(path)

    source_paths = (
        v8_path,
        published_registry,
        development / "run_manifest.json",
        development / "feature_ablation.csv",
    )
    figure_manifest = {
        "schema_version": 1,
        "warning": DISCLAIMER,
        "source_hashes": {
            str(path.relative_to(root)): sha256_file(path) for path in source_paths
        },
        "figure_hashes": {path.name: sha256_file(path) for path in created},
    }
    manifest_path = output / "v9_1_figure_manifest.json"
    manifest_path.write_text(
        json.dumps(figure_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    created.append(manifest_path)

    return created


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    for path in build_figures(root):
        print(path.relative_to(root))


if __name__ == "__main__":
    main()
