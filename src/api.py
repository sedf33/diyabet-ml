import os
from datetime import datetime
from decimal import Decimal

import joblib
import pandas as pd
from flasgger import Swagger
from flask import Flask, jsonify, redirect, request
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score)
from sqlalchemy import text

from db import get_engine
from veri_hazirla import SIFIR_OLAMAZ

SECILEN_MODEL = "logistic_regression_dengeli"
MODEL_DIZINI = os.getenv("MODEL_DIZINI", "models")

# Girdi kurallari: alan -> (en kucuk, en buyuk, tam sayi mi)
ALANLAR = {
    "age": (1, 120, True),
    "pregnancies": (0, 20, True),
    "glucose": (0, 300, True),
    "blood_pressure": (0, 200, True),
    "skin_thickness": (0, 100, True),
    "insulin": (0, 900, True),
    "bmi": (0.0, 70.0, False),
    "diabetes_pedigree": (0.0, 3.0, False),
}

app = Flask(__name__)
app.json.ensure_ascii = False

Swagger(app, template={
    "info": {
        "title": "Diyabet Risk Tahmini API",
        "description": ("PostgreSQL uzerindeki hasta, olcum ve tahmin verilerine "
                        "erisim ve yeni hasta icin risk tahmini. "
                        "Egitim amaclidir, tibbi tavsiye degildir."),
        "version": "1.0",
    },
})

engine = get_engine()
_model_onbellek = {"mtime": None, "model": None}


def model_yukle():
    """Modeli diskten okur; dosya degismisse (yeniden egitim) tekrar okur."""
    yol = f"{MODEL_DIZINI}/{SECILEN_MODEL}.joblib"
    mtime = os.path.getmtime(yol)  # dosya yoksa FileNotFoundError verir
    if _model_onbellek["mtime"] != mtime:
        _model_onbellek["model"] = joblib.load(yol)
        _model_onbellek["mtime"] = mtime
    return _model_onbellek["model"]


def temizle(deger):
    """JSON'a uygun hale getirir: Decimal -> float, tarih -> yazi."""
    if isinstance(deger, Decimal):
        return float(deger)
    if isinstance(deger, datetime):
        return deger.isoformat(sep=" ", timespec="seconds")
    return deger


def satir_sozluk(satir):
    return {k: temizle(v) for k, v in satir._mapping.items()}


def dogrula(veri):
    """Gelen JSON'u kontrol eder. (kayit, hatalar) dondurur."""
    hatalar = []
    kayit = {}
    for alan, (en_az, en_cok, tam_sayi) in ALANLAR.items():
        if alan not in veri:
            hatalar.append(f"{alan}: zorunlu alan")
            continue
        deger = veri[alan]
        # bool, Python'da int'in alt sinifidir; True/False kabul etmiyoruz
        if isinstance(deger, bool) or not isinstance(deger, (int, float)):
            hatalar.append(f"{alan}: sayi olmali")
            continue
        if tam_sayi and float(deger) != int(deger):
            hatalar.append(f"{alan}: tam sayi olmali")
            continue
        if not en_az <= deger <= en_cok:
            hatalar.append(f"{alan}: {en_az} ile {en_cok} arasinda olmali")
            continue
        kayit[alan] = int(deger) if tam_sayi else float(deger)
    if hatalar:
        return None, hatalar
    # Egitimdeki ayni kural: 0 olamayacak sutunlarda 0 = eksik (NULL)
    for alan in SIFIR_OLAMAZ:
        if kayit[alan] == 0:
            kayit[alan] = None
    return kayit, []


@app.get("/")
def ana_sayfa():
    return redirect("/apidocs/")


