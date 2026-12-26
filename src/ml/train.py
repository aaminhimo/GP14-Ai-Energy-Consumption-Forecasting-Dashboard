"""Train both energy models from the SQLite measurements table.

Run from the repository root: python -m src.ml.train
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
from uuid import uuid4

import joblib
import pandas as pd

from src.ml.training import chronological_split, train_mode, validate_mode


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT = "gp14-energy-training"


def prepare_features(frame, mode, condition_timing="current"):
    from src.ml.features import CONDITION_COLUMNS, build_features
    data = frame.copy()
    data["timestamp"] = pd.to_datetime(data["timestamp"])
    data = data.sort_values("timestamp").reset_index(drop=True)
    if data["timestamp"].isna().any() or data["timestamp"].duplicated().any():
        raise ValueError("Expected valid and unique measurement timestamps")
    if condition_timing not in ("current", "previous"):
        raise ValueError("Unknown condition timing")
    if mode == "next_step" and condition_timing == "previous":
        # Optional strict forecast: only conditions available before target t.
        # Wadi's original lag calculation and target remain unchanged.
        data[CONDITION_COLUMNS] = data[CONDITION_COLUMNS].shift(1)
    return build_features(data, mode)


class ExperimentTracker:
    """Track on local MLflow; the deployed prediction API needs only joblib."""
    def __init__(self, root, run_version, condition_timing):
        import mlflow
        self.mlflow = mlflow
        self.run_version = run_version
        self.condition_timing = condition_timing
        mlflow.set_tracking_uri("sqlite:///" + (root / "mlflow.db").resolve().as_posix())
        artifact_dir = root / "mlartifacts"
        artifact_dir.mkdir(parents=True, exist_ok=True)
        if mlflow.get_experiment_by_name(EXPERIMENT) is None:
            mlflow.create_experiment(EXPERIMENT, artifact_location=artifact_dir.resolve().as_uri())
        mlflow.set_experiment(EXPERIMENT)

    def _tags(self, mode, algorithm, stage):
        self.mlflow.set_tags({
            "bundle_version": self.run_version,
            "mode": mode,
            "algorithm": algorithm,
            "stage": stage,
            "next_step_conditions": self.condition_timing,
        })

    def candidate(self, mode, algorithm, model, validation):
        with self.mlflow.start_run(run_name=f"{mode}-{algorithm}-candidate"):
            self._tags(mode, algorithm, "candidate")
            params = model.named_steps["model"].get_params(deep=False)
            self.mlflow.log_params({key: str(value) for key, value in params.items()})
            self.mlflow.log_param("scaling", "scale" in model.named_steps)
            if "select" in model.named_steps:
                self.mlflow.log_param("selected_columns", ",".join(model.named_steps["select"].transformers[0][2]))
            self.mlflow.log_metrics({f"val_{key}": value for key, value in validation.items()})
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "candidate.joblib"
                joblib.dump(model, path)
                self.mlflow.log_artifact(str(path))

    def final(self, mode, report, artifact_path, metrics_path):
        baseline = report["baseline"]
        with self.mlflow.start_run(run_name=f"{mode}-{baseline['name']}-baseline"):
            self._tags(mode, baseline["name"], "baseline")
            for partition, prefix in (("validation", "val"), ("test", "test")):
                self.mlflow.log_metrics({
                    f"{prefix}_{key}": value for key, value in baseline[partition].items()
                })
        with self.mlflow.start_run(run_name=f"{mode}-{report['selected_algorithm']}-selected"):
            self._tags(mode, report["selected_algorithm"], "selected")
            for partition, prefix in (("validation", "val"), ("test", "test")):
                self.mlflow.log_metrics({
                    f"{prefix}_{key}": value for key, value in report[partition].items()
                })
            self.mlflow.log_param("beats_baseline", report["beats_baseline_on_test_mae"])
            self.mlflow.log_artifact(str(metrics_path))
            self.mlflow.log_artifact(str(artifact_path))


def train_all(engine, root=ROOT, condition_timing="current", track=True, estimators=None):
    from src.ml.features import MODES, load_measurements
    from src.ml.run_records import save_model_runs

    data = load_measurements(engine)
    if len(data) < 30:
        raise ValueError("Not enough measurements. Run the ingestion loader first.")
    trained_at = datetime.now(timezone.utc).replace(tzinfo=None)
    version = "v0.5.0-" + trained_at.strftime("%Y%m%dT%H%M%S") + "-" + uuid4().hex[:8]
    mode_versions = {mode: f"{version}-{mode}" for mode in MODES}
    tracker = ExperimentTracker(root, version, condition_timing) if track else None
    models, features, reports = {}, {}, {}

    for mode in MODES:
        X, y = prepare_features(data, mode, condition_timing)
        split = chronological_split(X, y, len(data))
        models[mode], reports[mode] = train_mode(
            mode, split, tracker.candidate if tracker else None,
            estimators() if estimators else None,
        )
        features[mode] = X.columns.tolist()

    ordered = data.sort_values("timestamp").reset_index(drop=True)
    end_train = int(len(data) * 0.70)
    end_val = int(len(data) * 0.85)
    report = {
        "version": version,
        "trained_at_utc": trained_at.isoformat() + "Z",
        "source_rows": len(data),
        "target": "appliances_wh",
        "units": "Wh",
        "next_step_conditions": condition_timing,
        "chronological_periods": {
            "train": [str(ordered.timestamp.iloc[0]), str(ordered.timestamp.iloc[end_train-1])],
            "validation": [str(ordered.timestamp.iloc[end_train]), str(ordered.timestamp.iloc[end_val-1])],
            "test": [str(ordered.timestamp.iloc[end_val]), str(ordered.timestamp.iloc[-1])],
        },
        "modes": reports,
        "all_baselines_beaten": all(r["beats_baseline_on_test_mae"] for r in reports.values()),
    }

    model_dir = root / "models"
    model_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = model_dir / "energy_model.joblib"
    metrics_path = model_dir / "metrics.json"
    # Keep a version-specific artifact so older model_runs rows remain valid.
    version_dir = model_dir / "runs" / version
    version_dir.mkdir(parents=True, exist_ok=False)
    version_artifact = version_dir / artifact_path.name
    version_metrics = version_dir / metrics_path.name
    bundle = {
        "version": version,
        "models": models,
        "feature_names": features,
        "model_run_versions": mode_versions,
        "next_step_conditions": condition_timing,
        "target": "appliances_wh",
    }
    joblib.dump(bundle, version_artifact)
    version_metrics.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    save_model_runs(
        engine, mode_versions, reports,
        version_artifact.relative_to(root).as_posix(), trained_at,
    )
    if tracker:
        for mode, result in reports.items():
            tracker.final(mode, result, version_artifact, version_metrics)
    # Canonical paths used by the v0.6.0 prediction API.
    joblib.dump(bundle, artifact_path)
    metrics_path.write_text(version_metrics.read_text(encoding="utf-8"), encoding="utf-8")
    return report


def validation_only(engine, condition_timing="current"):
    """Compare fixed candidate configurations on validation; write no artifacts."""
    from src.ml.features import MODES, load_measurements
    data = load_measurements(engine)
    for mode in MODES:
        X, y = prepare_features(data, mode, condition_timing)
        split = chronological_split(X, y, len(data))
        result = validate_mode(mode, split)
        print(f"\n{mode}: validation MAE only")
        print(f"  {result['baseline']} baseline: {result['baseline_validation']['mae']:.3f} Wh")
        for name, metrics in sorted(result["candidate_validation"].items(),
                                    key=lambda item: item[1]["mae"]):
            print(f"  {name}: {metrics['mae']:.3f} Wh")
        print(f"  Selected: {result['selected_algorithm']}")
    print("\nValidation complete. No test scores or saved models were changed.")


def main():
    from src.backend.app.db import make_engine
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--next-step-conditions", choices=("current", "previous"), default="current",
                        help="Current matches Wadi's feature contract; previous is strict forecasting.")
    parser.add_argument("--validation-only", action="store_true", help="Compare candidates without scoring test or replacing artifacts.")
    args = parser.parse_args()
    engine = make_engine()
    try:
        if args.validation_only:
            validation_only(engine, condition_timing=args.next_step_conditions)
            return 0
        report = train_all(engine, condition_timing=args.next_step_conditions)
    finally:
        engine.dispose()
    for mode, result in report["modes"].items():
        print(f"{mode}: {result['selected_algorithm']}")
        print(f"  validation MAE: {result['validation']['mae']:.3f} Wh")
        print(f"  test MAE: {result['test']['mae']:.3f} Wh, "
              f"RMSE: {result['test']['rmse']:.3f} Wh, R2: {result['test']['r2']:.3f}")
        print(f"  {result['baseline']['name']} baseline test MAE: "
              f"{result['baseline']['test']['mae']:.3f} Wh")
        print(f"  Beats baseline: {result['beats_baseline_on_test_mae']}")
    print(f"Metrics: {ROOT / 'models' / 'metrics.json'}")
    if not report["all_baselines_beaten"]:
        print("Acceptance not met: do not tag v0.5.0; discuss with the team.")
        return 1
    print("Both baseline acceptance checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
