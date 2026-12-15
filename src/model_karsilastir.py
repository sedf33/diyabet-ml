import os
import joblib
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import cross_val_score, StratifiedKFold
from veri_hazirla import hazirla
from model_egit import degerlendir


def kur(ad, dengeli):
    cw = "balanced" if dengeli else None
    if ad == "logistic_regression":
        return Pipeline([
            ("doldur", SimpleImputer(strategy="median")),
            ("olcekle", StandardScaler()),
            ("model", LogisticRegression(max_iter=1000, class_weight=cw,
                                         random_state=42)),
        ])
    return Pipeline([
        ("doldur", SimpleImputer(strategy="median")),
        ("model", RandomForestClassifier(n_estimators=200, class_weight=cw,
                                         random_state=42)),
    ])


if __name__ == "__main__":
    X_train, X_test, y_train, y_test = hazirla()
    os.makedirs("models", exist_ok=True)
    os.makedirs("docs", exist_ok=True)
    kfold = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    satirlar = []
    for ad in ["logistic_regression", "random_forest"]:
        for dengeli in [False, True]:
            model = kur(ad, dengeli)
            cv_recall = cross_val_score(
                model, X_train, y_train, cv=kfold, scoring="recall").mean()

            model.fit(X_train, y_train)
            m, cm = degerlendir(model, X_test, y_test)

            etiket = f"{ad}{'_dengeli' if dengeli else ''}"
            joblib.dump(model, f"models/{etiket}.joblib")
            satirlar.append({
                "model": etiket, "cv_recall": cv_recall,
                "accuracy": m["accuracy"], "precision": m["precision"],
                "recall": m["recall"], "f1": m["f1"], "roc_auc": m["roc_auc"],
                "kacirilan_hasta": int(cm[1][0]),
            })

    tablo = pd.DataFrame(satirlar).set_index("model").round(3)
    print(tablo)
    tablo.to_csv("docs/metrikler_karsilastirma.csv")
