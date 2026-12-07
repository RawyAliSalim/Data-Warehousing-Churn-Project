# Part II – Data Mining (Group 7)

## Dataset

Our data is the combined table from Phase 1: `Data/All_Customer.csv`, exported from SSMS (staging table `stg_Customer_All`, 512,250 rows × 26 columns, **no header row**). **All 512,249 non-empty records are used.** `Data_Preparation.ipynb` shows every step below.

| Source inside the combined file | Records | Churn rate |
|---|---|---|
| Telco Customer Churn | 7,043 | 26.5% |
| Dataset 1, training file | 440,832 (+1 completely empty row, dropped) | 56.7% |
| Dataset 1, testing file | 64,374 | 47.4% |
| **Total used** | **512,249** | 55.1% |

- **Column names** come from the `CREATE TABLE dbo.stg_Customer_All` statement in `SQL/01_create_staging_tables.sql`. `validate_combined()` matches every record back to its source file on (Source_File, Customer_ID): all 512,250 match and no value differs, so the names and order are correct.
- **`Churn` is NULL in every exported record.** `load_all()` restores it from the three source files with the same key. Every other attribute comes from the combined file.
- **Two sources, one table.** The sources share only 5 attributes (Gender, Senior, Contract, Tenure, Total spend). Contract names of both sources are converted to months; attributes of one source only are encoded as "not applicable" (median for numbers, 0 for Yes/No and one-hot columns), plus an `is_telco` flag. See `encode()`.
- **Results are reported per source.** Dataset 1's training file contains rules that decide churn completely (e.g. every customer with more than 5 support calls churned), its testing file does not, and Telco behaves differently again. 86% of the records come from the training file, so the overall score alone would hide this. Every member reports metrics for the whole test set **and** per source (`metrics_by_source()`).

## How the work is split

The TA's minimum is **one algorithm per student and five algorithms for the group**. We keep everything we have: 10 algorithms over all four categories.

| Member | Category | Algorithm 1 | Algorithm 2 | Notebook |
|---|---|---|---|---|
| **Mahmoud Maged** | Classification (Churn) | Decision Tree | Random Forest | `Mahmoud_DM.ipynb` |
| **Mohamed Essam** | Classification (Churn) | Support Vector Machine (SVM) | Gaussian Naive Bayes | `Mohamed_DM.ipynb` |
| **Khaled Waleed** | Regression (tenure) | Linear Regression | Support Vector Regression (SVR) | `Khaled_DM.ipynb` |
| **Rawy Ali Salim** | Clustering | K-Means | Agglomerative (AGNES) | `Rawy_DM.ipynb` |
| _to be assigned_ | Frequent pattern mining | Apriori | FP-Growth | `FrequentPatterns_DM.ipynb` |

Status: Mahmoud, Rawy and the frequent-pattern notebook are run on all records (the frequent-pattern critical analysis is still to be written by its owner). Mohamed and Khaled follow their PDF guides in `Docs/DM_Guides/`.

Don't use an algorithm that belongs to another member.

### Algorithms that cannot train on 400,000+ records

Kernel SVM, SVR and Agglomerative clustering compare every pair of records, so their cost grows with the square of the number of records (Agglomerative on all records would need about 1 TB of memory). They are trained on a **stratified sample** (`sample_rows()`, same source mix and churn rate) and **evaluated on all test records** (all records for clustering: every customer joins the nearest cluster centre). Decision Tree, Random Forest, Naive Bayes, Linear Regression, K-Means, Apriori and FP-Growth use all records. Grid searches for the forest and tree run on a 50,000-record sample and the best settings are refit on all 409,799 training records.

## Files in this folder

| File | What it is | Who edits it |
|---|---|---|
| `preprocessing.py` | Shared loading, Churn restore, encoding, split and scaling. **Everyone imports it.** | Agree with the group before changing anything |
| `evaluation.py` | Shared metric functions (overall and per source) | Same as above |
| `Data_Preparation.ipynb` | Group part: headers, validation, Churn restore, encoding of two sources, the four pre-processing checks | Group |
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
The last command checks the combined file (every line should say `mismatching values: 0`) and prints the pre-processing summary. If it ends with `Classification split: train=409,799, test=102,450`, everything works.

## 2. Pre-processing (required by the module spec, already done in `preprocessing.py`)

| Spec check | Result on our data | What we did |
|---|---|---|
| Missing values | `Churn` NULL in every exported record; 11 Telco customers without `Total_Spend` (tenure 0); 1 empty record; many attributes exist in one source only | Churn restored from the source files; spend → 0; empty record dropped; "not applicable" encoding + `is_telco` |
| Multi-class classification | No. `Churn` is **binary** (55.1% Yes overall; Telco 26.5%) | F1 + ROC-AUC, overall and per source |
| Categorical attributes | 13 text attributes | Yes/No → 1/0; contract → months; 3+ values → one-hot (`drop_first`) |
| Normalization | Ranges differ (Total_Spend 0–8,685, Support_Calls 0–10, Age 18–65) | `StandardScaler`, fitted on the training set only |

## 3. What the shared code gives you

```python
from preprocessing import (get_classification_data, get_regression_data, get_clustering_data,
                           get_sources, sample_rows, load_all)
from evaluation import metrics_by_source

# Classification: target Churn (1 = churned), 80/20 stratified by source and churn, random_state=42
X_train, X_test, y_train, y_test = get_classification_data()            # scaled
X_train, X_test, y_train, y_test = get_classification_data(scale=False) # for tree models
src_test = get_sources().loc[X_test.index]                               # source of every test record

# Regression: target Tenure_Months. Total_Spend, Monthly_Charges and Churn are not inputs.
X_train, X_test, y_train, y_test = get_regression_data()

# Clustering: all 26 features of all records, scaled; churn kept aside for profiling
X, churn, records = get_clustering_data()

# Stratified sample for slow algorithms
X_small, y_small = sample_rows(X_train, y_train, n=10_000)
```

**Why tenure is the regression target:** it is the numeric business question both sources share ("how long does a customer stay?"). For Telco, `Total_Spend` is almost exactly `tenure × Monthly_Charges` (correlation 0.9996), so both are removed from the inputs. On Dataset 1, tenure is unrelated to every other attribute (|correlation| ≤ 0.02), so R² there is close to 0. This is a finding to explain in the analysis, not a bug.

## 4. Metrics (everyone uses these)

| Task | Main metric | Also report |
|---|---|---|
| Classification | **F1 (churn class)** + ROC-AUC | Accuracy, Precision, Recall, confusion matrix, **per-source table** |
| Regression | **RMSE** (months) | MAE, R², **per-source table** |
| Clustering | **Silhouette** (on a 20,000 sample) | Davies–Bouldin, churn % and source mix per cluster |
| Frequent patterns | **Support, confidence, lift** | Number of frequent item sets and run time per min support |

Use the functions in `evaluation.py`.

## 5. Your deliverables

1. Every trial kept in the notebook and logged in the trial table (default model → tuned model with `GridSearchCV`, `cv=5`).
2. A comparison table for your 2 algorithms, on the whole test set and per source.
3. Plots:
   - Classification: confusion matrices, both ROC curves on one plot, a metric bar chart, F1 per source.
   - Regression: predicted vs actual, residual plot, RMSE/R² per source.
   - Clustering: elbow and silhouette plots, a dendrogram, a PCA 2-D scatter, and churn % per cluster.
4. **Critical analysis**: which algorithm is more suitable **and why**, linked to the data (two sources, the Dataset 1 file difference, sampling, non-linearity, cluster shape), not just the higher score.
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
