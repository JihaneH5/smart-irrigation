"""
Week 3 – Intelligent Irrigation Control Platform
Flask web interface with real-time monitoring, manual control, alerts, and data logging.
"""

import json
import math
import os
import random
import threading
import time
from collections import deque
from datetime import datetime, timedelta

import numpy as np
import requests
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# ─────────────────────────── CONFIG ───────────────────────────
THRESHOLD = 0.58
SOIL_LOW_THRESHOLD = 15.0
SOIL_WARN_THRESHOLD = 20.0
COOLDOWN_MINUTES = 60          # minimum gap between irrigation runs
IRRIGATION_DURATION_MIN = 30   # simulated pump run time

WINDOW_3H  = 9
WINDOW_6H  = 18
WINDOW_12H = 36

SENSORS = [
    'water_SOIL', 'temp_SOIL', 'Temperature', 'Humidity',
    'SolarRadiation', 'Rain', 'WindSpeed', 'Pressure',
    'conduct_SOIL', 'BatV', 'WindGust', 'RainRate', 'UV'
]
DEFAULT_VALUES = {
    'water_SOIL': 20.0, 'temp_SOIL': 20.0, 'Temperature': 20.0,
    'Humidity': 60.0, 'SolarRadiation': 100.0, 'Rain': 0.0,
    'WindSpeed': 2.0, 'Pressure': 1013.0, 'conduct_SOIL': 150.0,
    'BatV': 3.3, 'WindGust': 4.0, 'RainRate': 0.0, 'UV': 0.0,
}

# ─────────────────────────── STATE ───────────────────────────
state = {
    "humidity": 20.0,
    "ai_decision": "OFF",       # ON / OFF
    "pump_status": "OFF",       # ON / OFF
    "manual_override": False,   # True = user controls pump
    "irrigation_active": False,
    "irrigation_end": None,
    "last_irrigation": None,    # datetime
    "alerts": [],               # list of alert strings
    "api_error": False,
    "weekly_avg": None,
    "irrigation_days_per_week": 1,
}

# Rolling sensor history (deque per sensor)
history = {s: deque([DEFAULT_VALUES[s]] * WINDOW_12H, maxlen=WINDOW_12H) for s in SENSORS}

# Data log (timestamp, humidity, ai_decision, pump_status)
data_log = deque(maxlen=500)

lock = threading.Lock()

# ─────────────────────────── MODEL (optional) ─────────────────
# If real model files exist, load them; otherwise use rule-based AI.
model = None
scaler = None
feature_cols = None
try:
    import joblib
    model = joblib.load("irrigation_model.pkl")
    scaler = joblib.load("scaler.pkl")
    with open("config.json") as f:
        feature_cols = json.load(f)["feature_cols"]
    print("✓ ML model loaded.")
except Exception:
    print("ℹ No ML model found – using rule-based AI fallback.")


# ─────────────────────────── HELPERS ─────────────────────────

