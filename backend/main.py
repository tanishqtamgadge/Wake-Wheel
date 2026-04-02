import csv
import math
import os
import platform
import sqlite3
import time
from datetime import datetime

import cv2
import dlib
import imutils
import numpy as np
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from imutils import face_utils
from scipy.spatial import distance as dist

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOGS_DIR = os.path.join(BASE_DIR, "logs")
DB_PATH = os.path.join(BASE_DIR, "app_data.db")
PREDICTOR_PATH = os.path.join(BASE_DIR, "shape_predictor_68_face_landmarks.dat")

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

current_metrics = {"ear": 0.0, "mar": 0.0, "pitch": 0.0, "score": 100}


def get_db_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def create_video_capture():
    if platform.system() == "Windows":
        camera = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    else:
        camera = cv2.VideoCapture(0)

    if camera.isOpened():
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    return camera


def init_storage():
    os.makedirs(LOGS_DIR, exist_ok=True)
    with get_db_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT NOT NULL,
                ended_at TEXT,
                csv_path TEXT NOT NULL,
                sample_count INTEGER NOT NULL DEFAULT 0,
                min_score INTEGER,
                max_score INTEGER,
                latest_score INTEGER
            );

            CREATE TABLE IF NOT EXISTS metric_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                logged_at TEXT NOT NULL,
                ear REAL NOT NULL,
                mar REAL NOT NULL,
                pitch REAL NOT NULL,
                score INTEGER NOT NULL,
                FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE
            );
            """
        )


def create_session():
    started_at = datetime.now()
    csv_path = os.path.join(LOGS_DIR, f"session_{started_at.strftime('%Y%m%d_%H%M%S')}.csv")

    with open(csv_path, mode="w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["Timestamp", "EAR", "MAR", "Pitch", "Score"])

    with get_db_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO sessions (started_at, csv_path, latest_score)
            VALUES (?, ?, ?)
            """,
            (started_at.isoformat(), csv_path, 100),
        )
        session_id = cursor.lastrowid

    return session_id, csv_path


def finish_session(session_id):
    with get_db_connection() as connection:
        connection.execute(
            "UPDATE sessions SET ended_at = ? WHERE id = ?",
            (datetime.now().isoformat(), session_id),
        )


def log_data(session_id, csv_path, ear, mar, pitch, score):
    timestamp = datetime.now()

    with open(csv_path, mode="a", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            [
                timestamp.strftime("%H:%M:%S"),
                f"{ear:.2f}",
                f"{mar:.2f}",
                f"{pitch:.2f}",
                int(score),
            ]
        )

    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO metric_logs (session_id, logged_at, ear, mar, pitch, score)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id, timestamp.isoformat(), ear, mar, pitch, int(score)),
        )
        connection.execute(
            """
            UPDATE sessions
            SET
                sample_count = sample_count + 1,
                min_score = CASE
                    WHEN min_score IS NULL OR ? < min_score THEN ?
                    ELSE min_score
                END,
                max_score = CASE
                    WHEN max_score IS NULL OR ? > max_score THEN ?
                    ELSE max_score
                END,
                latest_score = ?
            WHERE id = ?
            """,
            (int(score), int(score), int(score), int(score), int(score), session_id),
        )


def eye_aspect_ratio(eye):
    a_distance = dist.euclidean(eye[1], eye[5])
    b_distance = dist.euclidean(eye[2], eye[4])
    c_distance = dist.euclidean(eye[0], eye[3])
    return (a_distance + b_distance) / (2.0 * c_distance) if c_distance != 0 else 0


def mouth_aspect_ratio(mouth):
    a_distance = dist.euclidean(mouth[2], mouth[10])
    b_distance = dist.euclidean(mouth[4], mouth[8])
    c_distance = dist.euclidean(mouth[0], mouth[6])
    return (a_distance + b_distance) / (2.0 * c_distance) if c_distance != 0 else 0


def get_head_pose(shape, image_pts_size):
    image_pts = np.array(
        [shape[30], shape[8], shape[36], shape[45], shape[48], shape[54]],
        dtype="double",
    )
    model_pts = np.array(
        [
            (0.0, 0.0, 0.0),
            (0.0, -330.0, -65.0),
            (-225.0, 170.0, -135.0),
            (225.0, 170.0, -135.0),
            (-150.0, -150.0, -125.0),
            (150.0, -150.0, -125.0),
        ]
    )
    focal_length = image_pts_size[1]
    center = (image_pts_size[1] / 2, image_pts_size[0] / 2)
    camera_matrix = np.array(
        [[focal_length, 0, center[0]], [0, focal_length, center[1]], [0, 0, 1]],
        dtype="double",
    )
    dist_coeffs = np.zeros((4, 1))

    _, rotation_vector, translation_vector = cv2.solvePnP(
        model_pts,
        image_pts,
        camera_matrix,
        dist_coeffs,
        flags=cv2.SOLVEPNP_ITERATIVE,
    )
    rotation_matrix, _ = cv2.Rodrigues(rotation_vector)
    proj_matrix = np.hstack((rotation_matrix, translation_vector))
    euler_angles = cv2.decomposeProjectionMatrix(proj_matrix)[6]
    return [float(angle[0]) for angle in euler_angles]


