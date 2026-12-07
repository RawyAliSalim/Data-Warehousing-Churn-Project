# Part II – Data Mining (Group 7)

## Dataset

Our data is the combined table from Phase 1: `Data/All_Customer.csv`, exported from SSMS (staging table `stg_Customer_All`, 512,250 rows × 26 columns, **no header row**). `Data_Preparation.ipynb` shows every step below.

| Source inside the combined file | Rows | Used by the models? |
|---|---|---|
| Telco Customer Churn | 7,043 | **Yes** |
| Customer Churn Master (Dataset 1, training + testing files) | 505,207 | No (reasons below) |

- **Column names** come from the `CREATE TABLE dbo.stg_Customer_All` statement in `SQL/01_create_staging_tables.sql`. `validate_combined()` matches every row back to its source file on (Source_File, Customer_ID): all 512,250 rows match and no value differs, so the names and order are correct.
- **`Churn` is NULL in every exported row**, and 4 Telco columns (`MultipleLines`, `OnlineBackup`, `DeviceProtection`, `StreamingMovies`) were not carried into the staging table. `load_raw()` takes these 5 columns from `Data/WA_Fn-UseC_-Telco-Customer-Churn.csv`, matched one-to-one on `customerID`. Everything else comes from the combined file.
- **Why only the Telco rows:** the two sources are unrelated customer bases that share only 5 attributes (Gender, Senior, Contract, Tenure, Total spend), so the other columns are empty for one source or the other. Dataset 1 also has rules that decide churn completely in its training file (e.g. every customer with Support Calls > 5 churned) but not in its testing file, so a tree scores ~98% on one and ~53% on the other.
- The rebuilt Telco table is identical to the Telco source file, so all results computed before this change are unchanged.

## How the work is split

The TA's minimum is **one algorithm per student and five algorithms for the group**. We keep everything we have: 10 algorithms over all four categories.

| Member | Category | Algorithm 1 | Algorithm 2 | Notebook |
|---|---|---|---|---|
| **Mahmoud Maged** | Classification (Churn) | Decision Tree | Random Forest | `Mahmoud_DM.ipynb` |
| **Mohamed Essam** | Classification (Churn) | Support Vector Machine (SVM) | Gaussian Naive Bayes | `Mohamed_DM.ipynb` |
| **Khaled Waleed** | Regression (tenure) | Linear Regression | Support Vector Regression (SVR) | `Khaled_DM.ipynb` |
| **Rawy Ali Salim** | Clustering | K-Means | Agglomerative (AGNES) | `Rawy_DM.ipynb` |
| _to be assigned_ | Frequent pattern mining | Apriori | FP-Growth | `FrequentPatterns_DM.ipynb` |

Status: Mahmoud, Rawy and the frequent-pattern notebook are run (the frequent-pattern critical analysis is still to be written by its owner). Mohamed and Khaled follow their PDF guides in `Docs/DM_Guides/`.

Don't use an algorithm that belongs to another member.

## Files in this folder

| File | What it is | Who edits it |
|---|---|---|
| `preprocessing.py` | Shared cleaning, encoding, split and scaling. **Everyone imports it.** | Agree with the group before changing anything |
| `evaluation.py` | Shared metric functions, so every result uses the same metrics | Same as above |
| `Data_Preparation.ipynb` | Group part: restores the combined file's headers, validates it, the four pre-processing checks | Group |
| `FrequentPatterns_DM.ipynb` | Apriori vs FP-Growth (association rules) | Its owner |
| `Template_DM.ipynb` | Starter notebook (one category, two algorithms) | Nobody (copy it) |
| `YourName_DM.ipynb` | Your own work | Only you |
| `requirements.txt` | Python libraries | |

## 1. Setup (once)

```powershell
git clone https://github.com/RawyAliSalim/Data-Warehousing-Churn-Project.git
cd Data-Warehousing-Churn-Project
git checkout <your-branch>
git pull origin main
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r DataMining/requirements.txt
python DataMining/preprocessing.py
```
The last command checks the combined file and prints the pre-processing summary. If it ends with `Classification split: train=5634, test=1409`, everything works.

