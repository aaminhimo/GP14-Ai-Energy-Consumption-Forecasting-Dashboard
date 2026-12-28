"""Load a trusted, project-generated v0.5.0 model bundle for inference."""
from dataclasses import dataclass
import logging
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

import joblib
from sklearn.utils.validation import check_is_fitted

from src.ml.features import MODES, TARGET, feature_names

MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "energy_model.joblib"
logger = logging.getLogger(__name__)


class ModelUnavailableError(RuntimeError):
    """No usable trained model (or corresponding model-run record) exists."""


@dataclass(frozen=True)
class ModelBundle:
    version: str
    models: Mapping[str, Any]
    feature_names: Mapping[str, tuple[str, ...]]
    model_run_versions: Mapping[str, str]
    next_step_conditions: str


class ModelStore:
    """Keep one validated bundle in memory; loading never trains a model."""

    def __init__(self):
        self._bundle: ModelBundle | None = None

    def load(self, path=MODEL_PATH) -> bool:
        # Only load artifacts from a trusted location: joblib can execute code.
        self._bundle = None
        try:
            raw = joblib.load(path)
            if not isinstance(raw, dict) or raw.get("target") != TARGET:
                raise ValueError("incorrect model target or bundle format")
            version = raw["version"]
            if not isinstance(version, str) or not version.strip():
                raise ValueError("missing bundle version")
            timing = raw["next_step_conditions"]
            if timing not in ("current", "previous"):
                raise ValueError("invalid next-step timing")
            models = raw["models"]
            names = raw["feature_names"]
            versions = raw["model_run_versions"]
            if any(set(mapping) != set(MODES) for mapping in (models, names, versions)):
                raise ValueError("bundle must contain both prediction modes")
            for mode in MODES:
                if list(names[mode]) != feature_names(mode):
                    raise ValueError(f"incompatible feature order for {mode}")
                if versions[mode] != f"{version}-{mode}":
                    raise ValueError(f"incompatible run version for {mode}")
                model = models[mode]
                if not callable(getattr(model, "predict", None)):
                    raise ValueError(f"model cannot predict: {mode}")
                check_is_fitted(model)
                if list(getattr(model, "feature_names_in_", names[mode])) != list(names[mode]):
                    raise ValueError(f"model feature names do not match metadata: {mode}")
                if getattr(model, "n_features_in_", len(names[mode])) != len(names[mode]):
                    raise ValueError(f"model feature count does not match metadata: {mode}")
            self._bundle = ModelBundle(
                version, MappingProxyType(dict(models)),
                MappingProxyType({mode: tuple(names[mode]) for mode in MODES}),
                MappingProxyType(dict(versions)), timing,
            )
            return True
        except Exception as error:
            # Unreadable, missing, malformed or incompatible artifacts must
            # not prevent historical measurements or health from working.
            logger.warning("Model unavailable at %s: %s", path, error)
            return False

    def clear(self):
        self._bundle = None

    def is_loaded(self) -> bool:
        return self._bundle is not None

    def get_bundle(self) -> ModelBundle:
        bundle = self._bundle
        if bundle is None:
            raise ModelUnavailableError("model unavailable; run the training pipeline")
        return bundle

    def get_model_version(self) -> str:
        return self.get_bundle().version

    def get_model(self, mode):
        return self.get_bundle().models[mode]

    def get_model_run_version(self, mode):
        return self.get_bundle().model_run_versions[mode]

    @property
    def next_step_conditions(self):
        return self.get_bundle().next_step_conditions


model_store = ModelStore()
