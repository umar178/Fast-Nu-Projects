"""
Kaggle Playground Series S6E4 – Irrigation Need Prediction
Multiclass Classification: Low / Medium / High
Author: Umar | Optimised for large dataset (630 K rows)
"""

import warnings;

from sklearn.externals.array_api_compat import device

warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns, json, time

from sklearn.preprocessing import LabelEncoder, OrdinalEncoder
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix, classification_report
from sklearn.tree import DecisionTreeClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
import lightgbm as lgb
import xgboost as xgb

SEED       = 42
N_FOLDS    = 5
N_FOLDS_LIGHT = 3
SAMPLE_N   = 100_000
OUT        = "submission-main2"
np.random.seed(SEED)

# 1. Load
print("Loading …")
train = pd.read_csv("data/train.csv")
test  = pd.read_csv("data/test.csv")

TARGET = "Irrigation_Need"
le = LabelEncoder()
y  = le.fit_transform(train[TARGET])
CLASS_NAMES = le.classes_
print(f"Train {train.shape}  |  Test {test.shape}")
print(f"Classes: {CLASS_NAMES}  Counts: {dict(zip(*np.unique(y,return_counts=True)))}\n")

# 2. Feature Engineering
CAT = ["Soil_Type","Crop_Type","Crop_Growth_Stage","Season",
       "Irrigation_Type","Water_Source","Mulching_Used","Region"]

def add_features(df):
    d = df.copy()
    d["ET_proxy"]      = d["Temperature_C"] * (1 - d["Humidity"] / 100)
    d["Water_balance"] = d["Rainfall_mm"] - d["ET_proxy"] * 10
    d["Moisture_def"]  = 100 - d["Soil_Moisture"]
    d["Irr_pressure"]  = d["Moisture_def"] * d["Temperature_C"] / (d["Rainfall_mm"] + 1)
    d["pH_stress"]     = (d["Soil_pH"] - 6.5).abs()
    d["EC_area"]       = d["Electrical_Conductivity"] / (d["Field_Area_hectare"] + 0.01)
    d["Sun_Temp"]      = d["Sunlight_Hours"] * d["Temperature_C"]
    d["Wind_dry"]      = d["Wind_Speed_kmh"] * d["ET_proxy"]
    return d

train = add_features(train)
test  = add_features(test)

oe = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
train[CAT] = oe.fit_transform(train[CAT])
test[CAT]  = oe.transform(test[CAT])

drop = ["id", TARGET]
X      = train.drop(columns=drop).values
X_test = test.drop(columns=["id"]).values
feat_names = train.drop(columns=drop).columns.tolist()
print(f"Features ({len(feat_names)}): {feat_names}\n")

# 3. CV Helper
def run_cv(name, model, n_folds, subsample_n=None):
    Xc, yc = X, y
    if subsample_n and len(yc) > subsample_n:
        idx = np.random.choice(len(yc), subsample_n, replace=False)
        Xc, yc = Xc[idx], yc[idx]
    skf = StratifiedKFold(n_splits=n_folds, shuffle=True, random_state=SEED)
    oof = np.zeros(len(yc), dtype=int)
    accs, f1s = [], []
    t0 = time.time()
    for tr, va in skf.split(Xc, yc):
        model.fit(Xc[tr], yc[tr])
        p = model.predict(Xc[va])
        oof[va] = p
        accs.append(accuracy_score(yc[va], p))
        f1s.append(f1_score(yc[va], p, average="macro"))
    note = f"(n={subsample_n:,})" if subsample_n else f"(n={len(y):,})"
    print(f"  {name:<25} {note:<15} Acc={np.mean(accs):.4f}  "
          f"F1={np.mean(f1s):.4f}+/-{np.std(f1s):.4f}  [{time.time()-t0:.0f}s]")
    return np.mean(accs), np.mean(f1s), np.std(f1s), oof, yc

# 4. Model Configs: (name, model, n_folds, subsample)
configs = [
    ("LightGBM", lgb.LGBMClassifier(
        n_estimators=500,           # Increased slightly for better convergence
        learning_rate=0.05,         # Balanced step size
        num_leaves=63,              # Reduced from 255 to prevent severe overfitting
        max_depth=7,                # Explicit depth limit instead of -1 (unlimited)
        min_child_samples=50,       # Requires at least 50 samples in a leaf to split
        subsample=0.8,              # Uses 80% of rows per tree (prevents overfitting)
        colsample_bytree=0.8,       # Uses 80% of features per tree
        reg_alpha=0.1,              # L1 regularization
        reg_lambda=1.0,             # L2 regularization
        class_weight="balanced",
        n_jobs=-1,
        random_state=SEED,
        verbosity=-1,
        device='gpu'),
     N_FOLDS, None),

    ("XGBoost", xgb.XGBClassifier(
        n_estimators=500,
        learning_rate=0.05,
        max_depth=6,                # Reduced from 8; depth 6 is standard for generalization
        min_child_weight=5,         # Minimum sum of instance weight needed in a child
        gamma=0.1,                  # Minimum loss reduction required to make a split
        subsample=0.8,
        colsample_bytree=0.8,
        reg_alpha=0.1,              # L1 regularization
        reg_lambda=1.0,             # L2 regularization
        eval_metric="mlogloss",
        n_jobs=-1,
        random_state=SEED,
        verbosity=0,
        device='gpu'
    ),
     N_FOLDS, None),
]

