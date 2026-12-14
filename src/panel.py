import joblib
import pandas as pd
import streamlit as st
from sqlalchemy import text
from sklearn.metrics import (accuracy_score, precision_score, recall_score,
                             f1_score, confusion_matrix)
from db import get_engine
from veri_hazirla import SIFIR_OLAMAZ

SECILEN_MODEL = "logistic_regression_dengeli"

st.set_page_config(page_title="Diyabet Risk Paneli", layout="wide")
st.title("Diyabet Risk Tahmini Paneli")
st.caption("PostgreSQL + scikit-learn. Egitim amaclidir, tibbi tavsiye degildir.")


@st.cache_resource
def engine():
    return get_engine()


@st.cache_resource
def model_yukle():
    return joblib.load(f"models/{SECILEN_MODEL}.joblib")


def sorgu(sql):
    return pd.read_sql(sql, engine())


sekme1, sekme2, sekme3 = st.tabs(
    ["Model karsilastirma", "Veritabanindaki tahminler", "Yeni hasta"])

# ---------------- Sekme 1: metrikler (SQL JOIN ile) ----------------
with sekme1:
    df = sorgu("""
        SELECT pr.model_name, pr.predicted_label, d.outcome
        FROM predictions pr
        JOIN diagnoses d ON d.patient_id = pr.patient_id
    """)
    if df.empty:
        st.warning("predictions tablosu bos. Once python src/tahmin_yaz.py calistir.")
    else:
        satirlar = []
        for ad, g in df.groupby("model_name"):
            satirlar.append({
                "model": ad,
                "hasta": len(g),
                "accuracy": accuracy_score(g.outcome, g.predicted_label),
                "precision": precision_score(g.outcome, g.predicted_label),
                "recall": recall_score(g.outcome, g.predicted_label),
                "f1": f1_score(g.outcome, g.predicted_label),
            })
        metrik = pd.DataFrame(satirlar).set_index("model").round(3)
        st.subheader("Metrikler (test hastalari)")
        st.dataframe(metrik)
        st.bar_chart(metrik[["accuracy", "precision", "recall", "f1"]])

        st.subheader("Confusion matrix")
        secenekler = list(metrik.index)
        varsayilan = (secenekler.index(SECILEN_MODEL)
                      if SECILEN_MODEL in secenekler else 0)
        secim = st.selectbox("Model", secenekler, index=varsayilan)
        g = df[df.model_name == secim]
        cm = confusion_matrix(g.outcome, g.predicted_label)
        st.dataframe(pd.DataFrame(
            cm, index=["Gercek: yok", "Gercek: var"],
            columns=["Tahmin: yok", "Tahmin: var"]))
        st.caption(f"Kacirilan hasta: {cm[1][0]}")

# ---------------- Sekme 2: tahmin tablosu ----------------
with sekme2:
    st.subheader("Son 200 tahmin")
    st.dataframe(sorgu("""
        SELECT pr.prediction_id, pr.patient_id, pr.model_name,
               pr.predicted_label, pr.probability, d.outcome AS gercek,
               pr.created_at
        FROM predictions pr
        LEFT JOIN diagnoses d ON d.patient_id = pr.patient_id
        ORDER BY pr.created_at DESC, pr.prediction_id DESC
        LIMIT 200
    """))
    st.caption("Gercek bos ise hasta formdan girilmistir, gercek etiketi bilinmiyor.")

# ---------------- Sekme 3: yeni hasta ----------------
with sekme3:
    st.subheader(f"Yeni hasta icin risk tahmini ({SECILEN_MODEL})")
    st.caption("Bilinmeyen olcumler icin 0 gir, eksik deger olarak islenir.")

    with st.form("hasta_formu"):
        c1, c2 = st.columns(2)
        with c1:
            age = st.number_input("Yas", min_value=1, max_value=120, value=35)
            preg = st.number_input("Hamilelik sayisi", min_value=0, max_value=20, value=1)
            glucose = st.number_input("Glikoz", min_value=0, max_value=300, value=120)
            bp = st.number_input("Kan basinci (diyastolik)", min_value=0, max_value=200, value=70)
        with c2:
            skin = st.number_input("Cilt kalinligi", min_value=0, max_value=100, value=20)
            insulin = st.number_input("Insulin", min_value=0, max_value=900, value=80)
            bmi = st.number_input("BMI", min_value=0.0, max_value=70.0, value=28.0, step=0.1)
            ped = st.number_input("Diyabet soygecmisi skoru", min_value=0.0,
                                  max_value=3.0, value=0.4, step=0.01)
        gonder = st.form_submit_button("Tahmin et ve veritabanina kaydet")

    if gonder:
        ham = {"age": int(age), "pregnancies": int(preg), "glucose": int(glucose),
               "blood_pressure": int(bp), "skin_thickness": int(skin),
               "insulin": int(insulin), "bmi": float(bmi),
               "diabetes_pedigree": float(ped)}
        # Egitimdeki ayni kural: 0 olamayacak sutunlarda 0 = eksik (NULL)
        kayit = {k: (None if k in SIFIR_OLAMAZ and v == 0 else v)
                 for k, v in ham.items()}

        model = model_yukle()
        x = pd.DataFrame([kayit], dtype=float)[list(model.feature_names_in_)]
        etiket = int(model.predict(x)[0])
        olasilik = round(float(model.predict_proba(x)[0, 1]), 4)

        with engine().begin() as conn:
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

        if etiket == 1:
            st.error(f"Yuksek risk: diyabet olasiligi %{olasilik * 100:.1f}")
        else:
            st.success(f"Dusuk risk: diyabet olasiligi %{olasilik * 100:.1f}")
        st.info(f"Hasta veritabanina patient_id = {pid} ile kaydedildi. "
                "Ikinci sekmede gorebilirsin.")