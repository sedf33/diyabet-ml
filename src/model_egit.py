import os
import joblib
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, precision_score, recall_score,
                             f1_score, roc_auc_score, confusion_matrix)
from veri_hazirla import hazirla


def modelleri_kur():
    return {
        "logistic_regression": Pipeline([
            ("doldur", SimpleImputer(strategy="median")),
            ("olcekle", StandardScaler()),
            ("model", LogisticRegression(max_iter=1000, random_state=42)),
        ]),
        "random_forest": Pipeline([
            ("doldur", SimpleImputer(strategy="median")),
            ("model", RandomForestClassifier(n_estimators=200, random_state=42)),
        ]),
    }


def degerlendir(model, X_test, y_test):
    y_pred = model.predict(X_test)
    y_olasilik = model.predict_proba(X_test)[:, 1]
    metrikler = {
        "accuracy": accuracy_score(y_test, y_pred),
        "precision": precision_score(y_test, y_pred),
        "recall": recall_score(y_test, y_pred),
        "f1": f1_score(y_test, y_pred),
        "roc_auc": roc_auc_score(y_test, y_olasilik),
    }
    return metrikler, confusion_matrix(y_test, y_pred)


if __name__ == "__main__":
    X_train, X_test, y_train, y_test = hazirla()

    print(f"Referans: hep 'diyabet yok' deseydik accuracy = {1 - y_test.mean():.3f}\n")

    os.makedirs("models", exist_ok=True)
    os.makedirs("docs", exist_ok=True)
    sonuclar = {}

    for ad, model in modelleri_kur().items():
        model.fit(X_train, y_train)
        metrikler, cm = degerlendir(model, X_test, y_test)
        sonuclar[ad] = metrikler

        print(f"=== {ad} ===")
        print("Confusion matrix (satir: gercek, sutun: tahmin):")
        print(cm)
        print()

        joblib.dump(model, f"models/{ad}.joblib")

    tablo = pd.DataFrame(sonuclar).T.round(3)
    print("Metrik tablosu:")
    print(tablo)
    tablo.to_csv("docs/metrikler.csv")