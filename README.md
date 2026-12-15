# PostgreSQL Tabanlı Diyabet Risk Tahmini

Veritabanı Yönetim Sistemleri dersi final projesi. Veri PostgreSQL'den SQL (JOIN)
ile çekilir, scikit-learn ile model eğitilir, tahminler PostgreSQL'e geri yazılır.
Sonuçlar Streamlit panelinde gösterilir. CSV yalnızca bir kez veritabanını
doldurmak için kullanılır.

## Mimari

Sistem Docker Compose ile tek makinede iki container olarak çalışır (dağıtık değildir).

```mermaid
flowchart LR
    CSV[("diabetes.csv")] -- "1. tek seferlik yükleme (yukle.py)" --> PG
    subgraph Docker["Docker Compose (tek makine)"]
        PG[("PostgreSQL 16<br/>patients, measurements,<br/>diagnoses, predictions")]
        APP["Python uygulaması<br/>scikit-learn + Streamlit"]
    end
    PG -- "2. JOIN'li SQL sorgusu<br/>(PostgreSQL protokolü, TCP 5432)" --> APP
    APP -- "3. tahminler (INSERT)" --> PG
    USER(["Kullanıcı"]) -- "HTTP :8501" --> APP
```

Diyagram dosyaları: `docs/mimari.mmd`, `docs/mimari.png`, `docs/mimari.svg`.

## Teknolojiler

PostgreSQL 16, Python 3.12, pandas, scikit-learn, SQLAlchemy, Streamlit, Docker Compose.
Veri: Pima Indians Diabetes Database (768 hasta, 8 özellik).

## Kurulum

1. `.env.example` dosyasını `.env` olarak kopyala.
2. `docker compose up -d --build`
3. Pipeline (sırayla):

```
docker compose run --rm app python src/yukle.py
docker compose run --rm app python src/model_egit.py
docker compose run --rm app python src/model_karsilastir.py
docker compose run --rm app python src/tahmin_yaz.py
```

4. Panel: http://localhost:8501

Yerel makinede 5432 portu doluysa `.env` dosyasındaki `POSTGRES_PORT`
değerini değiştirin (örneğin 5433).

Not: `tahmin_yaz.py` yeniden çalıştırılırsa panelden girilen tahminler silinir.

## Veritabanı tasarımı

- patients, measurements, diagnoses (1-1), predictions (1-çok)
- PRIMARY KEY, FOREIGN KEY (ON DELETE CASCADE) ve CHECK kısıtları
- diabetes_flat: performans karşılaştırması için tek tablo hali
- Şema: `src/schema.sql`, ER diyagramı: `docs/er_diyagrami.png`

## Sonuçlar (test seti, 154 hasta)

| Model | CV recall | Accuracy | Recall | Kaçırılan hasta |
|---|---|---|---|---|
| logistic_regression | 0.575 | 0.708 | 0.500 | 27 |
| logistic_regression_dengeli | 0.701 | 0.734 | 0.704 | 16 |
| random_forest | 0.589 | 0.760 | 0.593 | 22 |
| random_forest_dengeli | 0.682 | 0.734 | 0.685 | 17 |

Seçilen model: logistic_regression_dengeli (eğitim seti çapraz doğrulama
recall'u en yüksek). Sınıf ağırlıklandırma kaçırılan hasta sayısını azalttı,
bedeli precision'daki düşüş (daha fazla yanlış alarm).

## Performans karşılaştırması

### 500.000 satırlık sentetik veri

Gerçek veri küçük olduğu için aynı yapıda sentetik veriyle ölçüldü
(`src/performans.py`). Veri her çalıştırmada rastgele yeniden üretildiği için
süreler çalıştırmalar arasında birkaç ms ile on ms arasında değişebilir; yön aynıdır.

| Yapı | İndeks yok | İndeks var |
|---|---|---|
| Tek tablo | 39.3 ms | 10.5 ms |
| Normalize (3 tablo JOIN) | 98.7 ms | 67.4 ms |

glucose indeksi seçici filtrede (~%2) etkili. outcome (~%35) üzerindeki
indeks kullanılmadı: indeksin faydası sütunun seçiciliğine bağlıdır.

### Gerçek veri (768 satır)

Modelin kullandığı veriyi çekme süresi (`src/gercek_olcum.py`, tek çalıştırma,
yerel makineden Docker'a bağlanarak): normalize JOIN 13.52 ms, tek tablo
12.23 ms. Bu boyutta fark ihmal edilebilir düzeydedir. Sonuçlar `docs/` altındaki
CSV dosyalarındadır.

## Sınırlılıklar

Küçük test seti (154 hasta), sentetik performans verisi, tek makinede ölçüm,
hiperparametre ayarı yok. Eğitim amaçlıdır, tıbbi tavsiye değildir.