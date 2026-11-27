import pandas as pd
import numpy as np

from sklearn.model_selection import KFold, cross_val_score
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.metrics import accuracy_score
from sklearn.pipeline import Pipeline

from sklearn.tree import DecisionTreeClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.linear_model import LogisticRegression
from sklearn.cluster import KMeans
from sklearn.neighbors import KNeighborsClassifier

# Load data
train = pd.read_csv("data/train.csv")
test = pd.read_csv("data/test.csv")

TARGET = train.columns[-1]

X = train.drop(columns=[TARGET]).copy()
y = train[TARGET].copy()

# Encode categorical feature columns
for col in X.select_dtypes(include=["object", "string"]).columns:
    le = LabelEncoder()
    X[col] = le.fit_transform(X[col].astype(str))

    # For test, handle unseen labels safely
    test[col] = test[col].astype(str)
    test[col] = test[col].map(lambda v: v if v in le.classes_ else le.classes_[0])
    test[col] = le.transform(test[col])

# Encode target if it is not numeric
target_le = None
if not pd.api.types.is_numeric_dtype(y):
    target_le = LabelEncoder()
    y = target_le.fit_transform(y.astype(str))

# Define models
models = {
    "Decision Tree": DecisionTreeClassifier(max_depth=10, random_state=42),
    "Naive Bayes": GaussianNB(),
    "Logistic Regression": LogisticRegression(max_iter=1000),
    "KNN": KNeighborsClassifier(n_neighbors=5),
}

# Cross validation
kf = KFold(n_splits=5, shuffle=True, random_state=42)
results = {}

for name, model in models.items():
    pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("model", model)
    ])
    scores = cross_val_score(pipeline, X, y, cv=kf, scoring="accuracy")
    results[name] = scores.mean()
    print(f"{name}: {scores.mean():.4f}")

# KMeans
n_classes = len(np.unique(y))
kmeans = KMeans(n_clusters=n_classes, random_state=42, n_init=10)
kmeans.fit(X)

labels_map = {}
for i in range(n_classes):
    mask = (kmeans.labels_ == i)
    if np.any(mask):
        labels = y[mask]
        labels_map[i] = np.bincount(labels).argmax()

kmeans_preds = np.array([labels_map[label] for label in kmeans.labels_])
kmeans_acc = accuracy_score(y, kmeans_preds)

print(f"KMeans (pseudo classification): {kmeans_acc:.4f}")
results["KMeans"] = kmeans_acc

# Select best model
best_model_name = max(results, key=results.get)
print("\nBest Model:", best_model_name)

best_model = models.get(best_model_name)

# Train best model on full data
if best_model_name != "KMeans":
    final_pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("model", best_model)
    ])
    final_pipeline.fit(X, y)
    test_preds = final_pipeline.predict(test)
else:
    kmeans.fit(X)
    test_clusters = kmeans.predict(test)
    test_preds = np.array([labels_map[label] for label in test_clusters])

# Decode target back if needed
if target_le is not None:
    test_preds = target_le.inverse_transform(test_preds)

submission = pd.DataFrame({
    "id": test.index,
    TARGET: test_preds
})

submission.to_csv("submission.csv", index=False)
print("\nSubmission file saved!")