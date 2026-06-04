# Face-X — Admin Kiosk Attendance System

## Overview

**Face-X** is a secure, web-based **facial recognition attendance system** designed for institutional use. It runs as a local web server (Flask) and is accessed through any web browser. Only an authorised **administrator** can log in and operate the kiosk. The system captures student faces via webcam, registers them, and marks their attendance automatically — sending email confirmations in real time.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3, Flask |
| Face Recognition | OpenCV (Haar Cascade) + KNN (scikit-learn) |
| Data Storage | Pickle files (`.pkl`), CSV |
| Email | Gmail SMTP via `smtplib` |
| Frontend | HTML, CSS (Glassmorphism), Vanilla JS, WebRTC |
| Auth | OTP (6-digit, 5-min expiry) + Face ID |

---

## Project Structure

```
Face-X/
├── app.py                         # Main Flask application (all routes & logic)
├── email_sender.py                # Email utility (OTP + attendance notification)
├── train_model.py                 # Standalone script to retrain the face model
├── attendance_camera.py           # Utility camera helper
├── wipe_db.py                     # Wipes all data (students, model, attendance)
├── .env                           # Secrets: SENDER_EMAIL, APP_PASSWORD, ADMIN_EMAIL
├── .env.example                   # Template for .env
├── haarcascade_frontalface_default.xml  # Pre-trained face detector
├── students.pkl                   # Database of registered students + face data
├── model.pkl                      # Trained KNN classifier for student recognition
├── admin_model.pkl                # Trained KNN classifier for admin face verification
├── attendance.csv                 # Attendance log (name, date, time, email, subject…)
├── static/
│   ├── style.css                  # Global styles
│   └── script.js                  # Shared JS utilities
└── templates/
    ├── login.html                 # Admin login (email → OTP)
    ├── verify.html                # OTP entry page
    ├── change_email.html          # Admin email recovery (face-only verification)
    ├── home.html                  # Dashboard (stats overview)
    ├── register_admin.html        # Admin face registration (first-time setup)
    ├── pre_register_student.html  # Admin OTP + face gate before registering student
    ├── register.html              # Student face capture & registration form
    ├── start_class.html           # Subject/teacher details entry before attendance
    ├── attendance_ui.html         # Live webcam attendance marking with face overlay
    ├── attendance_table.html      # View all attendance records
    └── success.html               # Generic success page
```

---

## How It Works — Full Workflow

### 1. 🔐 First-Time Setup (Admin Registration)

1. Visit `http://127.0.0.1:5000`
2. Log in using the **admin email** configured in `.env` → receive OTP → verify
3. If no admin face is registered yet, you are redirected to **Register Admin Face**
4. The webcam captures **20 frames** of the admin's face
5. A **KNN model** (`admin_model.pkl`) is trained and saved — this is the admin's biometric identity

### 2. 🔑 Admin Login Flow

```
Browser → /login
   └─ Enter admin email
        └─ OTP sent to email (via Gmail SMTP)
             └─ /verify_otp
                  └─ Enter 6-digit OTP (valid 5 min)
                       └─ Session created (valid 7 days)
                            └─ /home (Dashboard)
```

- Email is displayed masked: e.g. `*****roy@gmail.com`
- Only the exact admin email in `.env` is allowed — everyone else is denied

### 3. 🔁 Forgot / Change Admin Email

If the admin email is lost or wrong:

```
/login → "Forgot or Change Admin Email?"
   └─ /change_admin_email
        └─ Step 1: Camera opens → "Verify My Face"
             └─ Admin face matched against admin_model.pkl
                  └─ Step 2: Enter new admin email
                       └─ Saved to .env → redirect to login
```

### 4. 👤 Student Registration Flow

This is protected by dual admin verification (OTP + face) before every registration:

```
/home → Register Student
   └─ /pre_register_student
        └─ Step 1: "Send OTP to Admin Email"
             └─ OTP sent → enter OTP
                  └─ Step 2: Turn on camera → face captured
                       └─ OTP + face verified against admin_model.pkl
                            └─ /register (student form opens)
                                 └─ Enter: Name, Email, Phone
                                      └─ 20 face frames captured via webcam
                                           └─ Student saved to students.pkl
                                                └─ KNN model (model.pkl) retrained
```

