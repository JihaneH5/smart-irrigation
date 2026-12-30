# 🌱 Irrigation Control Platform – Week 3

A simple Flask web dashboard that integrates the Week 2 AI irrigation system
into a full control platform accessible from any browser (PC or mobile).

---

## Project Structure

```
irrigation_app/
├── app.py                 ← Flask server + AI logic + background loop
├── requirements.txt
├── templates/
│   └── index.html         ← Dashboard (all-in-one HTML + Chart.js)
├── irrigation_model.pkl   ← (copy from Week 2 – optional)
├── scaler.pkl             ← (copy from Week 2 – optional)
└── config.json            ← (copy from Week 2 – optional)
```

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. (Optional) Copy your Week 2 model files into this folder
cp ../irrigation_model.pkl .
cp ../scaler.pkl .
cp ../config.json .

# 3. Run the server
python app.py

# 4. Open in browser
http://localhost:5000
```

On Raspberry Pi, open from any device on the same network:
```
http://<raspberry-pi-ip>:5000
```

---

## Features by Level

### Level 1 – Dashboard (Mandatory) ✅
- Real-time soil humidity display
- AI decision (ON / OFF) with colour-coded badge
- Pump status (ON / OFF)
- Responsive layout – works on PC and mobile

### Level 2 – Manual Control ✅
- "Start Irrigation" and "Stop Irrigation" buttons
- "Enable Manual Override" toggle – user commands override the AI
- Cooldown protection (60 min between irrigations)

### Level 3 – Alerts ✅
- Alert when humidity < 15 % (critical) or < 20 % (warning)
- Alert when irrigation is triggered (manual or AI)
- Alert when TTN API call fails (falls back to simulated data)

### Level 4 – Data Logging & Visualisation ✅
- Every reading is stored in memory (last 500 entries)
- Live line chart shows the last 60 data points
- Chart tracks humidity and pump state over time
- "Refresh Now" button forces an immediate sensor cycle

---

## Week 3 Planning Logic

### Weekly Analysis
- Computes rolling average of all humidity readings over 7 days
- Shown in the "Weekly Avg" KPI card

### Irrigation Planning
| Average Humidity | Recommended days/week |
|-----------------|----------------------|
| < 15 %          | 3                    |
| 15 – 20 %       | 2                    |
| ≥ 20 %          | 1                    |

### Hybrid System
- Background thread polls the TTN API every 20 minutes
- AI makes a real-time decision (ML model if available, else rule-based)
- Manual override has higher priority than AI

---

## Week 2 Deliverables (from notebook) ✅
All Week 2 logic is **integrated into app.py**:
- Model selection: Random Forest (via `irrigation_model.pkl`) with rule-based fallback
- API integration: TTN API + Open-Meteo weather (every 20 min background thread)
- Model deployment: `ai_predict()` function
- Decision logic: `humidity < 15 AND model predicts → irrigate`
- Irrigation control: 30-minute simulated pump run
- Cooldown: 60-minute protection against repeated irrigation
