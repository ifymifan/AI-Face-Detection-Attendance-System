# ============================================================
# PROJECT: AI FACE DETECTION & ATTENDANCE SYSTEM
# FILE: main.py
# TECHNOLOGY: Python, OpenCV, Face Recognition, SQLite, Tkinter
# ============================================================

import cv2
import face_recognition
import numpy as np
import sqlite3
import csv
import os
import pickle
import tkinter as tk

from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageTk
from datetime import datetime


# ============================================================
# STEP 1: CONFIGURATION
# ============================================================

APP_TITLE = "AI Face Detection & Attendance System"

DATABASE_FILE = "attendance.db"
KNOWN_FACES_FOLDER = "known_faces"

FACE_TOLERANCE = 0.48
PROCESS_SCALE = 0.5

os.makedirs(KNOWN_FACES_FOLDER, exist_ok=True)


# ============================================================
# STEP 2: DATABASE SETUP
# ============================================================

def connect_database():
    return sqlite3.connect(DATABASE_FILE)


def create_database():

    connection = connect_database()
    cursor = connection.cursor()

    # Store face templates for enrolled participants
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS face_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            encoding BLOB NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    # Store attendance records
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            UNIQUE(name, date)
        )
    """)

    connection.commit()
    connection.close()


# ============================================================
# STEP 3: LOAD ENROLLED FACE TEMPLATES
# ============================================================

def load_known_faces():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT name, encoding
        FROM face_templates
    """)

    records = cursor.fetchall()
    connection.close()

    known_names = []
    known_encodings = []

    for name, encoding_blob in records:

        encoding = pickle.loads(encoding_blob)

        known_names.append(name)
        known_encodings.append(encoding)

    return known_names, known_encodings


# ============================================================
# STEP 4: REGISTER ATTENDANCE
# ============================================================

def mark_attendance(name):

    now = datetime.now()

    current_date = now.strftime("%Y-%m-%d")
    current_time = now.strftime("%H:%M:%S")

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT OR IGNORE INTO attendance
        (name, date, time)
        VALUES (?, ?, ?)
    """, (name, current_date, current_time))

    connection.commit()

    was_recorded = cursor.rowcount == 1

    connection.close()

    if was_recorded:
        print(f"Attendance recorded: {name} at {current_time}")

    return was_recorded


# ============================================================
# STEP 5: ENROLL A PARTICIPANT
# ============================================================

def enroll_face():

    name = name_entry.get().strip()

    if not name:
        messagebox.showwarning(
            "Missing Name",
            "Please enter the participant's name."
        )
        return

    if current_frame is None:
        messagebox.showwarning(
            "Camera Error",
            "No webcam frame is available."
        )
        return

    # Use the same processing resolution as recognition for consistent detection
    rgb_frame = cv2.cvtColor(
        current_frame.copy(),
        cv2.COLOR_BGR2RGB
    )

    small_rgb_frame = cv2.resize(
        rgb_frame,
        (0, 0),
        fx=PROCESS_SCALE,
        fy=PROCESS_SCALE
    )

    # Detect faces
    face_locations = face_recognition.face_locations(
        small_rgb_frame,
        model="hog"
    )

    if len(face_locations) == 0:
        messagebox.showwarning(
            "Face Detection",
            "No face detected. Move closer to the camera and ensure one face is clearly visible."
        )
        return

    if len(face_locations) > 1:
        messagebox.showwarning(
            "Face Detection",
            f"{len(face_locations)} faces detected. Make sure exactly one face is visible."
        )
        return

    # Generate face encoding
    face_encodings = face_recognition.face_encodings(
        small_rgb_frame,
        face_locations
    )

    if len(face_encodings) != 1:

        messagebox.showerror(
            "Enrollment Error",
            "Could not generate face encoding."
        )

        return

    encoding = face_encodings[0]

    # Save face image locally
    safe_name = "".join(
        character for character in name
        if character.isalnum() or character in (" ", "_", "-")
    ).strip()

    person_folder = os.path.join(
        KNOWN_FACES_FOLDER,
        safe_name
    )

    os.makedirs(person_folder, exist_ok=True)

    image_path = os.path.join(
        person_folder,
        datetime.now().strftime("%Y%m%d_%H%M%S") + ".jpg"
    )

    cv2.imwrite(image_path, current_frame)

    # Save encoding in database
    encoding_blob = pickle.dumps(encoding)

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO face_templates
        (name, encoding, created_at)
        VALUES (?, ?, ?)
    """, (
        name,
        encoding_blob,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    connection.commit()
    connection.close()

    # Reload enrolled participants
    global known_names, known_encodings

    known_names, known_encodings = load_known_faces()

    messagebox.showinfo(
        "Enrollment Successful",
        f"{name} has been enrolled successfully."
    )

    name_entry.delete(0, tk.END)


# ============================================================
# STEP 6: EXPORT ATTENDANCE TO CSV
# ============================================================

def export_attendance():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT name, date, time
        FROM attendance
        ORDER BY date DESC, time DESC
    """)

    records = cursor.fetchall()

    connection.close()

    if not records:

        messagebox.showinfo(
            "Export",
            "No attendance records found."
        )

        return

    file_path = filedialog.asksaveasfilename(
        defaultextension=".csv",
        filetypes=[("CSV files", "*.csv")],
        initialfile="attendance.csv"
    )

    if not file_path:
        return

    with open(
        file_path,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "Participant Name",
            "Date",
            "Time"
        ])

        writer.writerows(records)

    messagebox.showinfo(
        "Export Successful",
        f"Attendance exported to:\n{file_path}"
    )


# ============================================================
# STEP 7: UPDATE ATTENDANCE TABLE
# ============================================================

def refresh_attendance_table():

    for item in attendance_table.get_children():
        attendance_table.delete(item)

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT name, date, time
        FROM attendance
        ORDER BY date DESC, time DESC
        LIMIT 100
    """)

    records = cursor.fetchall()

    connection.close()

    for record in records:
        attendance_table.insert(
            "",
            tk.END,
            values=record
        )


