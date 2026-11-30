# Part II – Data Mining (Group 7)

Dataset: `Data/WA_Fn-UseC_-Telco-Customer-Churn.csv` (7,043 rows × 21 columns). This is the Telco file we already used in the DW part.

## Files in this folder

| File | What it is | Who edits it |
|---|---|---|
| `preprocessing.py` | Shared cleaning, encoding, split and scaling. **Everyone imports it.** | Agree with the group before changing anything |
| `evaluation.py` | Shared metric functions, so all 24 results use the same metrics | Same as above |
| `Template_DM.ipynb` | Starter notebook with the 3 tasks laid out | Nobody (copy it) |
| `Rawy_DM.ipynb`, `Mahmoud_DM.ipynb`, … | Your own work | Only you |
| `requirements.txt` | Python libraries | |

## 1. Setup (once)

```powershell
git checkout <your-branch>
git pull origin main
```
```powershell
pip install -r DataMining/requirements.txt
```
Check it works by running this from the repo folder. It prints the pre-processing summary:
```powershell
python DataMining/preprocessing.py
```

## 2. Start your notebook

1. Copy `Template_DM.ipynb` and rename it `YourName_DM.ipynb`, for example `Mahmoud_DM.ipynb`.
2. Open it from **inside the `DataMining` folder** (VS Code or `jupyter notebook`) so `import preprocessing` works.
3. Replace `ALGO_A` / `ALGO_B` in each section with your algorithms from the table below.

## 3. Who does what

| Member | Classification | Regression | Clustering |
|---|---|---|---|
| **Rawy** | Logistic Regression, K-Nearest Neighbors | Linear Regression, Polynomial Regression | K-Means, Agglomerative |
| **Mahmoud** | Decision Tree, Random Forest | Ridge, Lasso | DBSCAN, Gaussian Mixture |
| **Mohamed** | Gaussian Naive Bayes, SVM | Decision Tree Regressor, Random Forest Regressor | Mini-Batch K-Means, BIRCH |
| **Khaled** | Gradient Boosting, MLP | KNN Regressor, SVR | Mean Shift, Spectral Clustering |

Don't use an algorithm that belongs to another member.

## 4. What the shared code gives you

```python
from preprocessing import get_classification_data, get_regression_data, get_clustering_data

# Classification: target Churn (1 = churned), 80/20 stratified, random_state=42
X_train, X_test, y_train, y_test = get_classification_data()            # scaled
X_train, X_test, y_train, y_test = get_classification_data(scale=False) # for tree models

# Regression: target TotalCharges in dollars (Churn removed from inputs)
X_train, X_test, y_train, y_test = get_regression_data()

# Clustering: all features except Churn, scaled; churn kept aside for profiling
X, churn, raw = get_clustering_data()
```

Pre-processing already done for you:
- **Missing values:** 11 blank `TotalCharges` (all tenure = 0) are filled with 0.
- **Categorical:** Yes/No columns become 1/0; columns with 3+ values are one-hot encoded (`drop_first=True`); `customerID` is dropped.
- **Multi-class:** `Churn` is binary (26.5% Yes), not multi-class. Use `class_weight='balanced'` where your model supports it.
- **Normalization:** `StandardScaler`, fitted on the training set only.

## 5. Metrics (everyone uses these)

| Task | Main metric | Also report |
|---|---|---|
| Classification | **F1 (churn class)** + ROC-AUC | Accuracy, Precision, Recall, confusion matrix |
| Regression | **RMSE** (dollars) | MAE, R² |
| Clustering | **Silhouette** | Davies–Bouldin, churn % per cluster |

Use the functions in `evaluation.py`, then paste your final table into the group results sheet.

## 6. Your deliverables (per task)

1. Default model vs tuned model (tune 1–2 hyperparameters with `GridSearchCV`, `cv=5`).
2. A comparison table for your 2 algorithms.
3. Plots:
   - Classification: confusion matrices, both ROC curves on one plot, and a metric bar chart.
   - Regression: predicted vs actual, residual plot, and an RMSE/R² bar chart.
   - Clustering: elbow or silhouette plot, PCA 2-D scatter, and churn % per cluster.
4. A written comparison: **which is more suitable and why**, linked to the data (imbalance, non-linearity, scaling, cluster shape).
5. An explanation of each algorithm **in your own words**. Copying from the labs gets zero for that part.

## 7. Git rules

- Work only on **your own branch**, and only in **your own notebook**.
- Before you start each day, run `git pull origin main`.
- Commit your notebook **with outputs saved** (plots visible), push your branch, then tell Rawy to merge it.
- Don't commit changes to `preprocessing.py` / `evaluation.py` unless the group agreed. If you need something extra, write it inside your own notebook.
