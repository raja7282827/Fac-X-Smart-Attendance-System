import pickle
import numpy as np
from sklearn.neighbors import KNeighborsClassifier

import os
import sys

if not os.path.exists("students.pkl"):
    print("Error: no student data file found.")
    sys.exit(1)

with open("students.pkl","rb") as f:
    students = pickle.load(f)

X, y = [], []

for i, (_, _, faces) in enumerate(students):
    for face in faces:
        X.append(face.flatten())
        y.append(i)

if len(X) < 3:
    print("Not enough face data for training")
    sys.exit(1)

model = KNeighborsClassifier(n_neighbors=3)
model.fit(X, y)

with open("model.pkl","wb") as f:
    pickle.dump(model,f)

print("✅ Model trained")
