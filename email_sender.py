import smtplib
from email.message import EmailMessage
import os
from dotenv import load_dotenv

load_dotenv()

SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "")
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")

def send_email(to_email, name):
    msg = EmailMessage()
    msg["Subject"] = "Attendance Confirmation"
    msg["From"] = SENDER_EMAIL
    msg["To"] = to_email
    msg.set_content(f"Hello {name},\n\n Your attendance has been marked.")

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(SENDER_EMAIL, APP_PASSWORD)
        server.send_message(msg)

def send_otp(to_email, otp):
    msg = EmailMessage()
    msg["Subject"] = "Your Login OTP"
    msg["From"] = SENDER_EMAIL
    msg["To"] = to_email
    msg.set_content(f"Your login OTP is {otp}. It will expire in 5 minutes.")

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(SENDER_EMAIL, APP_PASSWORD)
        server.send_message(msg)
