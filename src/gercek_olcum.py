import statistics
import time

import pandas as pd
from pandas.testing import assert_frame_equal
from sqlalchemy import text
from db import get_engine

TEKRAR = 30

Q_JOIN = """
SELECT p.patient_id, p.age, p.pregnancies,
       m.glucose, m.blood_pressure, m.skin_thickness,
       m.insulin, m.bmi, m.diabetes_pedigree, d.outcome
FROM patients p
JOIN measurements m ON m.patient_id = p.patient_id
JOIN diagnoses d    ON d.patient_id = p.patient_id
ORDER BY p.patient_id
"""

Q_FLAT = """
SELECT patient_id, age, pregnancies, glucose, blood_pressure, skin_thickness,
       insulin, bmi, diabetes_pedigree, outcome
FROM diabetes_flat
ORDER BY patient_id
"""


def olc(conn, sql):
    sureler = []
    for _ in range(TEKRAR):
        t0 = time.perf_counter()
        df = pd.read_sql(text(sql), conn)
        sureler.append((time.perf_counter() - t0) * 1000)
    return statistics.median(sureler[1:]), df


if __name__ == "__main__":
    engine = get_engine()
    with engine.connect() as conn:
        ms_join, df_join = olc(conn, Q_JOIN)
        ms_flat, df_flat = olc(conn, Q_FLAT)

    # Iki yol ayni veriyi mi dondurdu?
    assert_frame_equal(df_join.astype(float), df_flat.astype(float))
    print("Dogrulama: iki sorgu ayni veriyi dondurdu.")

    tablo = pd.DataFrame([
        {"yapi": "normalize_join", "satir": len(df_join), "sure_ms": round(ms_join, 2)},
        {"yapi": "tek_tablo", "satir": len(df_flat), "sure_ms": round(ms_flat, 2)},
    ])
    print(tablo.to_string(index=False))
    tablo.to_csv("docs/gercek_olcum.csv", index=False)
