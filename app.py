import sqlite3
import hashlib
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import cross_val_predict

st.set_page_config(page_title="Student Performance Dashboard", layout="wide")

FEATURES = ["attendance", "cgpa", "study_hours", "stress", "social_support"]


# ---------------- helper functions ----------------
def run_query(sql, params=()):
    con = sqlite3.connect("students.db")
    df = pd.read_sql(sql, con, params=params)
    con.close()
    return df


def run_update(sql, params=()):
    con = sqlite3.connect("students.db")
    con.execute(sql, params)
    con.commit()
    con.close()


def hash_pw(p):
    return hashlib.sha256(p.encode()).hexdigest()


def get_risk_data():
    """Train model and give every student a dropout risk %"""
    df = run_query("SELECT * FROM students")
    X = df[FEATURES]
    y = df["dropped"]

    model = RandomForestClassifier(n_estimators=100, random_state=42)

    # cross validation -> each student is predicted by a model that did not see him/her
    probs = cross_val_predict(model, X, y, cv=5, method="predict_proba")[:, 1]
    accuracy = ((probs > 0.5).astype(int) == y).mean()

    model.fit(X, y)
    importance = pd.Series(model.feature_importances_, index=FEATURES).sort_values()

    df["risk_score"] = (probs * 100).round(1)
    df["risk_level"] = pd.cut(df["risk_score"], [-1, 30, 60, 100],
                              labels=["Low", "Moderate", "High"])
    return df, accuracy, importance


# ---------------- login page ----------------
def login_page():
    st.title("Student Performance Analytics & Early Warning System")
    st.subheader("Login")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")

    if st.button("Login"):
        user = run_query("SELECT * FROM users WHERE username=? AND password=?",
                         (username, hash_pw(password)))
        if len(user) == 1:
            st.session_state.role = user.loc[0, "role"]
            st.session_state.username = username
            st.rerun()
        else:
            st.error("Wrong username or password")


# ---------------- teacher (admin) pages ----------------
def overview_page():
    st.header("Overview")
    df = run_query("SELECT * FROM students")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Students", len(df))
    c2.metric("Dropped", int(df["dropped"].sum()))
    c3.metric("Avg CGPA", round(df["cgpa"].mean(), 2))
    c4.metric("Avg Attendance", f"{df['attendance'].mean():.1f}%")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("CGPA Distribution")
        fig, ax = plt.subplots()
        ax.hist(df["cgpa"], bins=8, color="steelblue", edgecolor="white")
        ax.set_xlabel("CGPA")
        ax.set_ylabel("Number of students")
        st.pyplot(fig)

    with col2:
        st.subheader("Dropout vs Non-Dropout")
        counts = df["dropped"].value_counts().sort_index()
        fig, ax = plt.subplots()
        ax.pie(counts, labels=["Non-Dropout", "Dropout"], autopct="%1.0f%%",
               colors=["#2a9d8f", "#e76f51"])
        st.pyplot(fig)

    st.subheader("Attendance vs CGPA")
    fig, ax = plt.subplots()
    colors = df["dropped"].map({0: "steelblue", 1: "red"})
    ax.scatter(df["attendance"], df["cgpa"], c=colors, alpha=0.6)
    ax.set_xlabel("Attendance %")
    ax.set_ylabel("CGPA")
    st.pyplot(fig)
    st.caption("Red dots = dropped students")


def risk_page():
    st.header("Early Warning System")
    df, accuracy, importance = get_risk_data()

    st.write(f"Model: Random Forest | Accuracy (5-fold cross validation): **{accuracy * 100:.1f}%**")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Risk Levels")
        counts = df["risk_level"].value_counts().reindex(["Low", "Moderate", "High"])
        fig, ax = plt.subplots()
        ax.bar(counts.index, counts.values, color=["green", "orange", "red"])
        ax.set_ylabel("Number of students")
        st.pyplot(fig)

    with col2:
        st.subheader("Factors Affecting Dropout")
        fig, ax = plt.subplots()
        ax.barh(importance.index, importance.values, color="steelblue")
        ax.set_xlabel("Importance")
        st.pyplot(fig)

    st.subheader("At-Risk Students")
    level = st.selectbox("Show risk level", ["High", "Moderate", "Low"])
    table = df[df["risk_level"] == level]
    table = table[["roll_no", "name", "attendance", "cgpa", "stress", "risk_score"]]
    st.dataframe(table.sort_values("risk_score", ascending=False), use_container_width=True)


