import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from db import get_engine

SORGU = """
SELECT p.patient_id, p.age, p.pregnancies,
       m.glucose, m.blood_pressure, m.skin_thickness,
       m.insulin, m.bmi, m.diabetes_pedigree,
       d.outcome
FROM patients p
JOIN measurements m ON m.patient_id = p.patient_id
JOIN diagnoses d    ON d.patient_id = p.patient_id
ORDER BY p.patient_id
"""

# 0 degeri fiziksel olarak mumkun olmayan sutunlar (pregnancies haric)
SIFIR_OLAMAZ = ["glucose", "blood_pressure", "skin_thickness", "insulin", "bmi"]


def veriyi_cek():
    """Veriyi dogrudan PostgreSQL'den, JOIN'li SQL sorgusuyla ceker."""
    df = pd.read_sql(SORGU, get_engine())
    df = df.set_index("patient_id")
    # NUMERIC sutunlari Python'a Decimal olarak gelir, float'a ceviriyoruz
    return df.astype(float)


def sifirlari_nulla_cevir(df):
    df = df.copy()
    df[SIFIR_OLAMAZ] = df[SIFIR_OLAMAZ].replace(0, np.nan)
    return df


def hazirla(test_orani=0.2, seed=42):
    df = sifirlari_nulla_cevir(veriyi_cek())
    X = df.drop(columns=["outcome"])
    y = df["outcome"].astype(int)
    return train_test_split(
        X, y, test_size=test_orani, random_state=seed, stratify=y
    )


if __name__ == "__main__":
    X_train, X_test, y_train, y_test = hazirla()
    print("Egitim:", X_train.shape, " Test:", X_test.shape)
    print("\nEgitim sinif dagilimi:\n", y_train.value_counts())
    print("\nTest sinif dagilimi:\n", y_test.value_counts())
    print("\nEgitim setindeki NULL sayilari:\n", X_train.isna().sum())