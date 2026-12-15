# PostgreSQL Tabanli Diyabet Risk Tahmini

Veritabani Yonetim Sistemleri dersi final projesi. Veri PostgreSQL'den SQL (JOIN)
ile cekilir, scikit-learn ile model egitilir, tahminler PostgreSQL'e geri yazilir.
Sonuclar Streamlit panelinde gosterilir. CSV yalnizca bir kez veritabanini
doldurmak icin kullanilir.

## Mimari

```mermaid
flowchart LR
    CSV[("diabetes.csv")] -- "1. tek seferlik yukleme (yukle.py)" --> PG
    subgraph Docker
        PG[("PostgreSQL 16<br/>patients, measurements,<br/>diagnoses, predictions")]
        APP["Python uygulamasi<br/>scikit-learn + Streamlit"]
    end
    PG -- "2. JOIN'li SQL sorgusu" --> APP
    APP -- "3. tahminler (INSERT)" --> PG
    USER(["Kullanici"]) -- "tarayici :8501" --> APP
```

## Teknolojiler

PostgreSQL 16, Python 3.12, pandas, scikit-learn, SQLAlchemy, Streamlit, Docker Compose.
Veri: Pima Indians Diabetes Database (768 hasta, 8 ozellik).

## Kurulum

1. `.env.example` dosyasini `.env` olarak kopyala.
2. `docker compose up -d --build`
3. Pipeline (sirayla):

```
docker compose run --rm app python src/yukle.py
docker compose run --rm app python src/model_egit.py
docker compose run --rm app python src/model_karsilastir.py
docker compose run --rm app python src/tahmin_yaz.py
```

4. Panel: http://localhost:8501

Not: `tahmin_yaz.py` yeniden calistirilirsa panelden girilen tahminler silinir.

## Veritabani tasarimi

- patients, measurements, diagnoses (1-1), predictions (1-cok)
- PRIMARY KEY, FOREIGN KEY (ON DELETE CASCADE) ve CHECK kisitlari
- diabetes_flat: performans karsilastirmasi icin tek tablo hali

## Sonuclar (test seti, 154 hasta)

| Model | CV recall | Accuracy | Recall | Kacirilan hasta |
|---|---|---|---|---|
| logistic_regression | 0.575 | 0.708 | 0.500 | 27 |
| logistic_regression_dengeli | 0.701 | 0.734 | 0.704 | 16 |
| random_forest | 0.589 | 0.760 | 0.593 | 22 |
| random_forest_dengeli | 0.682 | 0.734 | 0.685 | 17 |

Secilen model: logistic_regression_dengeli (egitim seti capraz dogrulama
recall'u en yuksek). Sinif agirliklandirma kacirilan hasta sayisini azaltti,
bedeli precision'daki dusus (daha fazla yanlis alarm).

## Performans karsilastirmasi (500.000 satirlik sentetik veri)

Gercek veri kucuk oldugu icin ayni yapida sentetik veriyle olculdu.

| Yapi | Indeks yok | Indeks var |
|---|---|---|
| Tek tablo | 46.1 ms | 11.7 ms |
| Normalize (3 tablo JOIN) | 108.0 ms | 78.9 ms |

glucose indeksi secici filtrede (~%2) etkili. outcome (~%35) uzerindeki
indeks kullanilmadi: indeksin faydasi secicili?e baglidir.

## Sinirliliklar

Kucuk test seti (154 hasta), sentetik performans verisi, tek makinede olcum,
hiperparametre ayari yok. Egitim amaclidir, tibbi tavsiye degildir.
