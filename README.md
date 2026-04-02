# Driver Fatigue Detection System

A real-time driver drowsiness monitoring project built with a `FastAPI` backend and a `Next.js` frontend.

The system uses a webcam to detect facial landmarks, track eye closure, yawning, and head drop, then calculates a live fatigue score and plays an alarm when the driver appears critically drowsy.

## Features

- Real-time webcam-based face monitoring
- Eye blink detection using `EAR`
- Yawn detection using `MAR`
- Head pose tracking for head-drop detection
- Live fatigue score and dashboard metrics
- Alarm when fatigue becomes critical
- Session history stored in SQLite
- CSV log export for recorded sessions

## Tech Stack

- Frontend: `Next.js`, `React`, `TypeScript`, `Tailwind CSS`
- Backend: `Python`, `FastAPI`, `OpenCV`, `dlib`, `imutils`, `scipy`
- Storage: `SQLite`, `CSV`

## Project Structure

```text
backend/
  main.py
  requirement.txt
  shape_predictor_68_face_landmarks.dat
  logs/

frontend/
  app/
  public/
  package.json

logs/
setup.txt
README.md
```

## Setup

### Backend

```powershell
cd backend
py -3.11 -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirement.txt
python main.py
```

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open:

```text
http://localhost:3000
```

## Important Notes

- Use `Python 3.11`
- Keep both frontend and backend running
- Enable webcam access in Windows
- Close other apps using the camera before running the project
- Keep `backend/shape_predictor_68_face_landmarks.dat` in place

## Alarm Logic

- Monitoring starts automatically
- Alarm starts when system status reaches `0`
- Alarm stops when the eyes open again

## Logs and History

- SQLite database: `backend/app_data.db`
- Session logs: `backend/logs/`
- Old root-level logs: `logs/`

## Troubleshooting

If port `8000` is already in use:

```powershell
netstat -ano | findstr :8000
taskkill /PID <PID> /F
```

If dependency installation fails:

```powershell
cd backend
Remove-Item -Recurse -Force venv
py -3.11 -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirement.txt
```