def generate_frames():
    global current_metrics

    ear_thresh, mar_thresh, pitch_thresh = 0.25, 0.65, -15.0
    blink_frames, yawn_frames, sleep_score = 0, 0, 100.0
    last_log_time = time.time()
    failed_reads = 0
    session_id, csv_path = create_session()

    detector = dlib.get_frontal_face_detector()
    predictor = dlib.shape_predictor(PREDICTOR_PATH)
    (l_start, l_end) = face_utils.FACIAL_LANDMARKS_IDXS["left_eye"]
    (r_start, r_end) = face_utils.FACIAL_LANDMARKS_IDXS["right_eye"]
    (m_start, m_end) = face_utils.FACIAL_LANDMARKS_IDXS["mouth"]

    video_stream = create_video_capture()

    if not video_stream.isOpened():
        print("Camera error: unable to open webcam.")
        finish_session(session_id)
        return

    try:
        while True:
            ret, frame = video_stream.read()
            if not ret:
                failed_reads += 1
                print(f"Camera warning: failed to read frame ({failed_reads}/30).")
                time.sleep(0.1)
                if failed_reads >= 30:
                    print("Camera error: webcam stopped returning frames.")
                    break
                continue

            failed_reads = 0

            frame = imutils.resize(frame, width=640)
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = detector(gray, 0)

            for face in faces:
                shape = predictor(gray, face)
                shape = face_utils.shape_to_np(shape)

                ear = (
                    eye_aspect_ratio(shape[l_start:l_end])
                    + eye_aspect_ratio(shape[r_start:r_end])
                ) / 2.0
                mar = mouth_aspect_ratio(shape[m_start:m_end])
                pitch, _, _ = get_head_pose(shape, frame.shape)

                if sleep_score < 100:
                    sleep_score += 0.5

                if ear < ear_thresh:
                    blink_frames += 1
                    if blink_frames > 15:
                        sleep_score -= 2.0
                else:
                    blink_frames = 0

                if mar > mar_thresh:
                    yawn_frames += 1
                    if yawn_frames > 20:
                        sleep_score -= 1.0
                else:
                    yawn_frames = 0

                if pitch < pitch_thresh:
                    sleep_score -= 1.5
                sleep_score = max(0, min(sleep_score, 100))

                current_metrics = {
                    "ear": round(ear, 2),
                    "mar": round(mar, 2),
                    "pitch": round(pitch, 2),
                    "score": int(sleep_score),
                }

                if time.time() - last_log_time > 1:
                    log_data(session_id, csv_path, ear, mar, pitch, sleep_score)
                    last_log_time = time.time()

                (x_pos, y_pos, width, height) = face_utils.rect_to_bb(face)
                cv2.rectangle(
                    frame,
                    (x_pos, y_pos),
                    (x_pos + width, y_pos + height),
                    (0, 255, 0),
                    2,
                )

            ret, buffer = cv2.imencode(".jpg", frame)
            if not ret:
                continue
            frame_bytes = buffer.tobytes()
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
            )
    finally:
        video_stream.release()
        finish_session(session_id)


@app.get("/video_feed")
def video_feed():
    return StreamingResponse(
        generate_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/metrics")
def get_metrics():
    return current_metrics


@app.get("/history")
def get_history():
    with get_db_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                id,
                started_at,
                ended_at,
                csv_path,
                sample_count,
                min_score,
                max_score,
                latest_score,
                ROUND((
                    SELECT AVG(score)
                    FROM metric_logs
                    WHERE metric_logs.session_id = sessions.id
                ), 1) AS average_score
            FROM sessions
            ORDER BY started_at DESC
            LIMIT 10
            """
        ).fetchall()

    return [
        {
            "id": row["id"],
            "started_at": row["started_at"],
            "ended_at": row["ended_at"],
            "csv_path": row["csv_path"],
            "sample_count": row["sample_count"],
            "min_score": row["min_score"],
            "max_score": row["max_score"],
            "latest_score": row["latest_score"],
            "average_score": row["average_score"],
        }
        for row in rows
    ]


init_storage()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
    
