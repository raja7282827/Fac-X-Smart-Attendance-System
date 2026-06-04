import os

def rm(f):
    if os.path.exists(f):
        os.remove(f)
        
rm("students.pkl")
rm("model.pkl")
rm("attendance.csv")
rm("admin_model.pkl")
print("Successfully wiped database!")