# 5. Run all models
print(f"Running CV on {len(y):,} training rows ...\n")
results = {}
for name, model, nf, ss in configs:
    print(f">> {name}")
    acc, f1, std, oof, yc = run_cv(name, model, nf, ss)
    results[name] = dict(accuracy=acc, macro_f1=f1, macro_f1_std=std,
                         oof=oof, y_used=yc, subsample=ss or len(y))

# 6. Summary
print("\n" + "="*72)
print(f"{'Model':<25} {'Acc':>8} {'Macro-F1':>10} {'Std':>8}")
print("="*72)
ranked = sorted(results.items(), key=lambda x: x[1]["macro_f1"], reverse=True)
for name, r in ranked:
    print(f"{name:<25} {r['accuracy']:>8.4f} {r['macro_f1']:>10.4f} {r['macro_f1_std']:>8.4f}")
print("="*72)
best_name = ranked[0][0]
print(f"\nBest: {best_name}  F1={results[best_name]['macro_f1']:.4f}\n")

# 7. Confusion Matrices
n_m = len(results); cols = 3; rows = (n_m+cols-1)//cols
fig, axes = plt.subplots(rows, cols, figsize=(6*cols, 5*rows))
axes = axes.flatten()
for ax, (name, r) in zip(axes, ranked):
    cm = confusion_matrix(r["y_used"], r["oof"])
    cm_n = cm.astype(float) / cm.sum(axis=1, keepdims=True)
    sns.heatmap(cm_n, annot=True, fmt=".2f", cmap="Blues",
                xticklabels=CLASS_NAMES, yticklabels=CLASS_NAMES, ax=ax)
    n_note = f" (n={r['subsample']:,})" if r['subsample'] < len(y) else ""
    ax.set_title(f"{name}{n_note}\nF1={r['macro_f1']:.4f}", fontsize=9, fontweight="bold")
    ax.set_xlabel("Predicted"); ax.set_ylabel("Actual")
for ax in axes[n_m:]: ax.set_visible(False)
plt.suptitle("Confusion Matrices — All Models (Row-Normalized)\nKaggle PS S6E4", fontsize=13, y=1.01)
plt.tight_layout()
plt.savefig(f"{OUT}/confusion_matrices.png", dpi=130, bbox_inches="tight")
plt.close(); print("Saved confusion_matrices.png")

# 8. Classification report
br = results[best_name]
print(f"\n{best_name} OOF Report:")
print(classification_report(br["y_used"], br["oof"], target_names=CLASS_NAMES))

# 9. Bar chart
names_r = [n for n,_ in ranked]
f1_r    = [results[n]["macro_f1"] for n in names_r]
std_r   = [results[n]["macro_f1_std"] for n in names_r]
colors  = ["#2ecc71" if n==best_name else "#3498db" for n in names_r]
fig, ax = plt.subplots(figsize=(11, 4))
bars = ax.barh(range(len(names_r)), f1_r, xerr=std_r, color=colors,
               edgecolor="white", height=0.6,
               error_kw=dict(ecolor="#e74c3c", lw=1.5, capsize=4))
ax.set_yticks(range(len(names_r))); ax.set_yticklabels(names_r)
ax.set_xlabel("Macro-F1 (CV)")
ax.set_title("Model Comparison — Kaggle PS S6E4 Irrigation Need")
for bar, val in zip(bars, f1_r):
    ax.text(val+0.001, bar.get_y()+bar.get_height()/2, f"{val:.4f}", va="center", fontsize=9)
plt.tight_layout()
plt.savefig(f"{OUT}/model_comparison.png", dpi=130, bbox_inches="tight")
plt.close(); print("Saved model_comparison.png")

# 10. Feature Importance
print("\nFitting LightGBM for feature importance ...")
lgbm_fi = lgb.LGBMClassifier(n_estimators=200, num_leaves=63, class_weight="balanced",
                               n_jobs=-1, random_state=SEED, verbosity=-1)
lgbm_fi.fit(X, y)
fi = pd.Series(lgbm_fi.feature_importances_, index=feat_names).sort_values()
fig, ax = plt.subplots(figsize=(10, 7))
colors_fi = ["#2ecc71" if any(k in n for k in ["proxy","pressure","balance","def","EC_area","pH_stress","Sun_","Wind_dry"])
             else "#3498db" for n in fi.index]
fi.plot(kind="barh", ax=ax, color=colors_fi, edgecolor="white")
ax.set_title("Feature Importance (LightGBM)\n[green = engineered features]")
ax.set_xlabel("Importance")
plt.tight_layout()
plt.savefig(f"{OUT}/feature_importance.png", dpi=130, bbox_inches="tight")
plt.close(); print("Saved feature_importance.png")

# 11. Retrain best on full data
print(f"\nRetraining {best_name} on full {len(y):,} rows ...")
best_model = dict([(c[0], c[1]) for c in configs])[best_name]
best_model.fit(X, y)
print("Done")

# 12. Submission
preds = le.inverse_transform(best_model.predict(X_test))
sub = pd.DataFrame({"id": test["id"], TARGET: preds})
sub.to_csv(f"{OUT}/submission.csv", index=False)
print(f"Saved submission.csv  {sub[TARGET].value_counts().to_dict()}")

# 13. Save JSON
out_j = {}
for name, r in results.items():
    out_j[name] = {k: float(v) if isinstance(v, (np.floating,float)) else v
                   for k, v in r.items() if k not in ("oof","y_used")}
with open(f"{OUT}/cv_results.json","w") as f:
    json.dump(out_j, f, indent=2)
print("Saved cv_results.json\nALL DONE")