def push_alert(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    with lock:
        state["alerts"].insert(0, f"[{ts}] {msg}")
        if len(state["alerts"]) > 20:
            state["alerts"].pop()


def get_soil_moisture():
    """Fetch from TTN API; fall back to simulated value."""
    # Secrets are read from environment variables (see .env.example), never committed.
    API_KEY = os.environ.get("TTN_API_KEY", "")
    APP_ID  = os.environ.get("TTN_APP_ID", "a8404180a75e149b")
    URL = f"https://eu1.cloud.thethings.network/api/v3/as/applications/{APP_ID}/packages/storage/uplink_message"
    try:
        if not API_KEY:
            raise Exception("TTN_API_KEY not set")
        headers = {"Authorization": f"Bearer {API_KEY}"}
        resp = requests.get(URL, headers=headers, timeout=10)
        if resp.status_code != 200:
            raise Exception(f"HTTP {resp.status_code}")
        lines = [l for l in resp.text.strip().split('\n') if l]
        last = json.loads(lines[-1])
        water = last['result']['uplink_message']['decoded_payload']['water_SOIL']
        state["api_error"] = False
        return float(water)
    except Exception as e:
        state["api_error"] = True
        push_alert(f"⚠ API error: {e} – using simulated value")
        # Simulate a slow downward drift so the demo is interesting
        prev = state["humidity"]
        return round(max(5.0, min(40.0, prev + random.uniform(-1.5, 0.8))), 1)


def get_weather_data():
    lat, lon = 31.877707, -8.314422
    url = (f"https://api.open-meteo.com/v1/forecast"
           f"?latitude={lat}&longitude={lon}&current=temperature_2m,relative_humidity_2m,"
           f"precipitation,rain,wind_speed_10m,wind_gusts_10m,surface_pressure,shortwave_radiation")
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            raise Exception(f"HTTP {resp.status_code}")
        c = resp.json()["current"]
        return {
            'Temperature': c['temperature_2m'], 'Humidity': c['relative_humidity_2m'],
            'Rain': c.get('rain', 0.0), 'RainRate': 0.0,
            'WindSpeed': c['wind_speed_10m'], 'WindGust': c['wind_gusts_10m'],
            'Pressure': c['surface_pressure'], 'SolarRadiation': c['shortwave_radiation'], 'UV': 0.0,
        }
    except Exception:
        return {k: DEFAULT_VALUES[k] for k in DEFAULT_VALUES if k in SENSORS}


def build_feature_vector(current_reading, weather, now):
    base = {}
    for key in SENSORS:
        base[key] = current_reading.get(key, weather.get(key, DEFAULT_VALUES.get(key, 0.0)))
    base['hour_sin'] = math.sin(2 * math.pi * now.hour / 24)
    base['hour_cos'] = math.cos(2 * math.pi * now.hour / 24)
    base['doy_sin']  = math.sin(2 * math.pi * now.timetuple().tm_yday / 365)
    base['doy_cos']  = math.cos(2 * math.pi * now.timetuple().tm_yday / 365)
    base['dow_sin']  = math.sin(2 * math.pi * now.weekday() / 7)
    base['dow_cos']  = math.cos(2 * math.pi * now.weekday() / 7)
    base['is_daytime'] = 1 if 6 <= now.hour < 20 else 0
    for name in ['water_SOIL', 'temp_SOIL', 'Temperature', 'Humidity', 'SolarRadiation', 'Rain']:
        hist = list(history[name])
        for win, label in [(WINDOW_3H, '3h'), (WINDOW_6H, '6h'), (WINDOW_12H, '12h')]:
            arr = np.array(hist[-win:]) if len(hist) >= win else np.array(hist)
            base[f'{name}_roll_mean_{label}'] = np.mean(arr)
            base[f'{name}_roll_std_{label}']  = np.std(arr)
    water_hist = list(history['water_SOIL'])
    for lag in [9, 18, 36]:
        base[f'water_SOIL_lag_{lag}pas'] = water_hist[-lag] if len(water_hist) >= lag else base['water_SOIL']
    base['water_SOIL_diff1']  = water_hist[-1] - water_hist[-2]  if len(water_hist) >= 2  else 0.0
    base['water_SOIL_diff3h'] = water_hist[-1] - water_hist[-WINDOW_3H] if len(water_hist) >= WINDOW_3H else 0.0
    rain_hist = list(history['Rain'])
    base['rain_cum_6h']  = sum(rain_hist[-WINDOW_6H:])
    base['rain_cum_12h'] = sum(rain_hist[-WINDOW_12H:])
    base['soil_stress'] = (1 - base['water_SOIL'] / 100) * base['conduct_SOIL']
    stress_hist = [(1 - w/100) * base['conduct_SOIL'] for w in water_hist]
    base['soil_stress_roll_3h'] = np.mean(stress_hist[-WINDOW_3H:]) if len(stress_hist) >= WINDOW_3H else base['soil_stress']
    if feature_cols:
        for col in feature_cols:
            if col not in base:
                base[col] = 0.0
        vec = np.array([[base.get(c, 0.0) for c in feature_cols]])
        return vec
    return None


def ai_predict(soil, weather, now):
    """Return (decision: bool, probability: float)"""
    if model and scaler and feature_cols:
        current = {'water_SOIL': soil, 'temp_SOIL': 20.0, 'conduct_SOIL': 150.0, 'BatV': 3.3}
        features = build_feature_vector(current, weather, now)
        if features is not None:
            fs = scaler.transform(features)
            proba = model.predict_proba(fs)[0, 1]
            return (proba >= THRESHOLD and soil < SOIL_LOW_THRESHOLD), round(proba, 3)
    # Rule-based fallback
    decision = soil < SOIL_LOW_THRESHOLD
    proba = round(max(0.0, min(1.0, (SOIL_LOW_THRESHOLD - soil) / SOIL_LOW_THRESHOLD)), 3)
    return decision, proba


def weekly_analysis(week_readings):
    """Compute weekly stats and recommend irrigation frequency."""
    if not week_readings:
        return None, 1
    avg = round(np.mean(week_readings), 1)
    if avg < 15:
        days = 3
    elif avg < 20:
        days = 2
    else:
        days = 1
    return avg, days


def cooldown_ok():
    last = state.get("last_irrigation")
    if last is None:
        return True
    return (datetime.now() - last).total_seconds() / 60 >= COOLDOWN_MINUTES


# ─────────────────────────── BACKGROUND LOOP ─────────────────

def irrigation_cycle():
    """Background thread: fetch data every 20 min, make decisions, log."""
    weekly_readings = []
    cycle_count = 0

    while True:
        now = datetime.now()
        soil = get_soil_moisture()
        weather = get_weather_data()

        # Update rolling history
        for s in SENSORS:
            val = soil if s == 'water_SOIL' else weather.get(s, DEFAULT_VALUES[s])
            history[s].append(val)

        # Weekly analysis
        weekly_readings.append(soil)
        cycle_count += 1
        if cycle_count >= 504:          # 7 days × 24h × 3 readings/h
            avg, days = weekly_analysis(weekly_readings)
            with lock:
                state["weekly_avg"] = avg
                state["irrigation_days_per_week"] = days
            weekly_readings = []
            cycle_count = 0
        else:
            avg, days = weekly_analysis(weekly_readings)
            with lock:
                state["weekly_avg"] = avg
                state["irrigation_days_per_week"] = days

        # AI prediction
        ai_on, proba = ai_predict(soil, weather, now)
        ai_decision = "ON" if ai_on else "OFF"

        # Check if active irrigation should stop
        with lock:
            if state["irrigation_active"] and state["irrigation_end"]:
                if datetime.now() >= state["irrigation_end"]:
                    state["irrigation_active"] = False
                    state["pump_status"] = "OFF"
                    push_alert("✅ Irrigation completed (30 min cycle done)")

        # Apply decision (unless manual override)
        with lock:
            state["humidity"]    = soil
            state["ai_decision"] = ai_decision
            manual = state["manual_override"]

        if not manual:
            with lock:
                if ai_on and cooldown_ok() and not state["irrigation_active"]:
                    state["pump_status"] = "ON"
                    state["irrigation_active"] = True
                    state["last_irrigation"] = now
                    state["irrigation_end"] = now + timedelta(minutes=IRRIGATION_DURATION_MIN)
                    push_alert(f"💧 Irrigation started (AI decision, soil={soil}%, p={proba})")
                elif not state["irrigation_active"]:
                    state["pump_status"] = "OFF"

        # Alerts
        if soil < SOIL_LOW_THRESHOLD:
            push_alert(f"🔴 Critical: soil humidity very low ({soil}%)")
        elif soil < SOIL_WARN_THRESHOLD:
            push_alert(f"🟡 Warning: soil humidity low ({soil}%)")

        # Log entry
        with lock:
            data_log.append({
                "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
                "humidity": soil,
                "ai_decision": ai_decision,
                "pump_status": state["pump_status"],
                "proba": proba,
            })

        time.sleep(20 * 60)   # 20-minute interval


# ─────────────────────────── ROUTES ──────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/status")
def api_status():
    with lock:
        s = dict(state)
        s["irrigation_end"] = s["irrigation_end"].strftime("%H:%M:%S") if s["irrigation_end"] else None
        s["last_irrigation"] = s["last_irrigation"].strftime("%Y-%m-%d %H:%M:%S") if s["last_irrigation"] else None
    return jsonify(s)


@app.route("/api/pump", methods=["POST"])
def api_pump():
    data = request.get_json()
    action = data.get("action", "").upper()   # "ON" or "OFF"
    with lock:
        state["manual_override"] = True
        if action == "ON":
            if not state["irrigation_active"] and cooldown_ok():
                state["pump_status"] = "ON"
                state["irrigation_active"] = True
                state["last_irrigation"] = datetime.now()
                state["irrigation_end"] = datetime.now() + timedelta(minutes=IRRIGATION_DURATION_MIN)
                push_alert("👆 Manual irrigation started by user")
            elif not cooldown_ok():
                return jsonify({"ok": False, "msg": "Cooldown active – please wait before irrigating again."})
        else:
            state["pump_status"] = "OFF"
            state["irrigation_active"] = False
            state["irrigation_end"] = None
            push_alert("🛑 Irrigation stopped manually by user")
    return jsonify({"ok": True})


@app.route("/api/override", methods=["POST"])
def api_override():
    data = request.get_json()
    enabled = data.get("enabled", False)
    with lock:
        state["manual_override"] = enabled
        if not enabled:
            push_alert("🤖 Switched back to AI auto-control")
        else:
            push_alert("👤 Manual override enabled")
    return jsonify({"ok": True})


@app.route("/api/log")
def api_log():
    with lock:
        return jsonify(list(data_log))


@app.route("/api/trigger_now", methods=["POST"])
def api_trigger_now():
    """Force an immediate sensor read cycle (for demo/testing)."""
    threading.Thread(target=_quick_cycle, daemon=True).start()
    return jsonify({"ok": True})


def _quick_cycle():
    soil = get_soil_moisture()
    weather = get_weather_data()
    now = datetime.now()
    for s in SENSORS:
        val = soil if s == 'water_SOIL' else weather.get(s, DEFAULT_VALUES[s])
        history[s].append(val)
    ai_on, proba = ai_predict(soil, weather, now)
    ai_decision = "ON" if ai_on else "OFF"
    avg, days = weekly_analysis(list(history['water_SOIL']))
    with lock:
        state["humidity"] = soil
        state["ai_decision"] = ai_decision
        state["weekly_avg"] = round(avg, 1) if avg else None
        state["irrigation_days_per_week"] = days
        data_log.append({
            "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
            "humidity": soil,
            "ai_decision": ai_decision,
            "pump_status": state["pump_status"],
            "proba": proba,
        })


# ─────────────────────────── MAIN ────────────────────────────

if __name__ == "__main__":
    # Seed with an initial quick cycle so the dashboard shows data immediately
    _quick_cycle()
    # Start background polling thread
    t = threading.Thread(target=irrigation_cycle, daemon=True)
    t.start()
    app.run(host="0.0.0.0", port=5000, debug=False)
