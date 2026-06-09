from dotenv import load_dotenv
load_dotenv()
import streamlit as st
import sqlite3
import re
from datetime import date, datetime
from groq import Groq
import os

st.set_page_config(
    page_title="MIRA – Health Prediction",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
  html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
  .main-header {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
    padding: 2rem; border-radius: 12px; margin-bottom: 2rem; text-align: center;
  }
  .main-header h1 { color: #e94560; font-size: 2.5rem; margin: 0; }
  .main-header p  { color: #a8b2d8; margin: 0.5rem 0 0 0; font-size: 1rem; }
  .card {
    background: #ffffff; border: 1px solid #e2e8f0;
    border-radius: 10px; padding: 1.5rem; margin-bottom: 1rem;
    box-shadow: 0 2px 8px rgba(0,0,0,0.06);
  }
  .badge-risk-high   { background:#fee2e2; color:#dc2626; padding:3px 10px; border-radius:20px; font-size:0.78rem; font-weight:600; }
  .badge-risk-medium { background:#fef3c7; color:#d97706; padding:3px 10px; border-radius:20px; font-size:0.78rem; font-weight:600; }
  .badge-risk-low    { background:#d1fae5; color:#059669; padding:3px 10px; border-radius:20px; font-size:0.78rem; font-weight:600; }
  .stButton>button { border-radius:8px; font-weight:500; }
  div[data-testid="metric-container"] {
    background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:1rem;
  }
</style>
""", unsafe_allow_html=True)

DB_PATH = "health_records.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS patients (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name   TEXT    NOT NULL,
                dob         TEXT    NOT NULL,
                email       TEXT    NOT NULL UNIQUE,
                glucose     REAL    NOT NULL,
                haemoglobin REAL    NOT NULL,
                cholesterol REAL    NOT NULL,
                remarks     TEXT    DEFAULT '',
                created_at  TEXT    DEFAULT (datetime('now'))
            )
        """)
        conn.commit()

init_db()

def get_ai_remarks(name, dob, glucose, haemoglobin, cholesterol):
    api_key = os.environ.get("GROQ_API_KEY", "")
    age = (date.today() - datetime.strptime(dob, "%Y-%m-%d").date()).days // 365

    prompt = f"""You are a clinical decision-support AI. A patient has the following blood test results:
- Name: {name}
- Age: {age} years
- Fasting Glucose: {glucose} mg/dL
- Haemoglobin: {haemoglobin} g/dL
- Total Cholesterol: {cholesterol} mg/dL

Based on standard medical reference ranges, provide a concise health assessment (3-4 sentences):
1. Identify any values that are high, low, or normal.
2. Mention possible health conditions or risks.
3. Give a brief recommendation.

Write in continuous prose. End with overall risk level: LOW / MEDIUM / HIGH."""

    try:
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"AI prediction error: {str(e)}"

def is_valid_email(email):
    return bool(re.match(r'^[\w\.\+\-]+@[\w\-]+\.[a-zA-Z]{2,}$', email))

def is_valid_dob(dob):
    if not dob:
        return False
    return dob < date.today()

def create_patient(full_name, dob, email, glucose, haemoglobin, cholesterol, remarks):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO patients (full_name,dob,email,glucose,haemoglobin,cholesterol,remarks) VALUES (?,?,?,?,?,?,?)",
            (full_name, str(dob), email, glucose, haemoglobin, cholesterol, remarks)
        )
        conn.commit()

def read_patients(search=""):
    with get_conn() as conn:
        if search:
            rows = conn.execute(
                "SELECT * FROM patients WHERE full_name LIKE ? OR email LIKE ? ORDER BY created_at DESC",
                (f"%{search}%", f"%{search}%")
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM patients ORDER BY created_at DESC").fetchall()
    return rows

def read_patient_by_id(pid):
    with get_conn() as conn:
        return conn.execute("SELECT * FROM patients WHERE id=?", (pid,)).fetchone()

def update_patient(pid, full_name, dob, email, glucose, haemoglobin, cholesterol, remarks):
    with get_conn() as conn:
        conn.execute(
            "UPDATE patients SET full_name=?,dob=?,email=?,glucose=?,haemoglobin=?,cholesterol=?,remarks=? WHERE id=?",
            (full_name, str(dob), email, glucose, haemoglobin, cholesterol, remarks, pid)
        )
        conn.commit()

def delete_patient(pid):
    with get_conn() as conn:
        conn.execute("DELETE FROM patients WHERE id=?", (pid,))
        conn.commit()

def email_exists(email, exclude_id=None):
    with get_conn() as conn:
        if exclude_id:
            row = conn.execute("SELECT id FROM patients WHERE email=? AND id!=?", (email, exclude_id)).fetchone()
        else:
            row = conn.execute("SELECT id FROM patients WHERE email=?", (email,)).fetchone()
    return row is not None

st.markdown("""
<div class="main-header">
  <h1>🏥 MIRA Health Prediction</h1>
  <p>Medical Intelligence Robotic Automation – Patient Blood Test Analysis</p>
</div>
""", unsafe_allow_html=True)

menu = st.sidebar.selectbox("📋 Navigation", ["📊 Dashboard", "➕ Add Patient", "✏️ Edit / Delete"])
st.sidebar.markdown("---")
st.sidebar.markdown("**MIRA v1.0** | AI-Powered Health Insights")

if menu == "📊 Dashboard":
    st.subheader("Patient Records")
    search = st.text_input("🔍 Search by name or email", placeholder="Type to filter…")
    patients = read_patients(search)
    total = len(patients)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Patients", total)
    if total:
        col2.metric("Avg Glucose",     f"{sum(p['glucose']     for p in patients)/total:.1f} mg/dL")
        col3.metric("Avg Haemoglobin", f"{sum(p['haemoglobin'] for p in patients)/total:.1f} g/dL")
        col4.metric("Avg Cholesterol", f"{sum(p['cholesterol'] for p in patients)/total:.1f} mg/dL")
    st.markdown("---")
    if not patients:
        st.info("No patient records found. Use ➕ Add Patient to get started.")
    else:
        for p in patients:
            with st.expander(f"🧑 {p['full_name']}  |  {p['email']}  |  Added: {p['created_at'][:10]}"):
                c1, c2, c3 = st.columns(3)
                c1.write(f"**DOB:** {p['dob']}")
                c2.write(f"**Glucose:** {p['glucose']} mg/dL")
                c3.write(f"**Haemoglobin:** {p['haemoglobin']} g/dL")
                c1.write(f"**Cholesterol:** {p['cholesterol']} mg/dL")
                remarks = p['remarks'] or "No AI remarks yet."
                risk = "medium"
                if "HIGH" in remarks.upper():
                    risk = "high"
                elif "LOW" in remarks.upper():
                    risk = "low"
                risk_badge = {
                    "high":   '<span class="badge-risk-high">⚠️ HIGH RISK</span>',
                    "medium": '<span class="badge-risk-medium">🟡 MEDIUM RISK</span>',
                    "low":    '<span class="badge-risk-low">✅ LOW RISK</span>',
                }[risk]
                st.markdown(f"**AI Health Assessment:** {risk_badge}", unsafe_allow_html=True)
                st.markdown(f"<div class='card'>{remarks}</div>", unsafe_allow_html=True)

elif menu == "➕ Add Patient":
    st.subheader("Add New Patient Record")
    with st.form("add_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        full_name = c1.text_input("Full Name *")
        email     = c2.text_input("Email Address *")
        dob       = c1.date_input("Date of Birth *", min_value=date(1900,1,1), max_value=date.today())
        st.markdown("**Blood Test Results**")
        b1, b2, b3 = st.columns(3)
        glucose     = b1.number_input("Glucose (mg/dL) *",     min_value=0.0, max_value=1000.0, step=0.1, format="%.1f")
        haemoglobin = b2.number_input("Haemoglobin (g/dL) *",  min_value=0.0, max_value=25.0,   step=0.1, format="%.1f")
        cholesterol = b3.number_input("Cholesterol (mg/dL) *", min_value=0.0, max_value=1000.0, step=0.1, format="%.1f")
        submitted = st.form_submit_button("🤖 Save & Generate AI Prediction", use_container_width=True)
    if submitted:
        errors = []
        if not full_name.strip():
            errors.append("Full Name is required.")
        if not is_valid_email(email):
            errors.append("Enter a valid email address.")
        if not is_valid_dob(dob):
            errors.append("Date of Birth cannot be today or a future date.")
        if glucose <= 0:
            errors.append("Glucose must be a positive number.")
        if haemoglobin <= 0:
            errors.append("Haemoglobin must be a positive number.")
        if cholesterol <= 0:
            errors.append("Cholesterol must be a positive number.")
        if email_exists(email):
            errors.append("A patient with this email already exists.")
        if errors:
            for e in errors:
                st.error(e)
        else:
            with st.spinner("🤖 Generating AI health prediction…"):
                remarks = get_ai_remarks(full_name, str(dob), glucose, haemoglobin, cholesterol)
            create_patient(full_name.strip(), dob, email.strip(), glucose, haemoglobin, cholesterol, remarks)
            st.success(f"✅ Patient **{full_name}** added successfully!")
            st.info(f"**AI Remarks:** {remarks}")

elif menu == "✏️ Edit / Delete":
    st.subheader("Edit or Delete Patient Record")
    patients = read_patients()
    if not patients:
        st.info("No records available.")
    else:
        options = {f"{p['full_name']} ({p['email']})": p['id'] for p in patients}
        selected = st.selectbox("Select Patient", list(options.keys()))
        pid = options[selected]
        p = read_patient_by_id(pid)
        tab_edit, tab_delete = st.tabs(["✏️ Edit", "🗑️ Delete"])

        with tab_edit:
            with st.form("edit_form"):
                c1, c2 = st.columns(2)
                full_name = c1.text_input("Full Name *",     value=p['full_name'])
                email     = c2.text_input("Email Address *", value=p['email'])
                dob       = c1.date_input("Date of Birth *",
                                          value=datetime.strptime(p['dob'], "%Y-%m-%d").date(),
                                          min_value=date(1900,1,1), max_value=date.today())
                st.markdown("**Blood Test Results**")
                b1, b2, b3 = st.columns(3)
                glucose     = b1.number_input("Glucose (mg/dL) *",     value=float(p['glucose']),     min_value=0.0, max_value=1000.0, step=0.1, format="%.1f")
                haemoglobin = b2.number_input("Haemoglobin (g/dL) *",  value=float(p['haemoglobin']), min_value=0.0, max_value=25.0,   step=0.1, format="%.1f")
                cholesterol = b3.number_input("Cholesterol (mg/dL) *", value=float(p['cholesterol']), min_value=0.0, max_value=1000.0, step=0.1, format="%.1f")
                regen = st.checkbox("♻️ Regenerate AI Remarks", value=False)
                submitted_edit = st.form_submit_button("💾 Update Record", use_container_width=True)
            if submitted_edit:
                errors = []
                if not full_name.strip():
                    errors.append("Full Name is required.")
                if not is_valid_email(email):
                    errors.append("Enter a valid email address.")
                if not is_valid_dob(dob):
                    errors.append("Date of Birth cannot be today or a future date.")
                if glucose <= 0:
                    errors.append("Glucose must be a positive number.")
                if haemoglobin <= 0:
                    errors.append("Haemoglobin must be a positive number.")
                if cholesterol <= 0:
                    errors.append("Cholesterol must be a positive number.")
                if email_exists(email, exclude_id=pid):
                    errors.append("Another patient with this email already exists.")
                if errors:
                    for e in errors:
                        st.error(e)
                else:
                    remarks = p['remarks']
                    if regen:
                        with st.spinner("🤖 Regenerating AI prediction…"):
                            remarks = get_ai_remarks(full_name, str(dob), glucose, haemoglobin, cholesterol)
                    update_patient(pid, full_name.strip(), dob, email.strip(), glucose, haemoglobin, cholesterol, remarks)
                    st.success(f"✅ Record updated for **{full_name}**!")
                    if regen:
                        st.info(f"**New AI Remarks:** {remarks}")

        with tab_delete:
            st.warning(f"⚠️ You are about to permanently delete **{p['full_name']}**'s record. This cannot be undone.")
            confirm = st.text_input("Type DELETE to confirm")
            if st.button("🗑️ Delete Record", type="primary"):
                if confirm == "DELETE":
                    delete_patient(pid)
                    st.success("Record deleted. Please navigate to another page.")
                else:
                    st.error("Type DELETE (all caps) to confirm deletion.")