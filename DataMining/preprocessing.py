"""
Shared pre-processing for Part II Data Mining (Group 7).

Every member imports this module so all algorithms use the same cleaned
data, the same encoding and the same train/test split. Do not change the
settings below on your own branch; agree changes with the group first.

Data source: Data/All_Customer.csv, the combined table exported from SSMS
(Phase 1 staging table stg_Customer_All, no header row). It holds two
unrelated sources: Dataset 1 (505,207 rows) and Telco (7,043 rows). They
share almost no attributes, so the models use the Telco customers only;
see validate_combined() and the README for the checks and the reasons.

Usage (from a notebook inside the DataMining folder):

    from preprocessing import (get_classification_data,
                               get_regression_data,
                               get_clustering_data)

    X_train, X_test, y_train, y_test = get_classification_data()
"""

from functools import lru_cache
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

DATA_DIR = Path(__file__).resolve().parent.parent / "Data"

# Combined dataset exported from SSMS (table Churn_Staging.dbo.stg_Customer_All,
# built in Phase 1). The export has NO header row; the names and order below
# are copied from the CREATE TABLE in SQL/01_create_staging_tables.sql.
COMBINED_PATH = DATA_DIR / "All_Customer.csv"
COMBINED_COLUMNS = [
    "StagingID", "Source_Dataset", "Source_File", "Customer_ID", "Gender",
    "Age", "Senior_Citizen", "Partner", "Dependents", "Subscription_Type",
    "Internet_Service", "Phone_Service", "Online_Security", "Tech_Support",
    "Streaming_TV", "Contract_Type", "Paperless_Billing", "Payment_Method",
    "Tenure_Months", "Usage_Frequency", "Support_Calls", "Payment_Delay",
    "Last_Interaction", "Monthly_Charges", "Total_Spend", "Churn"]

# Original source files (the ones loaded into staging in Phase 1)
TELCO_PATH = DATA_DIR / "WA_Fn-UseC_-Telco-Customer-Churn.csv"
MASTER_PATHS = {
    "customer_churn_dataset-training-master.csv":
        DATA_DIR / "customer_churn_dataset-training-master.csv",
    "customer_churn_dataset-testing-master.csv":
        DATA_DIR / "customer_churn_dataset-testing-master.csv"}
TELCO_SOURCE = "Telco Customer Churn"

# Combined (staging) name -> original Telco name
TELCO_RENAME = {
    "Customer_ID": "customerID", "Gender": "gender",
    "Senior_Citizen": "SeniorCitizen", "Partner": "Partner",
    "Dependents": "Dependents", "Tenure_Months": "tenure",
    "Phone_Service": "PhoneService", "Internet_Service": "InternetService",
    "Online_Security": "OnlineSecurity", "Tech_Support": "TechSupport",
    "Streaming_TV": "StreamingTV", "Contract_Type": "Contract",
    "Paperless_Billing": "PaperlessBilling", "Payment_Method": "PaymentMethod",
    "Monthly_Charges": "MonthlyCharges", "Total_Spend": "TotalCharges"}

# Not usable from the combined export, so taken from the Telco source file by
# customerID: Churn is NULL in every exported row, and the Phase 1 merge did
# not carry these four service columns into stg_Customer_All.
RESTORED_FROM_SOURCE = ["MultipleLines", "OnlineBackup", "DeviceProtection",
                        "StreamingMovies", "Churn"]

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
@lru_cache(maxsize=1)
def _read_combined() -> pd.DataFrame:
    return pd.read_csv(COMBINED_PATH, header=None, names=COMBINED_COLUMNS,
                       encoding="utf-8-sig", na_values=["NULL", "N/A", ""],
                       keep_default_na=False, dtype={"Customer_ID": str},
                       low_memory=False)


def load_combined() -> pd.DataFrame:
    """Read the combined SSMS export (512,250 rows x 26 columns) with headers.

    'NULL' (numeric columns) and 'N/A' (text columns) are the two markers
    the export uses for "this source has no such attribute"; both become NaN.
    Customer_ID stays text: Telco IDs look like '7590-VHVEG'.
    The file is read once per session and a copy is returned each time.
    """
    return _read_combined().copy()