# ============================================================
# STEP 8: RECOGNIZE FACES
# ============================================================

def recognize_faces(frame):

    # Resize frame for faster processing
    small_frame = cv2.resize(
        frame,
        (0, 0),
        fx=PROCESS_SCALE,
        fy=PROCESS_SCALE
    )

    # Convert BGR to RGB
    rgb_small_frame = cv2.cvtColor(
        small_frame,
        cv2.COLOR_BGR2RGB
    )

    # Detect faces
    face_locations = face_recognition.face_locations(
        rgb_small_frame,
        model="hog"
    )

    # Generate encodings
    face_encodings = face_recognition.face_encodings(
        rgb_small_frame,
        face_locations
    )

    detected_faces = []

    for face_encoding, face_location in zip(
        face_encodings,
        face_locations
    ):

        name = "Unknown"

        if len(known_encodings) > 0:

            distances = face_recognition.face_distance(
                known_encodings,
                face_encoding
            )

            best_match_index = np.argmin(distances)

            best_distance = distances[best_match_index]

            if best_distance <= FACE_TOLERANCE:

                name = known_names[best_match_index]

        # Scale coordinates back to original frame
        top, right, bottom, left = face_location

        top = int(top / PROCESS_SCALE)
        right = int(right / PROCESS_SCALE)
        bottom = int(bottom / PROCESS_SCALE)
        left = int(left / PROCESS_SCALE)

        detected_faces.append(
            (name, top, right, bottom, left)
        )

    return detected_faces


# ============================================================
# STEP 9: WEBCAM PROCESSING
# ============================================================

