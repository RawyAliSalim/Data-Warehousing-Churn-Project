"""
Shared pre-processing for Part II Data Mining (Group 7).

Every member imports this module so all algorithms use the same cleaned
data, the same encoding and the same train/test split. Do not change the
settings below on your own branch; agree changes with the group first.

Data source: Data/All_Customer.csv, the combined table exported from SSMS
(Phase 1 staging table stg_Customer_All, 512,250 rows, no header row).
All 512,249 non-empty records are used. They come from two sources:
Dataset 1 (training + testing files, 505,206 rows) and Telco (7,043 rows).

Usage (from a notebook inside the DataMining folder):

    from preprocessing import (get_classification_data, get_regression_data,
                               get_clustering_data, get_sources)

    X_train, X_test, y_train, y_test = get_classification_data()
    src_test = get_sources().loc[X_test.index]   # source of every test row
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

# Original source files (the ones loaded into staging in Phase 1). They are
# only used to restore Churn (NULL in the export) and to validate the export.
TELCO_FILE = "WA_Fn-UseC_-Telco-Customer-Churn.csv"
TRAIN_FILE = "customer_churn_dataset-training-master.csv"
TEST_FILE = "customer_churn_dataset-testing-master.csv"
TELCO_PATH = DATA_DIR / TELCO_FILE
MASTER_PATHS = {TRAIN_FILE: DATA_DIR / TRAIN_FILE, TEST_FILE: DATA_DIR / TEST_FILE}
TELCO_SOURCE = "Telco Customer Churn"

# Short names used in every per-source table
SOURCE_NAMES = {TELCO_FILE: "Telco",
                TRAIN_FILE: "Dataset 1 (training file)",
                TEST_FILE: "Dataset 1 (testing file)"}
SOURCE_ORDER = list(SOURCE_NAMES.values())

# The two sources name contract lengths differently; both become months
CONTRACT_MONTHS = {"Monthly": 1, "Month-to-month": 1, "Quarterly": 3,
                   "Annual": 12, "One year": 12, "Two year": 24}

# Numeric columns that exist in one source only ("not applicable" in the other)
ONE_SOURCE_NUMERIC = ["Age", "Usage_Frequency", "Support_Calls",
                      "Payment_Delay", "Last_Interaction", "Monthly_Charges"]
# Yes/No text columns (Telco only; "N/A" for Dataset 1 -> 0)
YES_NO_COLS = ["Partner", "Dependents", "Phone_Service", "Online_Security",
               "Tech_Support", "Streaming_TV", "Paperless_Billing"]
# Text columns with 3+ values -> one-hot encoded, first category dropped
MULTI_COLS = ["Internet_Service", "Payment_Method", "Subscription_Type"]

# Regression: target tenure; these inputs would give the answer away
REGRESSION_TARGET = "Tenure_Months"
REGRESSION_LEAKS = ["Total_Spend", "Monthly_Charges"]  # Telco: spend ≈ tenure x monthly


# ---------------------------------------------------------------------------
# Step 1 - load, restore headers and Churn
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _read_combined() -> pd.DataFrame:
    return pd.read_csv(COMBINED_PATH, header=None, names=COMBINED_COLUMNS,
                       encoding="utf-8-sig", na_values=["NULL", "N/A", ""],
                       keep_default_na=False, dtype={"Customer_ID": str},
                       low_memory=False)


def load_combined() -> pd.DataFrame:
    """The combined SSMS export (512,250 rows x 26 columns) with its headers.

    'NULL' (numeric columns) and 'N/A' (text columns) are the two markers the
    export uses for "this source has no such attribute"; both become NaN.
    The file is read once per session and a copy is returned each time.
    """
    return _read_combined().copy()


def _source_churn() -> pd.DataFrame:
    """Churn of every customer, taken from the three source files.

    Key = (Source_File, Customer_ID). Customer_ID alone is not unique: the
    training and testing files of Dataset 1 reuse 62,995 of the same IDs.
    """
    telco = pd.read_csv(TELCO_PATH, usecols=["customerID", "Churn"])
    parts = [pd.DataFrame({"Source_File": TELCO_FILE,
                           "Customer_ID": telco["customerID"],
                           "Churn": (telco["Churn"] == "Yes").astype(int)})]
    for name, path in MASTER_PATHS.items():
        src = pd.read_csv(path, usecols=["CustomerID", "Churn"]).dropna(how="all")
        parts.append(pd.DataFrame({"Source_File": name,
                                   "Customer_ID": src["CustomerID"].astype(int).astype(str),
                                   "Churn": src["Churn"].astype(int)}))
    return pd.concat(parts, ignore_index=True)


@lru_cache(maxsize=1)
def _load_all() -> pd.DataFrame:
    comb = _read_combined()
    df = comb[comb["Customer_ID"].notna()].drop(columns="Churn")  # 1 empty row
    df = df.merge(_source_churn(), on=["Source_File", "Customer_ID"],
                  how="left", validate="one_to_one")
    if df["Churn"].isna().any():
        raise ValueError("Some customers were not found in their source file")
    df["Source"] = df["Source_File"].map(SOURCE_NAMES)
    df["Contract_Months"] = df["Contract_Type"].map(CONTRACT_MONTHS)
    # 11 Telco customers with tenure 0 have no Total_Spend: not billed yet -> 0
    df.loc[df["Total_Spend"].isna() & (df["Tenure_Months"] == 0), "Total_Spend"] = 0.0
    df["Tenure_Months"] = df["Tenure_Months"].astype(int)
    return df.sort_values("StagingID").reset_index(drop=True)


def load_all() -> pd.DataFrame:
    """All 512,249 non-empty records, cleaned, with readable values.

    - the completely empty row of the training file is dropped,
    - Churn (NULL in the export) is restored from the source files (1 = churned),
    - Source: short name of the source file,
    - Contract_Months: both sources' contract names converted to months,
    - Total_Spend of the 11 not-yet-billed Telco customers set to 0.
    """
    return _load_all().copy()


def get_sources() -> pd.Series:
    """Source of every record, indexed like the X / y returned below."""
    return load_all()["Source"]


# ---------------------------------------------------------------------------
# Step 2 - encode (26 numeric features)
# ---------------------------------------------------------------------------
def encode(df: pd.DataFrame) -> pd.DataFrame:
    """Turn the cleaned records into numeric features.

    - is_telco: 1 for Telco rows, so models know which source a row is from
    - Gender (Male = 1), Senior_Citizen (Yes = 1)
    - Contract_Months, Tenure_Months, Total_Spend (both sources)
    - numeric columns of one source only: filled with the median of the
      source that has them (they are "not applicable", not unknown; is_telco
      tells the model which rows were filled)
    - Yes/No columns (Telco only): Yes = 1, No / not applicable = 0
    - 3+ value columns: one-hot, first category dropped; rows of the other
      source get 0 in every column of the group
    """
    X = pd.DataFrame(index=df.index)
    X["is_telco"] = (df["Source_Dataset"] == TELCO_SOURCE).astype(int)
    X["Gender"] = (df["Gender"] == "Male").astype(int)
    X["Senior_Citizen"] = (df["Senior_Citizen"] == "Yes").astype(int)
    for col in ["Contract_Months", "Tenure_Months", "Total_Spend"]:
        X[col] = df[col].astype(float)
    for col in ONE_SOURCE_NUMERIC:
        X[col] = df[col].fillna(df[col].median())
    for col in YES_NO_COLS:
        X[col] = (df[col] == "Yes").astype(int)
    for col in MULTI_COLS:
        dummies = pd.get_dummies(df[col], prefix=col, dtype=int)
        X = X.join(dummies.drop(columns=dummies.columns[0]))
    return X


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
    """Target = Churn (binary: 1 = churned) on all 512,249 records.

    80/20 split, stratified by source AND churn, so the test set has the same
    mix of sources and churn rates as the training set.
    scale=True  -> distance/margin models (SVM, KNN, Naive Bayes, ...)
    scale=False -> tree models (Decision Tree); KNN scales inside its own pipeline
    Returns X_train, X_test, y_train, y_test.
    """
    df = load_all()
    X, y = encode(df), df["Churn"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_STATE,
        stratify=df["Source"] + "|" + y.astype(str))
    if scale:
        X_train, X_test, _ = _scale(X_train, X_test)
    return X_train, X_test, y_train, y_test


def get_regression_data(scale: bool = True):
    """Target = Tenure_Months (months the customer has stayed), all records.

    Total_Spend and Monthly_Charges are removed from the inputs: for Telco,
    Total_Spend is almost exactly tenure x Monthly_Charges, so keeping them
    would leak the answer. Churn is not an input (it is the classification
    target). The target is NOT scaled, so RMSE and MAE stay in months.
    Split stratified by source. Returns X_train, X_test, y_train, y_test.
    """
    df = load_all()
    X = encode(df).drop(columns=[REGRESSION_TARGET] + REGRESSION_LEAKS)
    y = df[REGRESSION_TARGET]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_STATE,
        stratify=df["Source"])
    if scale:
        X_train, X_test, _ = _scale(X_train, X_test)
    return X_train, X_test, y_train, y_test


def get_clustering_data():
    """All 26 features of all 512,249 records, scaled. No split.

    Churn is returned separately so you can compute the churn rate of each
    cluster AFTER clustering (it must not be used to build the clusters).
    Returns X_scaled (DataFrame), churn (Series), records (load_all(): the
    readable values, for choosing features and profiling clusters).
    """
    df = load_all()
    X = encode(df)
    X_scaled = pd.DataFrame(StandardScaler().fit_transform(X),
                            columns=X.columns, index=X.index)
    return X_scaled, df["Churn"], df


def sample_rows(X, y=None, n: int = 20_000, random_state: int = RANDOM_STATE):
    """A stratified random sample of n rows (same source mix, and the same
    churn rate per source when y is the Churn label).

    For algorithms that cannot train on 400,000+ rows (kernel SVM, SVR,
    Agglomerative clustering). Returns X_sample (and y_sample if y is given).
    """
    strata = get_sources().loc[X.index]
    if y is not None and pd.Series(y).nunique() == 2:
        strata = strata + "|" + pd.Series(y, index=X.index).astype(str)
    idx, _ = train_test_split(X.index, train_size=n, stratify=strata,
                              random_state=random_state)
    idx = X.index[X.index.isin(idx)]  # keep the original row order
    return (X.loc[idx], y.loc[idx]) if y is not None else X.loc[idx]


# ---------------------------------------------------------------------------
# Checks: the export against the source files, and the four spec checks
# ---------------------------------------------------------------------------
# Combined (staging) name -> original Telco name, used by validate_combined()
TELCO_RENAME = {
    "Customer_ID": "customerID", "Gender": "gender",
    "Senior_Citizen": "SeniorCitizen", "Partner": "Partner",
    "Dependents": "Dependents", "Tenure_Months": "tenure",
    "Phone_Service": "PhoneService", "Internet_Service": "InternetService",
    "Online_Security": "OnlineSecurity", "Tech_Support": "TechSupport",
    "Streaming_TV": "StreamingTV", "Contract_Type": "Contract",
    "Paperless_Billing": "PaperlessBilling", "Payment_Method": "PaymentMethod",
    "Monthly_Charges": "MonthlyCharges", "Total_Spend": "TotalCharges"}


def validate_combined() -> pd.DataFrame:
    """Check the combined export against the three source files.

    Every row is matched back to its source row on (Source_File, Customer_ID)
    and every exported value is compared. Prints one line per check and
    returns the number of rows per source.
    """
    comb = load_combined()
    print(f"Combined file: {comb.shape[0]:,} rows x {comb.shape[1]} columns")
    print(f"StagingID unique: {comb['StagingID'].is_unique}; "
          f"(Source_File, Customer_ID) unique: "
          f"{not comb.duplicated(['Source_File', 'Customer_ID']).any()}")
    print(f"Churn non-NULL rows: {comb['Churn'].notna().sum()} "
          f"(target missing in the export -> restored from the source files)")
    empty = comb["Customer_ID"].isna()
    print(f"Completely empty rows (also empty in the training file): {empty.sum()}")

    src = pd.read_csv(TELCO_PATH)
    src["TotalCharges"] = pd.to_numeric(src["TotalCharges"].str.strip()
                                        .replace("", np.nan))
    src["SeniorCitizen"] = src["SeniorCitizen"].map({1: "Yes", 0: "No"})
    tel = comb[comb["Source_Dataset"] == TELCO_SOURCE].rename(columns=TELCO_RENAME)
    m = tel.merge(src, on="customerID", suffixes=("", "_src"))
    bad = {c: int((m[c].fillna(-1) != m[c + "_src"].fillna(-1)).sum())
           for c in TELCO_RENAME.values() if c != "customerID"}
    print(f"{TELCO_FILE}: {len(m):,} of {len(src):,} rows matched; "
          f"mismatching values: {sum(bad.values())}")
    print(f"   Telco columns not carried into the staging table: "
          f"{[c for c in src.columns if c not in tel.columns]}")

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


def summary() -> None:
    """The four pre-processing checks from the module spec, on all records."""
    comb = load_combined()
    df = load_all()
    print(f"Records: {len(comb):,} in the export -> {len(df):,} used "
          f"(1 completely empty row dropped)")
    print("Rows per source:", df["Source"].value_counts()
          .reindex(SOURCE_ORDER).to_dict())
    print("1) Missing values: Churn NULL in every exported row -> restored "
          "from the source files; Total_Spend missing for 11 Telco customers "
          "with tenure 0 -> 0; columns of one source only -> 'not applicable' "
          "(median / 0, plus the is_telco flag)")
    rates = df.groupby("Source")["Churn"].mean().reindex(SOURCE_ORDER).round(3)
    print(f"2) Churn is binary, not multi-class. Overall churn rate "
          f"{df['Churn'].mean():.3f}; per source: {rates.to_dict()}")
    print(f"3) Categorical attributes: Gender, Senior_Citizen, Contract_Type, "
          f"{', '.join(YES_NO_COLS + MULTI_COLS)}")
    print("4) Numeric ranges before scaling:")
    num = ["Tenure_Months", "Total_Spend", "Contract_Months"] + ONE_SOURCE_NUMERIC
    print(df[num].describe().loc[["min", "max"]].round(2).to_string())
    X = encode(df)
    print(f"Encoded features: {X.shape[1]}")
    Xtr, Xte, _, _ = get_classification_data(scale=False)
    print(f"Classification split: train={len(Xtr):,}, test={len(Xte):,}")


if __name__ == "__main__":
    print(validate_combined(), end="\n\n")
    summary()
