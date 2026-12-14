import pandas as pd

df = pd.read_csv("data/diabetes.csv")

print("Boyut (satır, sütun):", df.shape)
print("\nİlk 5 satır:")
print(df.head())

print("\nSütun tipleri ve boş değerler:")
print(df.info())

print("\nİstatistiksel özet:")
print(df.describe())

print("\nHedef dağılımı (Outcome):")
print(df["Outcome"].value_counts())

print("\nDeğeri 0 olan kayıt sayısı (şüpheli sütunlar):")
cols = ["Glucose", "BloodPressure", "SkinThickness", "Insulin", "BMI"]
print((df[cols] == 0).sum())