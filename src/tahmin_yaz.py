import joblib
import pandas as pd
from sqlalchemy import text
from db import get_engine
from veri_hazirla import hazirla

MODELLER = [
    "logistic_regression",
    "logistic_regression_dengeli",
    "random_forest",
    "random_forest_dengeli",
]

if __name__ == "__main__":
    # Ayni random_state ile ayni test hastalari gelir
    X_train, X_test, y_train, y_test = hazirla()
    engine = get_engine()

    with engine.begin() as conn:
        for ad in MODELLER:
            model = joblib.load(f"models/{ad}.joblib")

            sonuc = pd.DataFrame({
                "patient_id": X_test.index,
                "model_name": ad,
                "predicted_label": model.predict(X_test).astype(int),
                "probability": model.predict_proba(X_test)[:, 1].round(4),
            })

            # Script tekrar calisirsa ayni model icin cift kayit olmasin
            conn.execute(
                text("DELETE FROM predictions WHERE model_name = :ad"),
                {"ad": ad},
            )
            sonuc.to_sql("predictions", conn, if_exists="append", index=False)
            print(f"{ad}: {len(sonuc)} tahmin yazildi")