def load_raw() -> pd.DataFrame:
    """The Telco customers from the combined dataset, in the original layout
    (7,043 rows x 21 columns), so all notebooks work unchanged.

    1. Take the Telco rows of the combined file, in StagingID order (the
       same order as the source file, which keeps the train/test split
       identical).
    2. Rename the staging columns back to the Telco names and turn
       Senior_Citizen 'Yes'/'No' back into 1/0.
    3. Add the columns the export cannot provide (RESTORED_FROM_SOURCE)
       from the Telco source file, matched on customerID (one-to-one).
    """
    comb = load_combined()
    telco = (comb[comb["Source_Dataset"] == TELCO_SOURCE]
             .sort_values("StagingID")
             .rename(columns=TELCO_RENAME)[list(TELCO_RENAME.values())])
    telco["SeniorCitizen"] = (telco["SeniorCitizen"] == "Yes").astype(int)
    telco["tenure"] = telco["tenure"].astype(int)  # read as float: column has NULLs
    source = pd.read_csv(TELCO_PATH)
    df = telco.merge(source[["customerID"] + RESTORED_FROM_SOURCE],
                     on="customerID", how="left", validate="one_to_one")
    if df[RESTORED_FROM_SOURCE].isna().any().any():
        raise ValueError("Some Telco customers were not found in the source file")
    return df[source.columns].reset_index(drop=True)


def validate_combined() -> pd.DataFrame:
    """Check the combined export against the three source files.

    Every row is matched back to its source row on (Source_File, Customer_ID):
    Customer_ID alone is not a key, because the training and testing files
    of Dataset 1 reuse 62,995 of the same IDs. Prints one line per check and
    returns a small table of rows per source.
    """
    comb = load_combined()
    print(f"Combined file: {comb.shape[0]:,} rows x {comb.shape[1]} columns")
    print(f"StagingID unique: {comb['StagingID'].is_unique}; "
          f"(Source_File, Customer_ID) unique: "
          f"{not comb.duplicated(['Source_File', 'Customer_ID']).any()}")
    print(f"Churn non-NULL rows: {comb['Churn'].notna().sum()} "
          f"(target missing in the export -> restored from the source file)")
    empty = comb["Customer_ID"].isna()
    print(f"Completely empty rows (also empty in the training file): {empty.sum()}")

    # Telco: compare every exported column with the source file
    src = pd.read_csv(TELCO_PATH)
    src["TotalCharges"] = pd.to_numeric(src["TotalCharges"].str.strip()
                                        .replace("", np.nan))
    src["SeniorCitizen"] = src["SeniorCitizen"].map({1: "Yes", 0: "No"})
    tel = comb[comb["Source_Dataset"] == TELCO_SOURCE].rename(columns=TELCO_RENAME)
    m = tel.merge(src, on="customerID", suffixes=("", "_src"))
    bad = {c: int((m[c].fillna(-1) != m[c + "_src"].fillna(-1)).sum())
           for c in TELCO_RENAME.values() if c != "customerID"}
    print(f"Telco rows matched to source: {len(m)} of {len(src)}; "
          f"mismatching values: {sum(bad.values())}")
    print(f"Telco source columns missing from the export: "
          f"{[c for c in src.columns if c not in tel.columns]}")

    # Dataset 1: training + testing files
    pairs = {"Age": "Age", "Tenure_Months": "Tenure",
             "Usage_Frequency": "Usage Frequency",
             "Support_Calls": "Support Calls", "Payment_Delay": "Payment Delay",
             "Last_Interaction": "Last Interaction", "Total_Spend": "Total Spend",
             "Gender": "Gender", "Subscription_Type": "Subscription Type",
             "Contract_Type": "Contract Length"}
    for name, path in MASTER_PATHS.items():
        src = pd.read_csv(path).dropna(how="all")
        src["Customer_ID"] = src["CustomerID"].astype(int).astype(str)
        part = comb[(comb["Source_File"] == name) & ~empty]
        m = part.merge(src, on="Customer_ID", suffixes=("", "_src"))
        bad = sum(int((m[a] != m[b if b not in part.columns else b + "_src"])
                      .sum()) for a, b in pairs.items())
        print(f"{name}: {len(m):,} of {len(src):,} rows matched; "
              f"mismatching values: {bad}")
    return comb.groupby(["Source_Dataset", "Source_File"]).size().to_frame("rows")


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Fix missing values and data types.

    TotalCharges is missing for 11 customers. All 11 have tenure = 0 and
    have not been billed yet, so the correct value is 0 (not the mean, and
    the rows should not be dropped).
    """
    df = df.copy()
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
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
    missing = raw["TotalCharges"].isna()
    blanks = int(missing.sum())
    tenure_of_blanks = [int(t) for t in raw.loc[missing, "tenure"].unique()]
    text_cols = [c for c in raw.columns
                 if not pd.api.types.is_numeric_dtype(raw[c])
                 and c not in ("customerID", "TotalCharges")]
    enc = get_clean_encoded()
    churn_share = enc["Churn"].value_counts(normalize=True).round(3)

    print(f"Telco rows rebuilt from the combined file: {raw.shape}")
    print(f"Missing values: TotalCharges is missing in {blanks} rows "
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
    print(validate_combined(), end="\n\n")
    summary()

