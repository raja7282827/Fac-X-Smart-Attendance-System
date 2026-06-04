import cv2, sys, pickle, os

if len(sys.argv) < 3:
    print("Error: arguments missing for capture.")
    sys.exit(1)

name = sys.argv[1]
email = sys.argv[2]

if not os.path.exists("haarcascade_frontalface_default.xml"):
    print("Error: haarcascade is missing.")
    sys.exit(1)

cam = cv2.VideoCapture(0)
if not cam.isOpened():
    print("Error: webcam not found or busy.")
    sys.exit(1)
detector = cv2.CascadeClassifier("haarcascade_frontalface_default.xml")

faces = []

print("📷 Capturing face...")

while len(faces) < 20:
    ret, img = cam.read()
    if not ret:
        print("Camera frame read failed. Closing...")
        break
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    detected = detector.detectMultiScale(gray, 1.3, 5)

    for (x,y,w,h) in detected:
        face = gray[y:y+h, x:x+w]
        face = cv2.resize(face, (50,50))
        faces.append(face)

        cv2.rectangle(img,(x,y),(x+w,y+h),(0,255,0),2)
        cv2.putText(img,name,(x,y-10),
                    cv2.FONT_HERSHEY_SIMPLEX,0.8,(0,255,0),2)

    cv2.imshow("Register Face", img)
    if cv2.waitKey(1) == 27:
        break

cam.release()
cv2.destroyAllWindows()

data = []
if os.path.exists("students.pkl"):
    with open("students.pkl","rb") as f:
        try:
            data = pickle.load(f)
        except:
            data = []

data.append((name, email, faces))

with open("students.pkl","wb") as f:
    pickle.dump(data,f)

print(" Student data saved")
