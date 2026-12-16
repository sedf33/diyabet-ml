import os

import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")
SECILEN_MODEL = "logistic_regression_dengeli"

st.set_page_config(page_title="Diyabet Risk Paneli", layout="wide")
st.title("Diyabet Risk Tahmini Paneli")
st.caption("Streamlit paneli -> Flask API -> PostgreSQL. "
           "Egitim amaclidir, tibbi tavsiye degildir.")


def api_get(yol, **parametreler):
    """API'ye GET istegi atar. Hata olursa panelde gosterir ve None dondurur."""
    try:
        cevap = requests.get(f"{API_URL}{yol}", params=parametreler, timeout=10)
        cevap.raise_for_status()
        return cevap.json()
    except requests.RequestException as hata:
        st.error(f"API'ye ulasilamadi ({API_URL}{yol}): {hata}")
        return None


sekme1, sekme2, sekme3 = st.tabs(
    ["Model karsilastirma", "Veritabanindaki tahminler", "Yeni hasta"])

# ---------------- Sekme 1: metrikler (GET /metrics) ----------------
with sekme1:
    veri = api_get("/metrics")
    if veri is not None:
        modeller = veri["modeller"]
        if not modeller:
            st.warning("predictions tablosu bos. Once python src/tahmin_yaz.py calistir.")
        else:
            metrik = pd.DataFrame(modeller).set_index("model")
            tablo = metrik[["hasta", "accuracy", "precision", "recall", "f1"]]
            st.subheader("Metrikler (test hastalari)")
            st.dataframe(tablo)
            st.bar_chart(tablo[["accuracy", "precision", "recall", "f1"]])

            st.subheader("Confusion matrix")
            secenekler = list(metrik.index)
            varsayilan = (secenekler.index(SECILEN_MODEL)
                          if SECILEN_MODEL in secenekler else 0)
            secim = st.selectbox("Model", secenekler, index=varsayilan)
            cm = metrik.loc[secim, "confusion_matrix"]
            st.dataframe(pd.DataFrame(
                [[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]],
                index=["Gercek: yok", "Gercek: var"],
                columns=["Tahmin: yok", "Tahmin: var"]))
            st.caption(f"Kacirilan hasta: {metrik.loc[secim, 'kacirilan_hasta']}")

# ---------------- Sekme 2: tahmin tablosu (GET /predictions) ----------------
with sekme2:
    st.subheader("Son 200 tahmin")
    veri = api_get("/predictions", limit=200)
    if veri is not None:
        st.dataframe(pd.DataFrame(veri))
        st.caption("Gercek bos ise hasta formdan girilmistir, gercek etiketi bilinmiyor.")

# ---------------- Sekme 3: yeni hasta (POST /patients) ----------------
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
        govde = {"age": int(age), "pregnancies": int(preg), "glucose": int(glucose),
                 "blood_pressure": int(bp), "skin_thickness": int(skin),
                 "insulin": int(insulin), "bmi": float(bmi),
                 "diabetes_pedigree": float(ped)}
        try:
            cevap = requests.post(f"{API_URL}/patients", json=govde, timeout=10)
        except requests.RequestException as hata:
            st.error(f"API'ye ulasilamadi: {hata}")
        else:
            sonuc = cevap.json()
            if cevap.status_code == 201:
                olasilik = sonuc["probability"]
                if sonuc["predicted_label"] == 1:
                    st.error(f"Yuksek risk: diyabet olasiligi %{olasilik * 100:.1f}")
                else:
                    st.success(f"Dusuk risk: diyabet olasiligi %{olasilik * 100:.1f}")
                st.info(f"Hasta API uzerinden veritabanina patient_id = "
                        f"{sonuc['patient_id']} ile kaydedildi. "
                        "Ikinci sekmede gorebilirsin.")
            else:
                st.error(f"API hatasi ({cevap.status_code}): {sonuc.get('hata')}")
                for detay in sonuc.get("detaylar", []):
                    st.write(f"- {detay}")