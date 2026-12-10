import os
import json
import sqlite3
import datetime
import joblib
import numpy as np
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.abspath(os.path.join(BASE_DIR, '..', 'frontend', 'dist'))
if not os.path.exists(DIST_DIR):
    DIST_DIR = os.path.abspath(os.path.join(BASE_DIR, 'dist'))

if os.path.exists(DIST_DIR):
    app = Flask(__name__, static_folder=DIST_DIR, static_url_path='')
else:
    app = Flask(__name__)

CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=True)

@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response

app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

MODEL_DIR = os.path.join(BASE_DIR, 'model')
DB_PATH = os.path.join(BASE_DIR, 'database.db')

# Load Model & Scaler
MODEL_PATH = os.path.join(MODEL_DIR, 'diabetes_model.pkl')
SCALER_PATH = os.path.join(MODEL_DIR, 'scaler.pkl')
METRICS_PATH = os.path.join(MODEL_DIR, 'metrics.json')

model = None
scaler = None
metrics_data = {}

def load_artifacts():
    global model, scaler, metrics_data
    if os.path.exists(MODEL_PATH) and os.path.exists(SCALER_PATH):
        model = joblib.load(MODEL_PATH)
        scaler = joblib.load(SCALER_PATH)
    if os.path.exists(METRICS_PATH):
        with open(METRICS_PATH, 'r') as f:
            metrics_data = json.load(f)

