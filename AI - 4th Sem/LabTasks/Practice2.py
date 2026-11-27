from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

df = pd.read_csv('fitness_data.csv')
for column in df.columns:
    df[column] = df[column].fillna(df[column].median())

x = df.iloc[:,:-1].values

# Scale FIRST
scaler = StandardScaler()
X_scaled = scaler.fit_transform(x)

# Elbow method (use scaled data)
wcss_list = []
for i in range(1, 11):
    kmeans = KMeans(n_clusters=i, random_state=42)
    kmeans.fit(X_scaled)
    wcss_list.append(kmeans.inertia_)
    print(kmeans.inertia_)

plt.plot(range(1, 11), wcss_list)
plt.title('WCSS Values')
plt.xlabel('Number of clusters')
plt.ylabel('WCSS')
plt.show()

# Final model
kmeans = KMeans(n_clusters=5, init='k-means++', random_state=42)
y_predict = kmeans.fit_predict(X_scaled)

for i in range(5):
    plt.scatter(X_scaled[y_predict == i, 0],
                X_scaled[y_predict == i, 1],
                s=100,
                label=f'Cluster {i+1}')

# Centroids
plt.scatter(kmeans.cluster_centers_[:, 0],
            kmeans.cluster_centers_[:, 1],
            s=300,
            label='Centroids')

plt.title('Clusters')
plt.xlabel('Feature 1')
plt.ylabel('Feature 2')
plt.legend()
plt.show()
