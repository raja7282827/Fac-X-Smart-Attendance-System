import cv2
import pickle
import csv
import datetime
import os
from email_sender import send_email

import sys

if not os.path.exists("haarcascade_frontalface_default.xml"):
    print("Error: haarcascade_frontalface_default.xml not found")
    sys.exit(1)
if not os.path.exists("model.pkl") or not os.path.exists("students.pkl"):
    print("Error: Model or students data not found. Please register first.")
    sys.exit(1)

detector = cv2.CascadeClassifier("haarcascade_frontalface_default.xml")
model = pickle.load(open("model.pkl", "rb"))

with open("students.pkl", "rb") as f:
    students = pickle.load(f)

today = str(datetime.date.today())

def already_marked(name):
    if not os.path.exists("attendance.csv"):
        return False

    with open("attendance.csv", "r") as f:
        reader = csv.reader(f)
        for row in reader:
            if row and row[0] == name and row[1] == today:
                return True
    return False

cam = cv2.VideoCapture(0)
if not cam.isOpened():
    print("❌ Camera initialization failed. Is it connected and not in use by another app?")
    sys.exit(1)

print("📷 Camera ON — face ke saamne aao")

while True:
    ret, img = cam.read()
    if not ret:
        print("❌ Camera frame nahi mil raha")
        break

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = detector.detectMultiScale(gray, 1.3, 5)

    for (x, y, w, h) in faces:
        face = gray[y:y+h, x:x+w]
        face = cv2.resize(face, (50, 50)).flatten().reshape(1, -1)

        idx = model.predict(face)[0]
        name, email, _ = students[idx]

        cv2.rectangle(img, (x, y), (x+w, y+h), (0, 255, 0), 2)

        if already_marked(name):
            msg = "Already Attendance Given"
            color = (0, 0, 255)
        else:
            msg = "Attendance Marked"
            color = (0, 255, 0)

            with open("attendance.csv", "a", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([name, today])

            send_email(email, name)

        cv2.putText(
            img,
            f"{name} - {msg}",
            (x, y - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            color,
            2
        )

    cv2.imshow("Attendance Camera (Press Q to Exit)", img)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cam.release()
cv2.destroyAllWindows()