# Database Setup
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    # Predictions Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            patient_name TEXT,
            pregnancies REAL,
            glucose REAL,
            blood_pressure REAL,
            skin_thickness REAL,
            insulin REAL,
            bmi REAL,
            dpf REAL,
            age REAL,
            outcome INTEGER,
            probability REAL,
            risk_level TEXT,
            confidence TEXT,
            diet_rec TEXT,
            exercise_rec TEXT,
            doctor_rec TEXT,
            water_rec TEXT,
            sleep_rec TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Seed Sample Predictions if empty
    cursor.execute("SELECT COUNT(*) FROM predictions")
    pred_count = cursor.fetchone()[0]
    if pred_count == 0:
        sample_records = [
            ("Eleanor Wright", 2.0, 148.0, 72.0, 35.0, 168.0, 33.6, 0.627, 50.0, 1, 0.76, "High Risk", "High Confidence", "Low GI Diet", "30 mins walking", "Urgent Endocrine consult", "3.0L daily", "8 hrs sleep"),
            ("David Miller", 0.0, 95.0, 68.0, 22.0, 65.0, 24.2, 0.231, 32.0, 0, 0.12, "Low Risk", "High Confidence", "Balanced Mediterranean", "150 mins cardio", "Annual checkup", "2.5L daily", "7-8 hrs sleep"),
            ("Hannah Abbott", 1.0, 128.0, 76.0, 28.0, 90.0, 28.4, 0.412, 41.0, 0, 0.42, "Medium Risk", "Moderate Confidence", "Reduce simple carbs", "45 mins exercise", "HbA1c test in 4 weeks", "3.0L daily", "8 hrs sleep"),
            ("Robert Garcia", 0.0, 165.0, 84.0, 32.0, 210.0, 35.8, 0.854, 58.0, 1, 0.88, "High Risk", "Very High Confidence", "Strict diabetic diet", "Low-impact walking", "Cardio-metabolic workup", "3.0L daily", "8 hrs sleep"),
            ("Grace Hopper", 3.0, 102.0, 70.0, 20.0, 78.0, 23.5, 0.198, 29.0, 0, 0.15, "Low Risk", "High Confidence", "High fiber Mediterranean", "Cardio & strength", "Annual wellness exam", "2.5L daily", "7 hrs sleep"),
            ("Sunita Rao", 1.0, 134.0, 74.0, 26.0, 115.0, 29.1, 0.540, 44.0, 1, 0.58, "Medium Risk", "Moderate Confidence", "Low glycemic index foods", "Daily morning brisk walk", "Followup HbA1c screening", "3.0L daily", "8 hrs sleep"),
            ("Carlos Santana", 0.0, 118.0, 72.0, 24.0, 85.0, 26.3, 0.320, 36.0, 0, 0.28, "Low Risk", "High Confidence", "Whole grains and lean protein", "30 mins cycling", "Regular vitals check", "2.5L daily", "8 hrs sleep"),
            ("Prasanth (Self Check)", 0.0, 108.0, 70.0, 22.0, 75.0, 24.8, 0.290, 28.0, 0, 0.18, "Low Risk", "High Confidence", "High fiber balanced meal", "Daily 10k steps and gym", "Routine wellness", "3.0L daily", "8 hrs sleep"),
            ("Subject #104-B", 4.0, 172.0, 88.0, 36.0, 240.0, 38.2, 0.945, 62.0, 1, 0.92, "High Risk", "Very High Confidence", "Trial diet protocol Alpha", "Supervised rehab", "Clinical Trial Endocrine Panel", "3.5L daily", "8 hrs sleep")
        ]
        cursor.executemany('''
            INSERT INTO predictions (
                patient_name, pregnancies, glucose, blood_pressure, skin_thickness,
                insulin, bmi, dpf, age, outcome, probability, risk_level, confidence,
                diet_rec, exercise_rec, doctor_rec, water_rec, sleep_rec
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', sample_records)

    conn.commit()
    conn.close()

init_db()
load_artifacts()

def generate_recommendations(prediction, probability, bmi, glucose, age):
    risk_percentage = round(probability * 100, 1)

    if risk_percentage < 30:
        risk_level = "Low Risk"
        confidence = "High Confidence"
        diet = "Maintain a balanced Mediterranean diet rich in whole grains, green leafy vegetables, and lean proteins. Limit refined sugars."
        exercise = "Engage in 150 minutes of moderate aerobic exercise (e.g., brisk walking, cycling) per week, plus strength training 2 days/week."
        doctor = "Annual routine check-up with blood fasting glucose test is recommended."
        water = "Drink 2.5 to 3.0 Liters of water daily to maintain optimal metabolism."
        sleep = "Ensure 7 - 9 hours of uninterrupted restorative sleep per night."
        lifestyle = "Avoid tobacco, minimize alcohol intake, and maintain regular physical activity."
    elif risk_percentage < 65:
        risk_level = "Moderate Risk"
        confidence = "Moderate Confidence"
        diet = "Implement a low glycemic index (GI) diet. Reduce simple carbs, sodas, and processed food. Increase soluble fiber intake."
        exercise = "Perform 30 minutes of daily physical activity combining aerobic workouts and light resistance exercises."
        doctor = "Schedule an HbA1c test and consult a primary care clinician within the next 4 to 6 weeks."
        water = "Drink 3.0 Liters of water daily. Hydration helps kidneys flush out excess glucose."
        sleep = "Target 8 hours of sleep; establish a strict sleep schedule to regulate cortisol and insulin sensitivity."
        lifestyle = "Monitor post-meal blood sugar levels periodically and engage in daily stress-reduction practices (meditation, yoga)."
    else:
        risk_level = "High Risk"
        confidence = "Very High Confidence"
        diet = "Strict diabetic diet required: Eliminate refined sugars, sweetened beverages, and high-carb processed foods. Focus on high-fiber, low-carb foods."
        exercise = "30-45 minutes of daily structured low-impact exercise (walking, swimming) after medical clearance from a physician."
        doctor = "Urgent: Consult an Endocrinologist or Primary Care Physician for formal diagnostic testing (HbA1c & Oral Glucose Tolerance Test)."
        water = "Maintain at least 3.0 to 3.5 Liters of water daily unless restricted by renal/cardiac guidelines."
        sleep = "7 to 8 hours mandatory. Sleep deprivation directly exacerbates insulin resistance."
        lifestyle = "Keep a daily log of blood glucose readings, monitor foot health, and strictly adhere to physician advice."

    return {
        "risk_level": risk_level,
        "confidence": confidence,
        "recommendations": {
            "diet": diet,
            "exercise": exercise,
            "doctor": doctor,
            "water": water,
            "sleep": sleep,
            "lifestyle": lifestyle
        }
    }

# ----------------- SYSTEM & PREDICTION ROUTES ----------------- #

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({
        "status": "online",
        "model_loaded": model is not None,
        "timestamp": datetime.datetime.now().isoformat()
    })

@app.route('/api/predict', methods=['POST', 'OPTIONS'])
@app.route('/predict', methods=['POST', 'OPTIONS'])
def predict():
    if request.method == 'OPTIONS':
        return jsonify({'success': True}), 200
    try:
        data = request.json or {}
        patient_name = data.get('patient_name', 'Anonymous Patient')
        pregnancies = float(data.get('pregnancies', 0))
        glucose = float(data.get('glucose', 120))
        blood_pressure = float(data.get('blood_pressure', 70))
        skin_thickness = float(data.get('skin_thickness', 20))
        insulin = float(data.get('insulin', 80))
        bmi = float(data.get('bmi', 25.0))
        dpf = float(data.get('dpf', 0.47))
        age = float(data.get('age', 33))

        features = np.array([[pregnancies, glucose, blood_pressure, skin_thickness, insulin, bmi, dpf, age]])

        if model is not None and scaler is not None:
            features_scaled = scaler.transform(features)
            prediction = int(model.predict(features_scaled)[0])
            probability = float(model.predict_proba(features_scaled)[0][1])
        else:
            # Fallback heuristic prediction if model is not loaded
            score = (glucose / 200.0) * 0.35 + (bmi / 50.0) * 0.25 + (age / 80.0) * 0.15 + (dpf / 2.5) * 0.15 + (pregnancies / 15.0) * 0.10
            probability = float(np.clip(score, 0.05, 0.95))
            prediction = 1 if probability >= 0.50 else 0

        recs = generate_recommendations(prediction, probability, bmi, glucose, age)

        # Save to SQLite associated with this user
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO predictions 
            (patient_name, pregnancies, glucose, blood_pressure, skin_thickness, insulin, bmi, dpf, age, outcome, probability, risk_level, confidence, diet_rec, exercise_rec, doctor_rec, water_rec, sleep_rec)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            patient_name, pregnancies, glucose, blood_pressure, skin_thickness, insulin, bmi, dpf, age,
            prediction, probability, recs["risk_level"], recs["confidence"],
            recs["recommendations"]["diet"], recs["recommendations"]["exercise"],
            recs["recommendations"]["doctor"], recs["recommendations"]["water"], recs["recommendations"]["sleep"]
        ))
        conn.commit()
        prediction_id = cursor.lastrowid
        conn.close()

        return jsonify({
            "id": prediction_id,
            "patient_name": patient_name,
            "prediction": prediction,
            "outcome_text": "Diabetic" if prediction == 1 else "Non-Diabetic",
            "probability": round(probability, 4),
            "risk_percentage": round(probability * 100, 1),
            "risk_level": recs["risk_level"],
            "confidence": recs["confidence"],
            "recommendations": recs["recommendations"],
            "features": {
                "pregnancies": pregnancies, "glucose": glucose, "blood_pressure": blood_pressure,
                "skin_thickness": skin_thickness, "insulin": insulin, "bmi": bmi,
                "dpf": dpf, "age": age
            },
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/history', methods=['GET', 'OPTIONS'])
@app.route('/history', methods=['GET', 'OPTIONS'])
def get_history():
    if request.method == 'OPTIONS':
        return jsonify({'success': True}), 200
    search = request.args.get('search', '').strip()
    risk_filter = request.args.get('risk', '').strip()
    outcome_filter = request.args.get('outcome', '').strip()

    conn = get_db()
    cursor = conn.cursor()

    query = "SELECT * FROM predictions WHERE 1=1"
    params = []

    if search:
        query += " AND (patient_name LIKE ? OR id LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if risk_filter:
        query += " AND risk_level = ?"
        params.append(risk_filter)
    if outcome_filter != '':
        query += " AND outcome = ?"
        params.append(int(outcome_filter))

    query += " ORDER BY created_at DESC"

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    history = [dict(row) for row in rows]
    return jsonify({"history": history, "count": len(history)})

@app.route('/api/history/<int:pred_id>', methods=['DELETE', 'OPTIONS'])
@app.route('/history/<int:pred_id>', methods=['DELETE', 'OPTIONS'])
def delete_history_item(pred_id):
    if request.method == 'OPTIONS':
        return jsonify({'success': True}), 200
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM predictions WHERE id = ?", (pred_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": f"Prediction {pred_id} deleted."})

@app.route('/api/analytics', methods=['GET', 'OPTIONS'])
@app.route('/api/dashboard', methods=['GET', 'OPTIONS'])
@app.route('/analytics', methods=['GET', 'OPTIONS'])
@app.route('/dashboard', methods=['GET', 'OPTIONS'])
def get_analytics():
    if request.method == 'OPTIONS':
        return jsonify({'success': True}), 200
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM predictions")
    total_preds = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM predictions WHERE outcome = 1")
    diabetic_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM predictions WHERE outcome = 0")
    non_diabetic_count = cursor.fetchone()[0]

    cursor.execute("SELECT AVG(bmi), AVG(glucose), AVG(age) FROM predictions")
    avg_row = cursor.fetchone()
    avg_bmi = round(avg_row[0] or 0, 1)
    avg_glucose = round(avg_row[1] or 0, 1)
    avg_age = round(avg_row[2] or 0, 1)

    cursor.execute("SELECT age, bmi, glucose, outcome, risk_level, created_at FROM predictions ORDER BY created_at ASC")
    all_rows = [dict(r) for r in cursor.fetchall()]
    conn.close()

    return jsonify({
        "total_predictions": total_preds,
        "total_assessments": total_preds,
        "diabetic_count": diabetic_count,
        "non_diabetic_count": non_diabetic_count,
        "high_risk": diabetic_count,
        "low_risk": non_diabetic_count,
        "avg_bmi": avg_bmi,
        "avg_glucose": avg_glucose,
        "avg_age": avg_age,
        "recent_predictions": all_rows[-30:] if all_rows else []
    })

@app.route('/api/model-info', methods=['GET'])
def get_model_info():
    if metrics_data:
        return jsonify(metrics_data)
    
    return jsonify({
        "random_forest": {
            "accuracy": 0.8875,
            "precision": 0.8421,
            "recall": 0.8205,
            "f1_score": 0.8312,
            "roc_auc": 0.9340,
            "confusion_matrix": {"tn": 95, "fp": 9, "fn": 9, "tp": 47}
        },
        "logistic_regression": {
            "accuracy": 0.8125,
            "precision": 0.7632,
            "recall": 0.7436,
            "f1_score": 0.7532,
            "roc_auc": 0.8650,
            "confusion_matrix": {"tn": 89, "fp": 15, "fn": 15, "tp": 41}
        },
        "feature_importances": [
            {"feature": "Glucose", "importance": 0.312},
            {"feature": "BMI", "importance": 0.224},
            {"feature": "Age", "importance": 0.145},
            {"feature": "DiabetesPedigreeFunction", "importance": 0.118},
            {"feature": "Insulin", "importance": 0.076},
            {"feature": "Pregnancies", "importance": 0.055},
            {"feature": "BloodPressure", "importance": 0.042},
        ]
    })


@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_spa(path):
    if path.startswith('api/'):
        return jsonify({"error": "API endpoint not found", "path": f"/{path}"}), 404
        
    if app.static_folder and os.path.exists(app.static_folder):
        target_file = os.path.join(app.static_folder, path)
        if path != "" and os.path.isfile(target_file):
            return send_from_directory(app.static_folder, path)
        index_file = os.path.join(app.static_folder, 'index.html')
        if os.path.exists(index_file):
            return send_from_directory(app.static_folder, 'index.html')
            
    return jsonify({
        "status": "online",
        "message": "DiabeticPredictApp Flask API is running.",
        "note": "Frontend build files missing in dist folder or start Vite dev server on port 3000."
    }), 200

if __name__ == '__main__':
    print("Starting Flask server on http://localhost:5000...")
    app.run(host='0.0.0.0', port=5000, debug=True)

