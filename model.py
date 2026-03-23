import pandas as pd
from sklearn.ensemble import RandomForestClassifier

# -----------------------------
# 1. Load Dataset
# -----------------------------
data = pd.read_csv("dataset/poultry_data.csv")

# Features
X = data[['feed', 'weight', 'eggs']]

# Labels
y = data['risk']

# -----------------------------
# 2. Train Random Forest Model
# -----------------------------
model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X, y)

# -----------------------------
# 3. Prediction Function
# -----------------------------
def predict_risk(feed, weight, eggs):
    """
    Takes feed (float), weight (float), eggs (int)
    Returns predicted risk: 'Normal', 'Medium Risk', or 'High Risk'
    """

    # Convert input to DataFrame to match training format
    input_data = pd.DataFrame([[feed, weight, eggs]],
                              columns=['feed', 'weight', 'eggs'])

    # Predict
    prediction = model.predict(input_data)

    # Debug print for testing
    print("Prediction from model:", prediction)

    return prediction[0]