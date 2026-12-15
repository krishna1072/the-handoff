"""A plain rule and a gradient boosting model, with a time-based split."""
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier


def baseline_score(X):
    """Rule: bought the category in the 4 weeks before the cutoff (1) or not (0)."""
    return (X["cat_trips_last_4w"] > 0).astype(float).to_numpy()


def fit_model(X_train, y_train, seed):
    model = HistGradientBoostingClassifier(
        max_iter=150, learning_rate=0.08, max_depth=4, random_state=seed
    )
    model.fit(X_train, y_train)
    return model


def model_score(model, X):
    return model.predict_proba(X)[:, 1]


def pick_features(X, allowed):
    """allowed is 'all' or a list of feature names a person approved."""
    if allowed == "all":
        return list(X.columns)
    missing = [f for f in allowed if f not in X.columns]
    if missing:
        raise ValueError(f"features_allowed names unknown features: {missing}")
    return list(allowed)
