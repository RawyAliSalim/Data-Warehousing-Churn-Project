"""
Shared evaluation helpers so every member reports the SAME metrics in the
SAME format. The master comparison tables are built by stacking these rows.

    from evaluation import (classification_metrics, regression_metrics,
                            clustering_metrics)
"""

import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, davies_bouldin_score, f1_score,
                             mean_absolute_error, mean_squared_error,
                             precision_score, r2_score, recall_score,
                             roc_auc_score, silhouette_score)


def classification_metrics(name, model, X_test, y_test) -> dict:
    """Main metric: F1 for the churn class (1), plus ROC-AUC."""
    y_pred = model.predict(X_test)
    if hasattr(model, "predict_proba"):
        scores = model.predict_proba(X_test)[:, 1]
    else:
        scores = model.decision_function(X_test)
    return {
        "Model": name,
        "Accuracy": accuracy_score(y_test, y_pred),
        "Precision": precision_score(y_test, y_pred),
        "Recall": recall_score(y_test, y_pred),
        "F1": f1_score(y_test, y_pred),
        "ROC_AUC": roc_auc_score(y_test, scores),
    }


def regression_metrics(name, model, X_test, y_test) -> dict:
    """RMSE and MAE in the target's unit (months of tenure), plus R²."""
    y_pred = model.predict(X_test)
    return {
        "Model": name,
        "RMSE": float(np.sqrt(mean_squared_error(y_test, y_pred))),
        "MAE": mean_absolute_error(y_test, y_pred),
        "R2": r2_score(y_test, y_pred),
    }


def clustering_metrics(name, X, labels, churn=None) -> dict:
    """Silhouette (main) and Davies-Bouldin. Noise points (-1) are excluded.

    If churn is given, also reports the number of clusters and the spread
    between the highest and lowest churn rate across clusters.
    """
    labels = np.asarray(labels)
    mask = labels != -1
    n_clusters = len(set(labels[mask]))
    row = {"Model": name, "Clusters": n_clusters,
           "Noise_points": int((~mask).sum())}
    if n_clusters >= 2:
        row["Silhouette"] = silhouette_score(X[mask], labels[mask])
        row["Davies_Bouldin"] = davies_bouldin_score(X[mask], labels[mask])
    else:
        row["Silhouette"] = np.nan
        row["Davies_Bouldin"] = np.nan
    if churn is not None:
        rates = pd.Series(np.asarray(churn)[mask]).groupby(labels[mask]).mean()
        row["Churn_rate_min"] = rates.min()
        row["Churn_rate_max"] = rates.max()
    return row


def results_table(rows) -> pd.DataFrame:
    """Turn a list of metric dicts into a rounded comparison table."""
    return pd.DataFrame(rows).set_index("Model").round(4)
