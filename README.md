# 🏥 Smart Hospital AI

> AI-powered hospital queue management — real-time people detection, automatic appointment rescheduling, and instant SMS notifications.

---

## ✨ Features

- **👁️ AI People Detection** — YOLOv8 counts patients in the waiting area via webcam or video file
- **📅 Smart Queue Management** — Automatically delays appointments based on live congestion (0 / +15 / +30 / +45 min)
- **📊 Real-Time Dashboard** — Live Streamlit UI with Plotly charts, queue severity indicators, and appointment list
- **💬 SMS Notifications** — Twilio-powered alerts for booking confirmations, delays, and check-ins
- **📱 Mobile App** — Flutter Android app for patients (APK in [Releases](../../releases))
- **🔌 REST API** — Full FastAPI backend with auto-generated docs at `/docs`

---

## 🏗️ Architecture

```
┌─────────────────────┐     ┌──────────────────────┐
│   Flutter App        │     │  Streamlit Dashboard  │
│   (Android APK)      │     │  localhost:8501        │
└────────┬────────────┘     └──────────┬───────────┘
         │                             │
         ▼                             ▼
┌─────────────────────────────────────────────────────┐
│              FastAPI Backend  :8000                  │
│  /patients  /appointments  /checkin  /queue/update   │
│  SQLAlchemy ORM  →  SQLite (or PostgreSQL)           │
└─────────────────────┬───────────────────────────────┘
                      │
         ┌────────────┴────────────┐
         ▼                         ▼
┌─────────────────┐     ┌──────────────────────┐
│  YOLOv8 + OpenCV │     │   Twilio SMS API      │
│  People Detector │     │   Notifications       │
│  Webcam / Video  │     └──────────────────────┘
└─────────────────┘
```

---

## 📁 Project Structure

```
smart-hospital-ai/
├── hospital/
│   ├── ai/
│   │   └── detector.py        # YOLOv8 people detection engine
│   ├── backend/
│   │   └── api.py             # FastAPI REST API
│   ├── dashboard/
│   │   └── app.py             # Streamlit real-time dashboard
│   ├── database/
│   │   └── models.py          # SQLAlchemy models (Patient, Appointment, CheckIn, QueueLog)
│   ├── logic/
│   │   └── queue_logic.py     # Delay calculation & hybrid patient counting
│   ├── notifications/
│   │   └── sms.py             # Twilio SMS wrapper
│   ├── mockvideo/             # Place mockvideo.mp4 here for video mode
│   ├── main.py                # Entry point — orchestrates detection + backend
│   ├── run.py                 # Starts the FastAPI server (uvicorn)
│   ├── requirements.txt
│   ├── setup.bat              # Windows first-time setup
│   └── start_all.bat          # Windows one-click launcher
├── .env.example               # Environment variable template
├── .gitignore
└── README.md
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.10+
- A webcam (or use `--mock` / `--video` mode)
- [Twilio account](https://www.twilio.com) *(optional — SMS falls back to console if not configured)*

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/smart-hospital-ai.git
cd smart-hospital-ai/hospital
```

### 2. Create a virtual environment

```bash
python -m venv venv

# Windows
call venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> ⚠️ First install takes 5–10 minutes — PyTorch and Ultralytics are large packages.

### 4. Configure environment

```bash
cp .env.example .env
```

Open `.env` and fill in your Twilio credentials. If you skip this, SMS messages are printed to the console instead.

---

## ▶️ Running the System

You need **3 terminal windows** running simultaneously.

### Terminal 1 — Backend API

```bash
python run.py
```

Wait for: `Application startup complete`
Test at: [http://localhost:8000/docs](http://localhost:8000/docs)

### Terminal 2 — Dashboard

```bash
streamlit run dashboard/app.py
```

Open: [http://localhost:8501](http://localhost:8501)

### Terminal 3 — AI Detection (choose one mode)

```bash
# No camera — random mock data (good for testing)
python main.py --mock --no-backend

# Live webcam
python main.py --no-backend

# Video file (place mockvideo.mp4 in the mockvideo/ folder)
python main.py --video --no-backend

# Custom video file path
python main.py --file "C:\path\to\video.mp4" --no-backend
```

### Windows shortcut

Double-click `start_all.bat` to launch the backend + dashboard automatically.

---

## 🧠 How the Queue Logic Works

| Active Patients | Delay Applied |
|----------------|---------------|
| 0 – 2          | No delay      |
| 3 – 5          | +15 minutes   |
| 6 – 8          | +30 minutes   |
| 9+             | +45 minutes   |

**Hybrid patient count** blends camera detections with check-in records:

```
active = max(checked_in, 0.4 × detected + 0.6 × checked_in)
```

This prevents false positives from companions or passers-by inflating the queue.

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/patients` | Register a new patient |
| `GET` | `/patients` | List all patients |
| `POST` | `/appointments` | Book appointment (auto-applies delay) |
| `GET` | `/appointments` | List all appointments |
| `GET` | `/appointments/{id}/cancel` | Cancel an appointment |
| `POST` | `/checkin` | Patient checks in |
| `POST` | `/checkout/{patient_id}` | Patient checks out |
| `GET` | `/checkins/active` | Active check-ins |
| `PUT` | `/queue/update` | Push detection result |
| `GET` | `/queue/status` | Current queue status |
| `GET` | `/queue/history` | Queue history log |
| `GET` | `/stats` | Dashboard summary stats |

Full interactive docs: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 📱 Mobile App (Flutter)

The Android patient app is available as a pre-built APK in the [Releases](../../releases) section.

To build from source, open the Flutter project in Android Studio and run:

```bash
flutter pub get
flutter build apk --release
```

---

## ⚙️ Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `TWILIO_ACCOUNT_SID` | Twilio Account SID | *(console fallback)* |
| `TWILIO_AUTH_TOKEN` | Twilio Auth Token | *(console fallback)* |
| `TWILIO_PHONE_NUMBER` | Twilio sender number | *(console fallback)* |
| `BACKEND_URL` | FastAPI base URL | `http://localhost:8000` |
| `DETECTION_INTERVAL` | Seconds between queue pushes | `5` |
| `DATABASE_URL` | SQLAlchemy connection string | `sqlite:///./smart_hospital.db` |

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| AI Detection | YOLOv8 (Ultralytics), OpenCV |
| Backend | FastAPI, Uvicorn, SQLAlchemy |
| Database | SQLite (default), PostgreSQL-ready |
| Dashboard | Streamlit, Plotly |
| Notifications | Twilio SMS |
| Mobile | Flutter (Android) |

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.
