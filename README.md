# PostgreSQL Tabanlı Diyabet Risk Tahmini

Veritabanı Yönetim Sistemleri dersi final projesi. Veri PostgreSQL'den SQL (JOIN)
ile çekilir, scikit-learn ile model eğitilir, tahminler PostgreSQL'e geri yazılır.
Sistem bir Flask REST API (Swagger arayüzlü) ve bu API'yi çağıran bir Streamlit
paneli sunar. CSV yalnızca bir kez veritabanını doldurmak için kullanılır.

## Mimari

Sistem Docker Compose ile tek makinede üç container olarak çalışır (dağıtık değildir):
PostgreSQL, Flask API ve Streamlit paneli. Panel veritabanına doğrudan bağlanmaz,
yalnızca API'yi çağırır.

```mermaid
flowchart LR
    CSV[("diabetes.csv")] -- "1. tek seferlik yükleme (yukle.py)" --> PG
    subgraph Docker["Docker Compose (tek makine)"]
        PG[("PostgreSQL 16<br/>patients, measurements,<br/>diagnoses, predictions")]
        API["Flask API<br/>Swagger, model"]
        UI["Streamlit paneli<br/>(frontend)"]
    end
    UI -- "HTTP :8000 (JSON)" --> API
    API -- "SQL (TCP 5432)" --> PG
    USER(["Kullanıcı"]) -- "tarayıcı :8501" --> UI
    DEV(["Swagger"]) -- "HTTP :8000" --> API
```

Diyagram dosyaları: `docs/mimari.mmd`, `docs/mimari.png`, `docs/mimari.svg`.

## Uçtan uca iş akışı

Hazırlık hattı, yeni hasta ekleme (POST /patients) ve veri okuma (GET) akışları:

![Uçtan uca iş akışı](docs/is_akisi.png)

Dosyalar: `docs/is_akisi.png`, `docs/is_akisi.svg`.

## Teknolojiler

PostgreSQL 16, Python 3.12, Flask (REST API), Swagger (Flasgger), pandas,
scikit-learn, SQLAlchemy, Streamlit, Docker Compose.
Veri: Pima Indians Diabetes Database (768 hasta, 8 özellik).

## Docker ile kurulum

Gereksinim: Docker Desktop (Docker Compose ile birlikte).

1. `.env.example` dosyasını `.env` olarak kopyala.
2. Servisleri başlat (PostgreSQL, API ve panel):

```
docker compose up -d --build
docker compose ps
```

3. Pipeline (sırayla):

```
docker compose run --rm app python src/yukle.py
docker compose run --rm app python src/model_egit.py
docker compose run --rm app python src/model_karsilastir.py
docker compose run --rm app python src/tahmin_yaz.py
```

4. Adresler:
   - Panel: http://localhost:8501
   - API ve Swagger arayüzü: http://localhost:8000/apidocs/

Yerel makinede 5432 portu doluysa `.env` dosyasındaki `POSTGRES_PORT`
değerini değiştirin (örneğin 5433).

Durdurmak için `docker compose down`, veriyi de silmek için `docker compose down -v`.

Not: `tahmin_yaz.py` yeniden çalıştırılırsa panelden girilen tahminler silinir.

## Dosya yapısı

| Dosya | Ne yapar |
|---|---|
| `Dockerfile`, `docker-compose.yml` | Container imajı ve servis tanımları |
| `src/schema.sql` | Veritabanı şeması (ilk açılışta uygulanır) |
| `src/yukle.py` | CSV'yi veritabanına bir kez yükler |
| `src/veri_hazirla.py` | SQL (JOIN) ile model verisini çeker, ön işleme |
| `src/model_egit.py`,