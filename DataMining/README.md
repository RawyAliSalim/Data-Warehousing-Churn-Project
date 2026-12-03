# Part II – Data Mining (Group 7)

Dataset: `Data/WA_Fn-UseC_-Telco-Customer-Churn.csv` (7,043 rows × 21 columns). The module spec says to use the CSV file of the dataset from the Data Warehouse part, and this is the Telco file we loaded there.

## How the work is split (Option A)

The TA's guidance is that each member owns **one category** and implements **two algorithms** in it. We have four members and three categories. Churn is the dataset's target, so **Classification has two members**.

| Member | Category | Algorithm 1 | Algorithm 2 | Notebook |
|---|---|---|---|---|
| **Mahmoud Maged** | Classification (Churn) | Decision Tree | Random Forest | `Mahmoud_DM.ipynb` |
| **Mohamed Essam** | Classification (Churn) | Support Vector Machine (SVM) | Gaussian Naive Bayes | `Mohamed_DM.ipynb` |
| **Khaled Waleed** | Regression (tenure) | Linear Regression | Support Vector Regression (SVR) | `Khaled_DM.ipynb` |
| **Rawy Ali Salim** | Clustering | K-Means | Agglomerative (AGNES) | `Rawy_DM.ipynb` |

Don't use an algorithm that belongs to another member.

## Files in this folder

| File | What it is | Who edits it |
|---|---|---|
| `preprocessing.py` | Shared cleaning, encoding, split and scaling. **Everyone imports it.** | Agree with the group before changing anything |
| `evaluation.py` | Shared metric functions, so every result uses the same metrics | Same as above |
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
The last command prints the pre-processing summary. If it prints `Raw shape: (7043, 21)`, everything works.

## 2. Pre-processing (required by the module spec, already done in `preprocessing.py`)

| Spec check | Result on our data | What we did |
|---|---|---|
| Missing values | 11 blank `TotalCharges`, all with tenure = 0 (not billed yet) | Filled with 0 |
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

## 6. Git rules

- Work only on **your own branch**, and only in **your own notebook**.
- Before you start each day, run `git pull origin main`.
- Commit your notebook **with outputs saved** (plots visible), push your branch, then tell Rawy to merge it.
- Don't commit changes to `preprocessing.py` / `evaluation.py` unless the group agreed.