def manage_page():
    st.header("Manage Students")
    df = run_query("SELECT * FROM students")

    st.subheader("Add New Student")
    roll = st.text_input("Roll No (example: S201)")
    name = st.text_input("Name")
    attendance = st.number_input("Attendance %", 0.0, 100.0, 75.0)
    cgpa = st.number_input("CGPA", 0.0, 10.0, 7.0)
    hours = st.number_input("Study hours per day", 0.0, 12.0, 3.0)
    stress = st.slider("Stress level", 1, 10, 5)
    support = st.slider("Social support", 1, 10, 5)

    if st.button("Add Student"):
        if roll == "" or name == "":
            st.error("Roll No and Name are required")
        elif roll in df["roll_no"].values:
            st.error("This roll no already exists")
        else:
            run_update("INSERT INTO students VALUES (?,?,?,?,?,?,?,?)",
                       (roll, name, attendance, cgpa, hours, stress, support, 0))
            run_update("INSERT INTO users VALUES (?,?,?)",
                       (roll, hash_pw("student123"), "student"))
            st.success("Student added. Login: " + roll + " / student123")

    st.subheader("Update Attendance and CGPA")
    sel = st.selectbox("Select student", df["roll_no"])
    new_att = st.number_input("New attendance %", 0.0, 100.0, 75.0, key="new_att")
    new_cgpa = st.number_input("New CGPA", 0.0, 10.0, 7.0, key="new_cgpa")
    if st.button("Update"):
        run_update("UPDATE students SET attendance=?, cgpa=? WHERE roll_no=?",
                   (new_att, new_cgpa, sel))
        st.success("Updated")

    st.subheader("All Students")
    st.dataframe(run_query("SELECT * FROM students"), use_container_width=True)


# ---------------- student page ----------------
def student_page():
    roll = st.session_state.username
    all_df = run_query("SELECT * FROM students")
    me = all_df[all_df["roll_no"] == roll].iloc[0]

    st.header(f"Welcome, {me['name']}")

    c1, c2, c3 = st.columns(3)
    c1.metric("Attendance", f"{me['attendance']}%")
    c2.metric("CGPA", me["cgpa"])
    c3.metric("Study Hours/day", me["study_hours"])

    st.subheader("You vs Class Average")
    fig, ax = plt.subplots()
    labels = ["Attendance", "CGPA x10"]
    mine = [me["attendance"], me["cgpa"] * 10]
    avg = [all_df["attendance"].mean(), all_df["cgpa"].mean() * 10]
    x = [0, 1]
    ax.bar([i - 0.2 for i in x], mine, width=0.4, label="You", color="steelblue")
    ax.bar([i + 0.2 for i in x], avg, width=0.4, label="Class average", color="gray")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.legend()
    st.pyplot(fig)

    st.subheader("Tips for You")
    if me["attendance"] < 75:
        st.warning("Your attendance is below 75%. Try to attend more classes.")
    if me["cgpa"] < 6:
        st.warning("Your CGPA is low. Meet your teacher for academic help.")
    if me["study_hours"] < 2:
        st.info("Try to study at least 2-3 hours daily.")
    if me["stress"] > 7:
        st.info("You seem stressed. Talk to a counselor or a friend.")
    if me["attendance"] >= 75 and me["cgpa"] >= 6:
        st.success("You are doing well. Keep it up!")


# ---------------- main ----------------
if "role" not in st.session_state:
    login_page()
    st.stop()

st.sidebar.write(f"Logged in as: **{st.session_state.username}** ({st.session_state.role})")
if st.sidebar.button("Logout"):
    st.session_state.clear()
    st.rerun()

if st.session_state.role == "admin":
    page = st.sidebar.radio("Menu", ["Overview", "Early Warning", "Manage Students"])
    if page == "Overview":
        overview_page()
    elif page == "Early Warning":
        risk_page()
    else:
        manage_page()
else:
    student_page()
