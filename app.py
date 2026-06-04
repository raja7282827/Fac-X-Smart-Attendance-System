from flask import Flask, render_template, request, session, redirect, url_for, jsonify
import csv
import os
import random
import time
from datetime import timedelta, date
from email_sender import send_email, send_otp
import functools
import pickle
import numpy as np
import base64
import cv2
from sklearn.neighbors import KNeighborsClassifier

app = Flask(__name__)
app.secret_key = "super_secret_key_for_face_x"
app.permanent_session_lifetime = timedelta(days=7)

def get_admin_email():
    """Read ADMIN_EMAIL dynamically from .env file, falling back to environ then default."""
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r") as f:
            for line in f:
                line = line.strip()
                if line.startswith("ADMIN_EMAIL="):
                    val = line.split("=", 1)[1].strip().strip('"').strip("'")
                    if val:
                        return val
    return os.environ.get("ADMIN_EMAIL", "admin@example.com")

def set_admin_email(new_email):
    """Write the new ADMIN_EMAIL into the .env file, creating or updating the line."""
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    lines = []
    found = False
    if os.path.exists(env_path):
        with open(env_path, "r") as f:
            lines = f.readlines()
    new_lines = []
    for line in lines:
        if line.strip().startswith("ADMIN_EMAIL="):
            new_lines.append(f'ADMIN_EMAIL="{new_email}"\n')
            found = True
        else:
            new_lines.append(line)
    if not found:
        new_lines.append(f'ADMIN_EMAIL="{new_email}"\n')
    with open(env_path, "w") as f:
        f.writelines(new_lines)

# Runtime cache so we don't read the file on every request
ADMIN_EMAIL = get_admin_email()

otp_store = {}
registration_buffer = {}

# Ensure required files exist gracefully
haarcascade_path = "haarcascade_frontalface_default.xml"
if not os.path.exists(haarcascade_path):
    print("WARNING: haarcascade file missing. Face detection will fail.")
detector = cv2.CascadeClassifier(haarcascade_path)

def login_required(f):
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_email' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def mask_email(email):
    """Mask email like *****roy@domain.com — show last 3 chars of local part."""
    if not email or '@' not in email:
        return email
    local, domain = email.split('@', 1)
    if len(local) <= 3:
        masked_local = '*' * len(local)
    else:
        visible = local[-3:]
        masked_local = '*' * (len(local) - 3) + visible
    return masked_local + '@' + domain

