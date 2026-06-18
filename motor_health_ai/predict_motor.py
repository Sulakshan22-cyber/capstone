import pandas as pd
import joblib


def main():
    model = joblib.load("motor_rf_model.pkl")

    temperature = float(input("Temperature: "))
    vibration = float(input("Vibration: "))
    current = float(input("Current: "))

    data = pd.DataFrame({
        "Temperature":[temperature],
        "Vibration":[vibration],
        "Current":[current]
    })

    prediction = model.predict(data)[0]

    status = {
        0:"NORMAL",
        1:"WARNING",
        2:"FAULTY"
    }

    print("\nMotor Status:", status[prediction])

    prob = model.predict_proba(data)[0]

    print("\nConfidence")
    print(f"Normal : {prob[0]*100:.2f}%")
    print(f"Warning: {prob[1]*100:.2f}%")
    print(f"Faulty : {prob[2]*100:.2f}%")


if __name__ == "__main__":
    main()