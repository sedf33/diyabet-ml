-- Tekrar calistirilabilsin diye once eski tablolari siler
DROP TABLE IF EXISTS predictions, diagnoses, measurements, patients, diabetes_flat CASCADE;

CREATE TABLE patients (
    patient_id   SERIAL PRIMARY KEY,
    age          SMALLINT NOT NULL CHECK (age > 0),
    pregnancies  SMALLINT NOT NULL CHECK (pregnancies >= 0)
);

CREATE TABLE measurements (
    measurement_id     SERIAL PRIMARY KEY,
    patient_id         INTEGER NOT NULL UNIQUE
                       REFERENCES patients(patient_id) ON DELETE CASCADE,
    glucose            SMALLINT,
    blood_pressure     SMALLINT,
    skin_thickness     SMALLINT,
    insulin            SMALLINT,
    bmi                NUMERIC(4,1),
    diabetes_pedigree  NUMERIC(5,3)
);

CREATE TABLE diagnoses (
    patient_id  INTEGER PRIMARY KEY
                REFERENCES patients(patient_id) ON DELETE CASCADE,
    outcome     SMALLINT NOT NULL CHECK (outcome IN (0, 1))
);

CREATE TABLE predictions (
    prediction_id    SERIAL PRIMARY KEY,
    patient_id       INTEGER NOT NULL
                     REFERENCES patients(patient_id) ON DELETE CASCADE,
    model_name       VARCHAR(50) NOT NULL,
    predicted_label  SMALLINT NOT NULL CHECK (predicted_label IN (0, 1)),
    probability      NUMERIC(5,4) NOT NULL CHECK (probability BETWEEN 0 AND 1),
    created_at       TIMESTAMP NOT NULL DEFAULT NOW()
);

-- PostgreSQL yabanci anahtar sutunlarina otomatik indeks koymaz
CREATE INDEX idx_predictions_patient ON predictions(patient_id);
CREATE INDEX idx_predictions_model   ON predictions(model_name);

CREATE TABLE diabetes_flat (
    patient_id         INTEGER PRIMARY KEY,
    pregnancies        SMALLINT,
    glucose            SMALLINT,
    blood_pressure     SMALLINT,
    skin_thickness     SMALLINT,
    insulin            SMALLINT,
    bmi                NUMERIC(4,1),
    diabetes_pedigree  NUMERIC(5,3),
    age                SMALLINT,
    outcome            SMALLINT
);