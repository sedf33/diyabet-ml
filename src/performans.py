import statistics
import time

import pandas as pd
from sqlalchemy import text
from db import get_engine

N = 500_000      # sentetik hasta sayisi
ESIK = 197       # glucose >= 197 yaklasik %2'lik secici bir filtre
TEKRAR = 7       # her sorgu 7 kez calisir, ilki isinma turu olarak atilir

KURULUM = f"""
DROP SCHEMA IF EXISTS bench CASCADE;
CREATE SCHEMA bench;

CREATE TABLE bench.flat AS
SELECT g AS patient_id,
       CAST(random() * 17 AS smallint)          AS pregnancies,
       CAST(44 + random() * 155 AS smallint)    AS glucose,
       CAST(24 + random() * 98 AS smallint)     AS blood_pressure,
       CAST(random() * 99 AS smallint)          AS skin_thickness,
       CAST(random() * 846 AS smallint)         AS insulin,
       CAST(18 + random() * 49 AS numeric(4,1)) AS bmi,
       CAST(0.08 + random() * 2.3 AS numeric(5,3)) AS diabetes_pedigree,
       CAST(21 + random() * 60 AS smallint)     AS age,
       CAST(random() < 0.35 AS int)             AS outcome
FROM generate_series(1, {N}) AS g;
ALTER TABLE bench.flat ADD PRIMARY KEY (patient_id);

CREATE TABLE bench.patients AS
    SELECT patient_id, age, pregnancies FROM bench.flat;
ALTER TABLE bench.patients ADD PRIMARY KEY (patient_id);

CREATE TABLE bench.measurements AS
    SELECT patient_id, glucose, blood_pressure, skin_thickness,
           insulin, bmi, diabetes_pedigree FROM bench.flat;
ALTER TABLE bench.measurements ADD PRIMARY KEY (patient_id);

CREATE TABLE bench.diagnoses AS
    SELECT patient_id, outcome FROM bench.flat;
ALTER TABLE bench.diagnoses ADD PRIMARY KEY (patient_id);

ANALYZE bench.flat;
ANALYZE bench.patients;
ANALYZE bench.measurements;
ANALYZE bench.diagnoses;
"""

INDEKSLER = """
CREATE INDEX idx_flat_glucose ON bench.flat(glucose);
CREATE INDEX idx_meas_glucose ON bench.measurements(glucose);
ANALYZE bench.flat;
ANALYZE bench.measurements;
"""

Q_FLAT = f"""
SELECT COUNT(*), AVG(bmi) FROM bench.flat
WHERE glucose >= {ESIK} AND outcome = 1
"""

Q_NORM = f"""
SELECT COUNT(*), AVG(m.bmi)
FROM bench.patients p
JOIN bench.measurements m ON m.patient_id = p.patient_id
JOIN bench.diagnoses d    ON d.patient_id = p.patient_id
WHERE m.glucose >= {ESIK} AND d.outcome = 1
"""


def olc(conn, sql):
    """Sorguyu TEKRAR kez calistirir, ilk tur haric medyan sureyi (ms) verir."""
    sureler = []
    for _ in range(TEKRAR):
        t0 = time.perf_counter()
        satirlar = conn.execute(text(sql)).fetchall()
        sureler.append((time.perf_counter() - t0) * 1000)
    return statistics.median(sureler[1:]), satirlar[0][0]


if __name__ == "__main__":
    engine = get_engine()
    sonuclar = []

    with engine.begin() as conn:
        print(f"{N:,} satirlik sentetik veri uretiliyor...")
        conn.execute(text(KURULUM))

        for indeksli in [False, True]:
            if indeksli:
                conn.execute(text(INDEKSLER))
            for yapi, sql in [("tek_tablo", Q_FLAT), ("normalize_join", Q_NORM)]:
                ms, adet = olc(conn, sql)
                sonuclar.append({"yapi": yapi,
                                 "indeks": "var" if indeksli else "yok",
                                 "sure_ms": round(ms, 1),
                                 "sonuc_satiri": adet})

    tablo = pd.DataFrame(sonuclar)
    print(tablo.to_string(index=False))
    tablo.to_csv("docs/performans.csv", index=False)