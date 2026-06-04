import os
import smtplib
from dotenv import load_dotenv

load_dotenv()
email = os.environ.get('SENDER_EMAIL')
pw = os.environ.get('APP_PASSWORD')

try:
    print("Testing port 587...")
    server = smtplib.SMTP("smtp.gmail.com", 587, timeout=10)
    server.set_debuglevel(1)
    server.starttls()
    server.login(email, pw)
    print("Login successful on 587!")
    server.quit()
except Exception as e:
    print(f"ERROR on 587: {e}")