## 2. Pre-processing (required by the module spec, already done in `preprocessing.py`)

| Spec check | Result on our data | What we did |
|---|---|---|
| Missing values | 11 missing `TotalCharges`, all with tenure = 0 (not billed yet); `Churn` missing in the export | Filled with 0; `Churn` restored from the source file |
| Multi-class classification | No. `Churn` is **binary** (26.5% Yes, imbalanced) | `class_weight='balanced'` where supported; F1 as main metric |
| Categorical attributes | 16 text columns | Yes/No → 1/0; 3+ values → one-hot (`drop_first=True`); `customerID` dropped |
| Normalization | Ranges differ (tenure 0–72, TotalCharges 0–8,685) | `StandardScaler`, fitted on the training set only |

## 3. What the shared code gives you

```python
from preprocessing import get_classification_data, get_regression_data, get_clustering_data

# Classification: target Churn (1 = churned), 80/20 stratified, random_state=42
X_train, X_test, y_train, y_test = get_classification_data()            # scaled
X_train, X_test, y_train, y_test = get_classification_data(scale=False) # for tree models

# Regression: target tenure in months. TotalCharges and Churn are removed from the inputs.
X_train, X_test, y_train, y_test = get_regression_data()

# Clustering: all features except Churn, scaled; churn kept aside for profiling
X, churn, raw = get_clustering_data()
```

**Why tenure is the regression target:** we tested the alternatives. `TotalCharges` is almost exactly `tenure × MonthlyCharges` (correlation 0.9996), so a Random Forest predicts it with R² ≈ 0.999 and learns nothing useful. `MonthlyCharges` is fixed by the services a customer has (R² ≈ 0.999). `tenure` (how long a customer stays) is a meaningful business question and is not trivial to predict.

## 4. Metrics (everyone uses these)

| Task | Main metric | Also report |
|---|---|---|
| Classification | **F1 (churn class)** + ROC-AUC | Accuracy, Precision, Recall, confusion matrix |
| Regression | **RMSE** (months) | MAE, R² |
| Clustering | **Silhouette** | Davies–Bouldin, churn % per cluster |
| Frequent patterns | **Support, confidence, lift** | Number of frequent item sets and run time per min support |

Use the functions in `evaluation.py`.

## 5. Your deliverables

1. Every trial kept in the notebook and logged in the trial table (default model → tuned model with `GridSearchCV`, `cv=5`).
2. A comparison table for your 2 algorithms.
3. Plots:
   - Classification: confusion matrices, both ROC curves on one plot, and a metric bar chart.
   - Regression: predicted vs actual, residual plot, and an RMSE/R² bar chart.
   - Clustering: elbow and silhouette plots, a dendrogram, a PCA 2-D scatter, and churn % per cluster.
4. **Critical analysis**: which algorithm is more suitable **and why**, linked to the data (imbalance, non-linearity, scaling, cluster shape), not just the higher score.
5. An explanation of each algorithm **in your own words**. You must be able to explain it in the discussion.

## 6. Group report structure

1. Introduction and explanation of the selected algorithms
2. Dataset and pre-processing (from `Data_Preparation.ipynb`), including the data flow: CSV sources → SSIS → staging → DWH → SSMS export → Python
3. Algorithm implementations and each student's contribution (table above)
4. Comparisons and visualizations
5. Evaluation metrics and why they were chosen
6. Critical analysis and interpretation of the results
7. Conclusion
8. References in IEEE format

## 7. Git rules

- Work only on **your own branch**, and only in **your own notebook**.
- Before you start each day, run `git pull origin main`.
- Commit your notebook **with outputs saved** (plots visible), push your branch, then tell Rawy to merge it.
- Don't commit changes to `preprocessing.py` / `evaluation.py` unless the group agreed.
