"""
Shared pre-processing for Part II Data Mining (Group 7).

Every member imports this module so all 8 algorithms use the same cleaned
data, the same encoding and the same train/test split. Do not change the
settings below on your own branch; agree changes with the group first.

Usage (from a notebook inside the DataMining folder):

    from preprocessing import (get_classification_data,
                               get_regression_data,
                               get_clustering_data)

    X_train, X_test, y_train, y_test = get_classification_data()
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

# ---------------------------------------------------------------------------
# Common settings (agreed in the group plan)
# ---------------------------------------------------------------------------
RANDOM_STATE = 42
TEST_SIZE = 0.20
CV_FOLDS = 5

DATA_PATH = (Path(__file__).resolve().parent.parent
             / "Data" / "WA_Fn-UseC_-Telco-Customer-Churn.csv")

# Text columns with only two values -> label encoded to 0/1
BINARY_COLS = ["gender", "Partner", "Dependents", "PhoneService",
               "PaperlessBilling"]

# Text columns with three or more values -> one-hot encoded (drop_first=True)
MULTI_COLS = ["MultipleLines", "InternetService", "OnlineSecurity",
              "OnlineBackup", "DeviceProtection", "TechSupport",
              "StreamingTV", "StreamingMovies", "Contract", "PaymentMethod"]

NUMERIC_COLS = ["tenure", "MonthlyCharges", "TotalCharges"]


# ---------------------------------------------------------------------------
# Step 1 - load and clean
# ---------------------------------------------------------------------------
def load_raw() -> pd.DataFrame:
    """Read the Telco CSV exactly as it is on disk (7,043 rows x 21 columns)."""
    return pd.read_csv(DATA_PATH)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Fix missing values and data types.

    TotalCharges is stored as text and 11 rows contain a blank string. All 11
    are customers with tenure = 0 who have not been billed yet, so the correct
    value is 0 (not the mean, and the rows should not be dropped).
    """
    df = df.copy()
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"].str.strip()
                                       .replace("", np.nan))
    df["TotalCharges"] = df["TotalCharges"].fillna(0.0)
    df = df.drop(columns=["customerID"])  # identifier, no predictive meaning
    return df


# ---------------------------------------------------------------------------
# Step 2 - encode categorical attributes
# ---------------------------------------------------------------------------
def encode(df: pd.DataFrame) -> pd.DataFrame:
    """Turn every text column into numbers.

    - Churn (target): Yes -> 1, No -> 0
    - gender: Male -> 1, Female -> 0
    - other Yes/No columns: Yes -> 1, No -> 0
    - columns with 3+ values: one-hot encoding with drop_first=True
    SeniorCitizen is already 0/1 in the file.
    """
    df = df.copy()
    df["Churn"] = (df["Churn"] == "Yes").astype(int)
    df["gender"] = (df["gender"] == "Male").astype(int)
    for col in BINARY_COLS:
        if col != "gender":
            df[col] = (df[col] == "Yes").astype(int)
    df = pd.get_dummies(df, columns=MULTI_COLS, drop_first=True, dtype=int)
    return df


def get_clean_encoded() -> pd.DataFrame:
    """Load + clean + encode. 7,043 rows, all numeric, Churn included."""
    return encode(clean(load_raw()))


# ---------------------------------------------------------------------------
# Step 3 - split and normalise (one function per task)
# ---------------------------------------------------------------------------
def _scale(X_train, X_test):
    """StandardScaler fitted on the training set only (no leakage)."""
    scaler = StandardScaler().fit(X_train)
    X_train_s = pd.DataFrame(scaler.transform(X_train),
                             columns=X_train.columns, index=X_train.index)
    X_test_s = pd.DataFrame(scaler.transform(X_test),
                            columns=X_test.columns, index=X_test.index)
    return X_train_s, X_test_s, scaler


def get_classification_data(scale: bool = True):
    """Target = Churn (binary: 1 = churned). 80/20 stratified split.

    scale=True  -> for KNN, SVM, Logistic Regression, MLP, Naive Bayes
    scale=False -> tree models (Decision Tree, Random Forest, Gradient Boosting)
    Returns X_train, X_test, y_train, y_test.
    """
    df = get_clean_encoded()
    X = df.drop(columns=["Churn"])
    y = df["Churn"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, stratify=y, random_state=RANDOM_STATE)
    if scale:
        X_train, X_test, _ = _scale(X_train, X_test)
    return X_train, X_test, y_train, y_test


def get_regression_data(scale: bool = True):
    """Target = tenure (months the customer has stayed with the company).

    TotalCharges is removed from the inputs because it is almost exactly
    tenure x MonthlyCharges (correlation 0.9996), so keeping it would leak
    the answer. Churn is removed because it is the classification target.
    The target is NOT scaled, so RMSE and MAE stay in months.
    Returns X_train, X_test, y_train, y_test.
    """
    df = get_clean_encoded()
    X = df.drop(columns=["tenure", "TotalCharges", "Churn"])
    y = df["tenure"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_STATE)
    if scale:
        X_train, X_test, _ = _scale(X_train, X_test)
    return X_train, X_test, y_train, y_test


def get_clustering_data():
    """All features except Churn, scaled on the full data set.

    Clustering is unsupervised, so there is no train/test split. Churn is
    returned separately so you can compute the churn rate of each cluster
    AFTER clustering (it must not be used to build the clusters).
    Returns X_scaled (DataFrame), churn (Series), raw (cleaned, unencoded
    DataFrame for profiling clusters with readable values).
    """
    raw = clean(load_raw())
    df = encode(raw)
    churn = df["Churn"]
    X = df.drop(columns=["Churn"])
    X_scaled = pd.DataFrame(StandardScaler().fit_transform(X),
                            columns=X.columns, index=X.index)
    return X_scaled, churn, raw


# ---------------------------------------------------------------------------
# Pre-processing summary (numbers for the Dataset section of the report)
# ---------------------------------------------------------------------------
def summary() -> None:
    raw = load_raw()
    blanks = (raw["TotalCharges"].str.strip() == "").sum()
    tenure_of_blanks = [int(t) for t in
                        raw.loc[raw["TotalCharges"].str.strip() == "",
                                "tenure"].unique()]
    text_cols = [c for c in raw.columns
                 if not pd.api.types.is_numeric_dtype(raw[c])
                 and c not in ("customerID", "TotalCharges")]
    enc = get_clean_encoded()
    churn_share = enc["Churn"].value_counts(normalize=True).round(3)

    print(f"Raw shape: {raw.shape}")
    print(f"Missing values: TotalCharges has {blanks} blank strings "
          f"(tenure of those rows: {tenure_of_blanks}) -> filled with 0")
    print(f"Categorical (text) columns: {len(text_cols)} -> {text_cols}")
    print(f"Target Churn is binary, not multi-class. Share: "
          f"No={churn_share[0]}, Yes={churn_share[1]} (imbalanced)")
    print(f"Numeric ranges before scaling:")
    print(clean(raw)[NUMERIC_COLS].describe().loc[["min", "max"]].round(2))
    print(f"Encoded shape (incl. Churn): {enc.shape}")
    Xtr, Xte, _, _ = get_classification_data()
    print(f"Classification split: train={len(Xtr)}, test={len(Xte)}")


if __name__ == "__main__":
    summary()
