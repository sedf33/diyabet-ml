import pandas as pd
from sqlalchemy import text
from db import get_engine

engine = get_engine()

# 1) CSV'yi oku (CSV'ye dokunduğumuz tek yer burası)
df = pd.read_csv("data/diabetes.csv")
df.columns = [
    "pregnancies", "glucose", "blood_pressure", "skin_thickness",
    "insulin", "bmi", "diabetes_pedigree", "age", "outcome",
]
df.insert(0, "patient_id", range(1, len(df) + 1))

# 2) Tabloları tek transaction içinde doldur
with engine.begin() as conn:
    # Script tekrar çalışırsa çift kayıt olmasın
    conn.execute(text(
        "TRUNCATE predictions, diagnoses, measurements, patients, diabetes_flat "
        "RESTART IDENTITY CASCADE"
    ))

    df[["patient_id", "age", "pregnancies"]].to_sql(
        "patients", conn, if_exists="append", index=False)

    df[["patient_id", "glucose", "blood_pressure", "skin_thickness",
        "insulin", "bmi", "diabetes_pedigree"]].to_sql(
        "measurements", conn, if_exists="append", index=False)

    df[["patient_id", "outcome"]].to_sql(
        "diagnoses", conn, if_exists="append", index=False)

      df.to_sql("diabetes_flat", conn, if_exists="append", index=False)

    # Sayaci yuklenen en buyuk patient_id'ye esitle (yeni hasta eklenebilsin)
    conn.execute(text(
        "SELECT setval(pg_get_serial_sequence('patients','patient_id'), "
        "(SELECT MAX(patient_id) FROM patients))"
    ))



# 3) Doğrulama
with engine.connect() as conn:
    for tablo in ["patients", "measurements", "diagnoses", "diabetes_flat"]:
        n = conn.execute(text(f"SELECT COUNT(*) FROM {tablo}")).scalar()
        print(f"{tablo}: {n} satir")