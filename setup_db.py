# Run this ONCE to create students.db with sample data
import sqlite3
import hashlib
import numpy as np
import pandas as pd

np.random.seed(42)
n = 200


def hash_pw(p):
    return hashlib.sha256(p.encode()).hexdigest()


# ---------- sample student data (random, for demo) ----------
df = pd.DataFrame({
    "roll_no": [f"S{i:03d}" for i in range(1, n + 1)],
    "name": [f"Student {i}" for i in range(1, n + 1)],
    "attendance": np.random.normal(75, 12, n).clip(30, 100).round(1),
    "cgpa": np.random.normal(7.3, 1.1, n).clip(3, 10).round(2),
    "study_hours": np.random.normal(3, 1.2, n).clip(0, 8).round(1),
    "stress": np.random.randint(1, 11, n),
    "social_support": np.random.randint(1, 11, n),
})

# dropout depends on these factors (+ some noise), top 20% become dropouts
score = (-0.06 * (df["attendance"] - 75)
         - 0.7 * (df["cgpa"] - 7.3)
         - 0.3 * (df["study_hours"] - 3)
         + 0.25 * (df["stress"] - 5)
         - 0.2 * (df["social_support"] - 5)
         + np.random.normal(0, 0.5, n))
df["dropped"] = (score > np.percentile(score, 80)).astype(int)

# ---------- users table ----------
# teacher/admin login + one login per student (username = roll no)
users = [("admin", hash_pw("admin123"), "admin")]
for roll in df["roll_no"]:
    users.append((roll, hash_pw("student123"), "student"))
users_df = pd.DataFrame(users, columns=["username", "password", "role"])

# ---------- save to SQLite ----------
con = sqlite3.connect("students.db")
df.to_sql("students", con, if_exists="replace", index=False)
users_df.to_sql("users", con, if_exists="replace", index=False)
con.close()

print("Database created!")
print("Teacher login : admin / admin123")
print("Student login : S001 / student123  (S001 to S200)")