def update_camera():

    global current_frame

    if not camera.isOpened():
        return

    success, frame = camera.read()

    if not success:
        root.after(100, update_camera)
        return

    current_frame = frame.copy()

    # Recognize faces
    detected_faces = recognize_faces(frame)

    for name, top, right, bottom, left in detected_faces:

        # Green box for known participants
        # Red box for unknown participants
        if name != "Unknown":

            box_color = (0, 255, 0)

            mark_attendance(name)

        else:

            box_color = (0, 0, 255)

        # Draw bounding box
        cv2.rectangle(
            frame,
            (left, top),
            (right, bottom),
            box_color,
            2
        )

        # Draw name label
        cv2.rectangle(
            frame,
            (left, top - 30),
            (right, top),
            box_color,
            cv2.FILLED
        )

        cv2.putText(
            frame,
            name,
            (left + 5, top - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2
        )

    # Convert frame to Tkinter image
    rgb_frame = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2RGB
    )

    image = Image.fromarray(rgb_frame)

    image = image.resize(
        (640, 480)
    )

    photo = ImageTk.PhotoImage(image=image)

    camera_label.configure(image=photo)

    camera_label.image = photo

    # Refresh attendance table
    refresh_attendance_table()

    # Schedule next frame
    root.after(10, update_camera)


# ============================================================
# STEP 10: CREATE GRAPHICAL USER INTERFACE
# ============================================================

create_database()

known_names, known_encodings = load_known_faces()

current_frame = None

camera = cv2.VideoCapture(0)

root = tk.Tk()

root.title(APP_TITLE)

root.geometry("1000x800")

root.protocol(
    "WM_DELETE_WINDOW",
    lambda: close_application()
)


# ------------------------------------------------------------
# HEADER
# ------------------------------------------------------------

header_label = tk.Label(
    root,
    text="AI FACE DETECTION & ATTENDANCE SYSTEM",
    font=("Arial", 18, "bold")
)

header_label.pack(pady=10)


# ------------------------------------------------------------
# CAMERA DISPLAY
# ------------------------------------------------------------

camera_label = tk.Label(root)

camera_label.pack(pady=10)


# ------------------------------------------------------------
# ENROLLMENT SECTION
# ------------------------------------------------------------

enrollment_frame = tk.Frame(root)

enrollment_frame.pack(pady=10)

name_label = tk.Label(
    enrollment_frame,
    text="Participant Name:",
    font=("Arial", 12)
)

name_label.grid(
    row=0,
    column=0,
    padx=5
)

name_entry = tk.Entry(
    enrollment_frame,
    font=("Arial", 12),
    width=25
)

name_entry.grid(
    row=0,
    column=1,
    padx=5
)


enroll_button = tk.Button(
    enrollment_frame,
    text="Enroll Face",
    command=enroll_face,
    font=("Arial", 12),
    bg="#4CAF50",
    fg="white"
)

enroll_button.grid(
    row=0,
    column=2,
    padx=10
)


# ------------------------------------------------------------
# EXPORT BUTTON
# ------------------------------------------------------------

export_button = tk.Button(
    root,
    text="Export Attendance to CSV",
    command=export_attendance,
    font=("Arial", 12),
    bg="#2196F3",
    fg="white"
)

export_button.pack(pady=10)


# ------------------------------------------------------------
# ATTENDANCE TABLE
# ------------------------------------------------------------

table_label = tk.Label(
    root,
    text="Attendance Records",
    font=("Arial", 14, "bold")
)

table_label.pack(pady=5)


attendance_table = ttk.Treeview(
    root,
    columns=("Name", "Date", "Time"),
    show="headings",
    height=8
)

attendance_table.heading(
    "Name",
    text="Participant Name"
)

attendance_table.heading(
    "Date",
    text="Date"
)

attendance_table.heading(
    "Time",
    text="Time"
)

attendance_table.column(
    "Name",
    width=300
)

attendance_table.column(
    "Date",
    width=200
)

attendance_table.column(
    "Time",
    width=200
)

attendance_table.pack(
    fill=tk.X,
    padx=20,
    pady=10
)


# ============================================================
# STEP 11: CLOSE APPLICATION
# ============================================================

def close_application():

    if camera.isOpened():
        camera.release()

    root.destroy()


# ============================================================
# STEP 12: START APPLICATION
# ============================================================

if not camera.isOpened():

    messagebox.showerror(
        "Camera Error",
        "Could not access webcam."
    )

else:

    update_camera()

root.mainloop()

# ============================================================
# END OF APPLICATION
# ============================================================
