#!/usr/bin/env python3
import pandas as pd
import numpy as np
import joblib

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report


def main():
    np.random.seed(42)

    data = []

    # NORMAL
    for _ in range(300):
        data.append([
            np.random.uniform(25, 50),
            np.random.uniform(0.1, 2.0),
            np.random.uniform(2, 8),
            0,
        ])

    # WARNING
    for _ in range(200):
        data.append([
            np.random.uniform(50, 70),
            np.random.uniform(2, 5),
            np.random.uniform(8, 15),
            1,
        ])

    # FAULTY
    for _ in range(200):
        data.append([
            np.random.uniform(70, 100),
            np.random.uniform(5, 10),
            np.random.uniform(15, 25),
            2,
        ])

    df = pd.DataFrame(
        data, columns=["Temperature", "Vibration", "Current", "Status"]
    )

    df.to_csv("motor_dataset.csv", index=False)

    X = df[["Temperature", "Vibration", "Current"]]
    y = df["Status"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    model = RandomForestClassifier(n_estimators=100, random_state=42)

    model.fit(X_train, y_train)

    pred = model.predict(X_test)

    print("Accuracy:", accuracy_score(y_test, pred))

    print(
        classification_report(
            y_test, pred, target_names=["Normal", "Warning", "Faulty"]
        )
    )

    joblib.dump(model, "motor_rf_model.pkl")

    print("Model Saved Successfully")


if __name__ == "__main__":
    main()