### 5. 📷 Attendance Marking Flow

```
/home → Start Class → /attendance (POST)
   └─ Enter: Subject Name, Subject Code, Teacher Name
        └─ /attendance_ui
             └─ Camera opens with live face recognition overlay
                  └─ Names displayed in real-time boxes on screen
                       └─ Click "Give Attendance"
                            └─ Face captured → matched against model.pkl
                                 └─ Attendance written to attendance.csv
                                      └─ Confirmation email sent to student
```

### 6. 📊 Attendance Records

- View all records at `/attendance_table`
- Data stored in `attendance.csv` with columns:
  `Name | Date | Time | Email | Subject | Subject Code | Teacher`

---

## Data Storage

| File | Contents |
|---|---|
| `students.pkl` | List of tuples: `(name, email, phone, [face_arrays], registration_date)` |
| `model.pkl` | KNN model trained on all student faces |
| `admin_model.pkl` | KNN model trained on admin's face |
| `attendance.csv` | One row per attendance record |
| `.env` | `SENDER_EMAIL`, `APP_PASSWORD`, `ADMIN_EMAIL` |

---

## Face Recognition — How It Works

1. **Detection**: OpenCV's Haar Cascade (`haarcascade_frontalface_default.xml`) detects face bounding boxes in each webcam frame
2. **Feature Extraction**: Each detected face is resized to 50×50 pixels → flattened to a 2500-element vector
3. **Classification**: A **K-Nearest Neighbours (KNN)** classifier matches the input vector against all stored student face vectors
4. **Confidence Check**: If the nearest-neighbour distance exceeds 4000, the face is rejected as "Unknown"

---

## Security Model

| Check | Mechanism |
|---|---|
| Admin login | Email OTP (6-digit, 5 min expiry) |
| Persistent session | 7-day server-side session |
| Student registration gate | Admin OTP + Admin Face ID (both required) |
| Admin email recovery | Admin Face ID only (face replaces lost email access) |
| Unknown face rejection | KNN distance threshold (>4000 = rejected) |

---

## Environment Configuration (`.env`)

```env
SENDER_EMAIL="your-gmail@gmail.com"
APP_PASSWORD="your-gmail-app-password"
ADMIN_EMAIL="your-admin-email@gmail.com"
```

> **Note:** `APP_PASSWORD` must be a **Gmail App Password**, not your regular password.  
> Generate it at: Google Account → Security → 2-Step Verification → App Passwords

---

## Running the Application

```bash
# Install dependencies
pip install flask opencv-python scikit-learn numpy python-dotenv

# Start the server
python app.py

# Open in browser
http://127.0.0.1:5000
```

---

## API Endpoints Reference

| Method | Route | Description |
|---|---|---|
| GET/POST | `/login` | Admin login with email |
| GET/POST | `/verify_otp` | OTP verification |
| GET | `/logout` | Clear session |
| GET | `/home` | Dashboard |
| GET/POST | `/attendance` | Start class + set subject details |
| GET | `/attendance_table` | View all records |
| GET | `/register` | Student face registration page |
| GET/POST | `/pre_register_student` | Admin auth gate for registration |
| GET | `/register_admin` | Admin face setup |
| GET | `/change_admin_email` | Admin email recovery page |
| POST | `/api/mark_attendance` | Mark attendance with face |
| POST | `/api/recognize_faces` | Live face recognition overlay |
| POST | `/api/register_frame` | Capture student face frame |
| POST | `/api/register_admin_frame` | Capture admin face frame |
| POST | `/api/verify_admin_action` | Verify admin OTP + face for student gate |
| POST | `/api/change_email/verify_face_only` | Verify admin face for email change |
| POST | `/api/change_email/commit` | Save new admin email |

---

## Resetting Everything

```bash
python wipe_db.py
```

This removes `students.pkl`, `model.pkl`, `admin_model.pkl`, and `attendance.csv`.  
The system returns to first-run state — admin face registration will be required again.

---

*Built with Flask · OpenCV · scikit-learn · WebRTC*