@app.get("/health")
def health():
    """Servis ve veritabani baglantisi calisiyor mu
    ---
    tags:
      - Sistem
    responses:
      200:
        description: Servis ve veritabani calisiyor
      503:
        description: Veritabanina baglanilamadi
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        return jsonify({"durum": "hata",
                        "mesaj": "Veritabanina baglanilamadi"}), 503
    return jsonify({"durum": "ok", "veritabani": "baglanti var"})


@app.get("/patients/<int:patient_id>")
def hasta_getir(patient_id):
    """Bir hastanin olcumleri, gercek etiketi ve tahminleri
    ---
    tags:
      - Hastalar
    parameters:
      - name: patient_id
        in: path
        type: integer
        required: true
        description: Hasta kimligi (ornek 1)
    responses:
      200:
        description: Hasta bulundu
      404:
        description: Boyle bir hasta yok
    """
    # LEFT JOIN: panelden eklenen hastalarin diagnoses kaydi yok, onlar da gelsin
    hasta = """
        SELECT p.patient_id, p.age, p.pregnancies,
               m.glucose, m.blood_pressure, m.skin_thickness,
               m.insulin, m.bmi, m.diabetes_pedigree,
               d.outcome AS gercek_etiket
        FROM patients p
        LEFT JOIN measurements m ON m.patient_id = p.patient_id
        LEFT JOIN diagnoses d    ON d.patient_id = p.patient_id
        WHERE p.patient_id = :pid
    """
    tahmin = """
        SELECT prediction_id, model_name, predicted_label, probability, created_at
        FROM predictions
        WHERE patient_id = :pid
        ORDER BY prediction_id
    """
    with engine.connect() as conn:
        satir = conn.execute(text(hasta), {"pid": patient_id}).first()
        if satir is None:
            return jsonify({"hata": f"patient_id={patient_id} bulunamadi"}), 404
        tahminler = conn.execute(text(tahmin), {"pid": patient_id}).all()
    sonuc = satir_sozluk(satir)
    sonuc["tahminler"] = [satir_sozluk(t) for t in tahminler]
    return jsonify(sonuc)


@app.get("/predictions")
def tahminler():
    """Veritabanindaki tahminler (en yeniden eskiye)
    ---
    tags:
      - Tahminler
    parameters:
      - name: model
        in: query
        type: string
        required: false
        description: Model adina gore filtre (ornek logistic_regression_dengeli)
      - name: patient_id
        in: query
        type: integer
        required: false
        description: Hasta kimligine gore filtre
      - name: limit
        in: query
        type: integer
        required: false
        default: 50
        description: En fazla kac kayit donsun (1-500)
    responses:
      200:
        description: Tahmin listesi
      400:
        description: Gecersiz parametre
    """
    pid = request.args.get("patient_id", type=int)
    if "patient_id" in request.args and pid is None:
        return jsonify({"hata": "patient_id tam sayi olmali"}), 400
    limit = request.args.get("limit", default=50, type=int)
    if limit is None or not 1 <= limit <= 500:
        return jsonify({"hata": "limit 1 ile 500 arasinda bir tam sayi olmali"}), 400
    model = request.args.get("model")

    sorgu = """
        SELECT pr.prediction_id, pr.patient_id, pr.model_name,
               pr.predicted_label, pr.probability,
               d.outcome AS gercek, pr.created_at
        FROM predictions pr
        LEFT JOIN diagnoses d ON d.patient_id = pr.patient_id
        WHERE (:model IS NULL OR pr.model_name = :model)
          AND (:pid IS NULL OR pr.patient_id = :pid)
        ORDER BY pr.created_at DESC, pr.prediction_id DESC
        LIMIT :limit
    """
    with engine.connect() as conn:
        satirlar = conn.execute(
            text(sorgu), {"model": model, "pid": pid, "limit": limit}).all()
    return jsonify([satir_sozluk(s) for s in satirlar])


@app.get("/metrics")
def metrikler():
    """Dort modelin test seti metrikleri (predictions ve diagnoses JOIN'inden)
    ---
    tags:
      - Tahminler
    responses:
      200:
        description: Model basina accuracy, precision, recall, f1 ve confusion matrix
    """
    sorgu = """
        SELECT pr.model_name, pr.predicted_label, d.outcome
        FROM predictions pr
        JOIN diagnoses d ON d.patient_id = pr.patient_id
    """
    with engine.connect() as conn:
        df = pd.read_sql(text(sorgu), conn)

    sonuc = []
    for ad, g in df.groupby("model_name"):
        gercek, tahmin = g["outcome"], g["predicted_label"]
        tn, fp, fn, tp = confusion_matrix(gercek, tahmin, labels=[0, 1]).ravel()
        sonuc.append({
            "model": ad,
            "hasta": int(len(g)),
            "accuracy": round(float(accuracy_score(gercek, tahmin)), 3),
            "precision": round(float(precision_score(gercek, tahmin, zero_division=0)), 3),
            "recall": round(float(recall_score(gercek, tahmin, zero_division=0)), 3),
            "f1": round(float(f1_score(gercek, tahmin, zero_division=0)), 3),
            "confusion_matrix": {"tn": int(tn), "fp": int(fp),
                                 "fn": int(fn), "tp": int(tp)},
            "kacirilan_hasta": int(fn),
        })
    return jsonify({"modeller": sonuc})


@app.post("/patients")
def hasta_ekle():
    """Yeni hasta ekler, risk tahmini yapar, hepsini tek transaction'da kaydeder
    ---
    tags:
      - Hastalar
    consumes:
      - application/json
    parameters:
      - name: govde
        in: body
        required: true
        schema:
          type: object
          required: [age, pregnancies, glucose, blood_pressure, skin_thickness,
                     insulin, bmi, diabetes_pedigree]
          properties:
            age: {type: integer, example: 55}
            pregnancies: {type: integer, example: 2}
            glucose: {type: integer, example: 180}
            blood_pressure: {type: integer, example: 80}
            skin_thickness: {type: integer, example: 30}
            insulin: {type: integer, example: 150}
            bmi: {type: number, example: 38.0}
            diabetes_pedigree: {type: number, example: 0.8}
    responses:
      201:
        description: Hasta ve tahmin kaydedildi
      400:
        description: Gecersiz girdi
      503:
        description: Model dosyasi bulunamadi
    """
    veri = request.get_json(silent=True)
    if not isinstance(veri, dict):
        return jsonify({"hata": "Govde JSON nesnesi olmali"}), 400
    kayit, hatalar = dogrula(veri)
    if hatalar:
        return jsonify({"hata": "Gecersiz girdi", "detaylar": hatalar}), 400

    try:
        model = model_yukle()
    except FileNotFoundError:
        return jsonify({
            "hata": "Model dosyasi bulunamadi. Once "
                    "python src/model_karsilastir.py calistirin."}), 503

    x = pd.DataFrame([kayit], dtype=float)[list(model.feature_names_in_)]
    etiket = int(model.predict(x)[0])
    olasilik = round(float(model.predict_proba(x)[0, 1]), 4)

    # Hasta, olcum ve tahmin birlikte yazilir; biri basarisiz olursa hicbiri kalmaz
    with engine.begin() as conn:
        pid = conn.execute(text(
            "INSERT INTO patients (age, pregnancies) "
            "VALUES (:age, :pregnancies) RETURNING patient_id"), kayit).scalar()
        conn.execute(text(
            "INSERT INTO measurements (patient_id, glucose, blood_pressure, "
            "skin_thickness, insulin, bmi, diabetes_pedigree) VALUES "
            "(:pid, :glucose, :blood_pressure, :skin_thickness, :insulin, "
            ":bmi, :diabetes_pedigree)"), {**kayit, "pid": pid})
        conn.execute(text(
            "INSERT INTO predictions (patient_id, model_name, predicted_label, "
            "probability) VALUES (:pid, :m, :e, :o)"),
            {"pid": pid, "m": SECILEN_MODEL, "e": etiket, "o": olasilik})

    return jsonify({
        "patient_id": pid,
        "model": SECILEN_MODEL,
        "predicted_label": etiket,
        "probability": olasilik,
        "risk": "yuksek" if etiket == 1 else "dusuk",
    }), 201


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)