import streamlit as st
import pandas as pd
import joblib
import matplotlib.pyplot as plt

model = joblib.load("motor_rf_model.pkl")

st.set_page_config(
    page_title="Motor Health Monitoring",
    layout="wide"
)

st.title("⚙ Electrical Motor Health Monitoring")

st.sidebar.header("Sensor Inputs")

temperature = st.sidebar.slider(
    "Temperature",
    0.0,
    120.0,
    35.0
)

vibration = st.sidebar.slider(
    "Vibration",
    0.0,
    10.0,
    1.0
)

current = st.sidebar.slider(
    "Current",
    0.0,
    30.0,
    5.0
)

input_df = pd.DataFrame({
    "Temperature":[temperature],
    "Vibration":[vibration],
    "Current":[current]
})

prediction = model.predict(input_df)[0]
probability = model.predict_proba(input_df)[0]

status_map = {
    0:"NORMAL",
    1:"WARNING",
    2:"FAULTY"
}

status = status_map[prediction]

st.subheader("Motor Status")

if status == "NORMAL":
    st.success(status)

elif status == "WARNING":
    st.warning(status)

else:
    st.error(status)

col1,col2,col3 = st.columns(3)

with col1:
    st.metric("Temperature", f"{temperature:.1f} °C")

with col2:
    st.metric("Vibration", f"{vibration:.1f} mm/s")

with col3:
    st.metric("Current", f"{current:.1f} A")

st.subheader("Prediction Confidence")

st.write(f"Normal : {probability[0]*100:.2f}%")
st.write(f"Warning : {probability[1]*100:.2f}%")
st.write(f"Faulty : {probability[2]*100:.2f}%")

st.progress(float(max(probability)))

st.subheader("Feature Importance")

features = [
    "Temperature",
    "Vibration",
    "Current"
]

importance = model.feature_importances_

fig, ax = plt.subplots()

ax.bar(features, importance)

ax.set_ylabel("Importance")

st.pyplot(fig)

st.subheader("Input Data")

st.dataframe(input_df)