def decode_base64_image(base64_string):
    if "," in base64_string:
        base64_string = base64_string.split(",", 1)[1]
    nparr = np.frombuffer(base64.b64decode(base64_string), np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    return img

@app.route("/login", methods=["GET", "POST"])
def login():
    global ADMIN_EMAIL
    ADMIN_EMAIL = get_admin_email()  # Always read fresh from .env
    if request.method == "POST":
        email = request.form["email"]
        if email != ADMIN_EMAIL:
            return render_template("login.html", error="Access Denied: Only authorized administrators may log into the Kiosk.")
            
        otp = str(random.randint(100000, 999999))
        otp_store[email] = {"otp": otp, "expires": time.time() + 300} # 5 min
        
        print(f"\n[*] OTP Generated for {email}: {otp}\n")
        email_error = None
        try:
            send_otp(email, otp)
        except Exception as e:
            email_error = str(e)
            print(f"Exception details: {e}")
            print("WARNING: Email could not be sent (SMTP error), but OTP was printed above for local testing.")
        
        masked = mask_email(email)
        return redirect(url_for("verify_otp", email=email, masked=masked))
    return render_template("login.html")

@app.route("/verify_otp", methods=["GET", "POST"])
def verify_otp():
    email = request.args.get("email")
    masked = request.args.get("masked") or mask_email(email) if email else email
    if not email:
        return redirect(url_for("login"))
        
    if request.method == "POST":
        user_otp = request.form["otp"]
        record = otp_store.get(email)
        
        if record and record["otp"] == user_otp and time.time() < float(record["expires"]):
            session.permanent = True
            session["user_email"] = email
            # check if they are in students database
            is_new = True
            if os.path.exists("students.pkl"):
                with open("students.pkl", "rb") as f:
                    students = pickle.load(f)
                    for student in students:
                        if student[1] == email:
                            session["user_name"] = student[0]
                            is_new = False
                            break
            # If new, maybe they need to register face later
            if is_new:
                session["user_name"] = email.split('@')[0]
                
            return redirect(url_for("home"))
        else:
            return render_template("verify.html", email=email, masked=masked, error="Invalid or expired OTP")
            
    return render_template("verify.html", email=email, masked=masked)
    
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def home():
    if not os.path.exists("admin_model.pkl"):
        return redirect(url_for("register_admin"))

    total_students = 0
    present_today = 0
    
    if os.path.exists("students.pkl"):
        try:
            with open("students.pkl", "rb") as f:
                students = pickle.load(f)
                total_students = len(students)
        except:
            pass

    today = str(date.today())
    marked_today = set()
    
    if os.path.exists("attendance.csv"):
        try:
            with open("attendance.csv", "r", newline="") as f:
                reader = csv.reader(f)
                for row in reader:
                    if len(row) >= 2:
                        record_name = row[0]
                        record_date_str = row[1]
                        
                        if record_date_str == today:
                            marked_today.add(record_name)
        except:
            pass
            
    present_today = len(marked_today)
    
    return render_template("home.html", 
                           name="Institution Admin",
                           total_students=total_students,
                           present_today=present_today)

@app.route("/attendance_table")
@login_required
def attendance_table():
    records = []
    try:
        with open("attendance.csv", "r", newline="") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 2:
                    records.append(row)
    except FileNotFoundError:
        pass
    return render_template("attendance_table.html", records=records)

@app.route("/register")
@login_required
def register():
    if not session.get("admin_unlocked"):
        return redirect(url_for("pre_register_student"))
    return render_template("register.html", email=session.get("user_email"))

@app.route("/pre_register_student", methods=["GET", "POST"])
@login_required
def pre_register_student():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "send_otp":
            current_admin = get_admin_email()
            otp = str(random.randint(100000, 999999))
            otp_store[current_admin] = {"otp": otp, "expires": time.time() + 300}
            # Also keep legacy key for verify_admin_action which uses ADMIN_EMAIL key
            otp_store[ADMIN_EMAIL] = {"otp": otp, "expires": time.time() + 300}
            masked = mask_email(current_admin)
            print(f"[*] ADMIN OTP FOR REGISTRATION: {otp}")
            try:
                send_otp(current_admin, otp)
                return jsonify({"status": "success", "message": f"OTP sent to {masked}", "masked_email": masked})
            except Exception as e:
                error_msg = str(e)
                print(f"[SMTP ERROR] {error_msg}")
                # Still mark OTP valid for local testing, but report error
                return jsonify({"status": "smtp_error", "message": f"SMTP Error: Could not send email. Check SENDER_EMAIL/APP_PASSWORD in .env. OTP printed to console.", "masked_email": masked})
    return render_template("pre_register_student.html")

@app.route("/api/verify_admin_action", methods=["POST"])
@login_required
def api_verify_admin_action():
    data = request.json
    user_otp = data.get("otp")
    img = decode_base64_image(data.get("image"))
    
    record = otp_store.get(ADMIN_EMAIL)
    if not record or record["otp"] != str(user_otp).strip() or time.time() > float(record["expires"]):
        return jsonify({"status": "error", "message": "Invalid or expired OTP"})
        
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = detector.detectMultiScale(gray, 1.3, 5)
    if len(faces) == 0:
        return jsonify({"status": "error", "message": "No face detected"})
        
    (x, y, w, h) = faces[0]
    face = gray[y:y+h, x:x+w]
    face_resized = cv2.resize(face, (50, 50)).flatten().reshape(1, -1)
    
    if not os.path.exists("admin_model.pkl"):
        return jsonify({"status": "error", "message": "Admin model missing!"})
        
    with open("admin_model.pkl", "rb") as f:
        admin_model = pickle.load(f)
        
    distances, _ = admin_model.kneighbors(face_resized, n_neighbors=1)
    if distances[0][0] > 5000:
        return jsonify({"status": "error", "message": "Admin Face not authenticated!"})
        
    session["admin_unlocked"] = True
    return jsonify({"status": "success", "redirect": url_for("register")})

@app.route("/api/register_frame", methods=["POST"])
@login_required
def api_register_frame():
    data = request.json
    name = data.get("name")
    student_email = data.get("email")
    phone = data.get("phone")
    img = decode_base64_image(data.get("image"))
    
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = detector.detectMultiScale(gray, 1.3, 5)
    
    if len(faces) == 0:
        return jsonify({"status": "error", "message": "No face detected"}), 400
        
    (x, y, w, h) = faces[0]
    face = gray[y:y+h, x:x+w]
    face = cv2.resize(face, (50, 50))
    
    if student_email not in registration_buffer:
        registration_buffer[student_email] = {"name": name, "phone": phone, "faces": []}
        
    registration_buffer[student_email]["faces"].append(face)
    
    count = len(registration_buffer[student_email]["faces"])
    if count >= 20:
        students_data = []
        if os.path.exists("students.pkl"):
            with open("students.pkl", "rb") as f:
                try:
                    students_data = pickle.load(f)
                except EOFError:
                    pass
                    
        students_data = [s for s in students_data if s[1] != student_email]
        students_data.append((registration_buffer[student_email]["name"], student_email, registration_buffer[student_email]["phone"], registration_buffer[student_email]["faces"], str(date.today())))
        
        with open("students.pkl", "wb") as f:
            pickle.dump(students_data, f)
            
        X, y_labels = [], []
        for i, s_record in enumerate(students_data):
            for sf in s_record[3]: # faces parameter is index 3
                X.append(sf.flatten())
                y_labels.append(i)
                
        if len(X) >= 3:
            model = KNeighborsClassifier(n_neighbors=3)
            model.fit(X, y_labels)
            with open("model.pkl", "wb") as f:
                pickle.dump(model, f)
                
        registration_buffer.pop(student_email, None)
        session.pop("admin_unlocked", None)
        return jsonify({"status": "complete", "message": "Registered successfully!"})
        
    return jsonify({"status": "progress", "count": count})


@app.route("/api/mark_attendance", methods=["POST"])
@login_required
def api_mark_attendance():
    if not os.path.exists("model.pkl") or not os.path.exists("students.pkl"):
        return jsonify({"status": "error", "message": "Model not trained yet."}), 400

    data = request.json
    img = decode_base64_image(data.get("image"))
    
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = detector.detectMultiScale(gray, 1.3, 5)
    
    if len(faces) == 0:
        return jsonify({"status": "error", "message": "No face found."}), 400
        
    with open("students.pkl", "rb") as f:
        students = pickle.load(f)
    with open("model.pkl", "rb") as f:
        model = pickle.load(f)
        
    today = str(date.today())
    marked_today = []
    if os.path.exists("attendance.csv"):
        with open("attendance.csv", "r", newline="") as f:
            reader = csv.reader(f)
            marked_today = [row[0] for row in reader if len(row) > 1 and row[1] == today]

    for (x, y, w, h) in faces:
        face_crop = gray[y:y+h, x:x+w]
        face_resized = cv2.resize(face_crop, (50, 50)).flatten().reshape(1, -1)

        if face_resized.shape[1] != 2500:
            continue

        # Distance check — skip unknown faces
        try:
            distances, _ = model.kneighbors(face_resized, n_neighbors=1)
            if distances[0][0] > 4000:
                return jsonify({"status": "error", "message": "Face not recognised. Please register first."})
        except Exception:
            pass

        idx = model.predict(face_resized)[0]

        if idx >= len(students):
            return jsonify({"status": "error", "message": "Student record mismatch. Please retrain model."})

        student_record = students[idx]
        name = student_record[0]
        student_email = student_record[1]

        if name in marked_today:
            return jsonify({"status": "success", "message": f"{name} - Already Marked Today!"})

        subject_name = session.get("class_subject_name", "Unknown Subject")
        subject_code = session.get("class_subject_code", "Unknown Code")
        teacher_name = session.get("class_teacher_name", "Unknown Teacher")

        timestamp_str = time.strftime("%H:%M:%S")
        date_str = str(date.today())

        with open("attendance.csv", "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([name, date_str, timestamp_str, student_email, subject_name, subject_code, teacher_name])

        try:
            send_email(student_email, name)
        except Exception as e:
            print(f"Attendance email error: {e}")

        return jsonify({"status": "success", "message": f"Attendance marked for {name}!"})

    return jsonify({"status": "error", "message": "Could not recognise any face."}), 400

@app.route("/attendance", methods=["GET", "POST"])
@login_required
def attendance():
    if request.method == "POST":
        session["class_subject_name"] = request.form.get("subject_name")
        session["class_subject_code"] = request.form.get("subject_code")
        session["class_teacher_name"] = request.form.get("teacher_name")
        return render_template("attendance_ui.html")
    return render_template("start_class.html", email=session.get("user_email"))

@app.route("/register_admin")
@login_required
def register_admin():
    return render_template("register_admin.html", email=session.get("user_email"))

@app.route("/api/register_admin_frame", methods=["POST"])
@login_required
def api_register_admin_frame():
    data = request.json
    img = decode_base64_image(data.get("image"))
    if img is None:
        return jsonify({"status": "error", "message": "Invalid frame"}), 400
        
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = detector.detectMultiScale(gray, 1.3, 5)
    
    if len(faces) == 0:
        return jsonify({"status": "error", "message": "No face detected"}), 400
        
    (x, y, w, h) = faces[0]
    face = gray[y:y+h, x:x+w]
    face = cv2.resize(face, (50, 50))
    
    if "admin" not in registration_buffer:
        registration_buffer["admin"] = {"name": "Admin", "faces": []}
        
    registration_buffer["admin"]["faces"].append(face)
    count = len(registration_buffer["admin"]["faces"])
    
    if count >= 20:
        X = [sf.flatten() for sf in registration_buffer["admin"]["faces"]]
        y_labels = [0] * len(X)
        model = KNeighborsClassifier(n_neighbors=3)
        model.fit(X, y_labels)
        
        with open("admin_model.pkl", "wb") as f:
            pickle.dump(model, f)
            
        registration_buffer.pop("admin", None)
        return jsonify({"status": "complete", "message": "Admin Registered!"})
        
    return jsonify({"status": "progress", "count": count})

@app.route("/api/recognize_faces", methods=["POST"])
@login_required
def api_recognize_faces():
    if not os.path.exists("model.pkl") or not os.path.exists("students.pkl"):
        return jsonify({"faces": []})

    data = request.json
    img = decode_base64_image(data.get("image"))
    if img is None:
        return jsonify({"faces": []})
        
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = detector.detectMultiScale(gray, 1.3, 5)
    
    if len(faces) == 0:
        return jsonify({"faces": []})
        
    with open("students.pkl", "rb") as f:
        students = pickle.load(f)
    with open("model.pkl", "rb") as f:
        model = pickle.load(f)

    result = []
    for (x, y, w, h) in faces:
        face_crop = gray[y:y+h, x:x+w]
        face_resized = cv2.resize(face_crop, (50, 50)).flatten().reshape(1, -1)
        
        if face_resized.shape[1] != 2500:
            continue

        try:
            distances, indices = model.kneighbors(face_resized, n_neighbors=1)
            # Threshold distance logic for 'Unknown person'
            if distances[0][0] > 4000:
                name = "Unknown person"
            else:
                idx = model.predict(face_resized)[0]
                name = students[idx][0]
        except:
            name = "Unknown person"
            
        result.append({
            "box": [int(x), int(y), int(w), int(h)],
            "name": name
        })
        
    return jsonify({"faces": result})

# ─────────────────────────────────────────────
# Forgot / Change Admin Email Flow
# ─────────────────────────────────────────────

@app.route("/change_admin_email")
def change_admin_email():
    return render_template("change_email.html")

@app.route("/api/change_email/initiate", methods=["POST"])
def api_change_email_initiate():
    """Send OTP to the current admin email and return the masked email."""
    current_email = get_admin_email()
    otp = str(random.randint(100000, 999999))
    otp_store["__change_email__"] = {
        "otp": otp,
        "expires": time.time() + 300
    }
    # masked: first 5 chars + *** + domain
    visible = current_email[:5]
    at_idx = current_email.find("@")
    domain = current_email[at_idx:] if at_idx != -1 else ""
    masked = visible + "***" + domain

    try:
        send_otp(current_email, otp)
    except Exception as e:
        print(f"[change_email] OTP send failed: {e}")
        print(f"[change_email] OTP for testing: {otp}")

    return jsonify({"status": "success", "masked_email": masked})

@app.route("/api/change_email/verify", methods=["POST"])
def api_change_email_verify():
    """Verify OTP and admin face; store temp authorisation in session."""
    data = request.json
    user_otp = str(data.get("otp", "")).strip()
    image_b64 = data.get("image", "")

    record = otp_store.get("__change_email__")
    if not record or record["otp"] != user_otp or time.time() > float(record["expires"]):
        return jsonify({"status": "error", "message": "Invalid or expired OTP"})

    if not os.path.exists("admin_model.pkl"):
        return jsonify({"status": "error", "message": "Admin face model not found. Cannot verify identity."})

    img = decode_base64_image(image_b64)
    if img is None:
        return jsonify({"status": "error", "message": "Invalid image"})

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = detector.detectMultiScale(gray, 1.3, 5)
    if len(faces) == 0:
        return jsonify({"status": "error", "message": "No face detected. Please look at the camera."})

    (x, y, w, h) = faces[0]
    face = gray[y:y+h, x:x+w]
    face_resized = cv2.resize(face, (50, 50)).flatten().reshape(1, -1)

    with open("admin_model.pkl", "rb") as f:
        admin_model = pickle.load(f)

    distances, _ = admin_model.kneighbors(face_resized, n_neighbors=1)
    if distances[0][0] > 5000:
        return jsonify({"status": "error", "message": "Face not recognised as Admin. Access denied."})

    # Mark as authorised for next step
    session["__change_email_auth__"] = True
    otp_store.pop("__change_email__", None)
    return jsonify({"status": "success"})

@app.route("/api/change_email/verify_face_only", methods=["POST"])
def api_change_email_verify_face_only():
    """Verify admin face only (no OTP) — used when current email is unreachable."""
    data = request.json
    image_b64 = data.get("image", "")

    if not os.path.exists("admin_model.pkl"):
        # No face model at all → allow direct change (system uninitialized)
        session["__change_email_auth__"] = True
        return jsonify({"status": "success"})

    img = decode_base64_image(image_b64)
    if img is None:
        return jsonify({"status": "error", "message": "Invalid image"})

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = detector.detectMultiScale(gray, 1.3, 5)
    if len(faces) == 0:
        return jsonify({"status": "error", "message": "No face detected. Please look at the camera."})

    (x, y, w, h) = faces[0]
    face = gray[y:y+h, x:x+w]
    face_resized = cv2.resize(face, (50, 50)).flatten().reshape(1, -1)

    with open("admin_model.pkl", "rb") as f:
        admin_model = pickle.load(f)

    distances, _ = admin_model.kneighbors(face_resized, n_neighbors=1)
    if distances[0][0] > 5000:
        return jsonify({"status": "error", "message": "Face not recognised as Admin. Access denied."})

    session["__change_email_auth__"] = True
    return jsonify({"status": "success"})

@app.route("/api/change_email/commit", methods=["POST"])
def api_change_email_commit():
    """Save the new admin email after successful OTP + face verification."""
    if not session.get("__change_email_auth__"):
        return jsonify({"status": "error", "message": "Not authorised. Please complete OTP and face verification first."})

    data = request.json
    new_email = data.get("new_email", "").strip()
    if not new_email or "@" not in new_email:
        return jsonify({"status": "error", "message": "Please enter a valid email address."})

    global ADMIN_EMAIL
    set_admin_email(new_email)
    ADMIN_EMAIL = new_email

    session.pop("__change_email_auth__", None)
    return jsonify({"status": "success", "message": f"Admin email updated to {new_email}. You may now login."})

if __name__ == "__main__":
    app.run(debug=True, port=5000)
