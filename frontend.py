import streamlit as st
import requests
import pandas as pd

API_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="Unbound Gateway", page_icon="🛡️", layout="wide")

# --- IMPROVED CSS FOR HIGH CONTRAST ---
st.markdown("""
<style>
    /* Style the Metric Boxes (Credits, Role, etc.) */
    div[data-testid="stMetric"] {
        background-color: #1E1E1E; /* Dark Background */
        border: 1px solid #444;
        border-radius: 10px;
        padding: 15px;
        color: white;
    }
    
    /* Force text colors inside the metrics to be white */
    div[data-testid="stMetric"] label {
        color: #d1d1d1 !important; /* Light Grey for Title */
    }
    div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
        color: #ffffff !important; /* Pure White for Value */
    }

    /* Style Buttons */
    .stButton>button {
        width: 100%;
        border-radius: 8px;
        font-weight: bold;
    }
    
    /* Make Admin Containers stand out */
    div[data-testid="stVerticalBlock"] > div[style*="flex-direction: column;"] > div[data-testid="stVerticalBlock"] {
        border: 1px solid #ddd;
        border-radius: 10px;
        padding: 10px;
    }
</style>
""", unsafe_allow_html=True)

# --- SIDEBAR LOGIN ---
with st.sidebar:
    st.title("🔐 Login")
    api_key = st.text_input("Enter API Key", type="password")
    
    if not api_key:
        st.info("Please enter your key.")
        st.stop()

    headers = {"x-api-key": api_key}
    try:
        res = requests.get(f"{API_URL}/users/me", headers=headers)
        if res.status_code == 200:
            user = res.json()
            st.success(f"Logged in as: {user['username']}")
            st.caption(f"Role: {user['role'].upper()}")
        else:
            st.error("Invalid Creds")
            st.stop()
    except:
        st.error("Server Offline")
        st.stop()

# --- MAIN DASHBOARD ---
st.title("🛡️ Unbound Command Gateway")
st.markdown(f"**Welcome, {user['username']}!** System is operational.")

# --- HIGH VISIBILITY METRICS ---
m1, m2, m3, m4 = st.columns(4)
m1.metric("Credits Left", user['credits'])
m2.metric("User Role", user['role'].upper())
m3.metric("System Status", "🟢 Online")
m4.metric("Gateway ID", "G-101")

st.divider()

# --- TABS ---
t_run, t_log, t_admin = st.tabs(["🚀 Execute Command", "📜 Audit Logs", "🔒 Admin Panel"])

# --- 1. EXECUTE ---
with t_run:
    st.subheader("Command Execution Interface")
    c1, c2 = st.columns([3, 1])
    
    with c1:
        cmd = st.text_input("Enter Shell Command", placeholder="e.g. ls -la")
        if st.button("RUN COMMAND", type="primary"):
            if not cmd:
                st.warning("Input required.")
            else:
                with st.spinner("Processing..."):
                    resp = requests.post(f"{API_URL}/execute", json={"command_text": cmd}, headers=headers)
                    if resp.status_code == 200:
                        data = resp.json()
                        if data['status'] == 'executed':
                            st.success(f"✅ Command Accepted")
                            st.code(f"$ {cmd}\n> Executing...\n> Done.", language="bash")
                            st.toast(f"Credits Remaining: {data['new_balance']}")
                        else:
                            st.error(f"🚫 Command Blocked")
                            st.markdown(f"**Violation:** `{data['matched_rule']}`")
                    else:
                        st.error(resp.json().get('detail', 'Error'))

    with c2:
        st.info("ℹ️ **Tip:** 'ls' commands are safe. 'rm' commands are blocked by default rules.")

# --- 2. LOGS ---
with t_log:
    st.subheader("Global Audit Trail")
    if st.button("🔄 Refresh Logs"):
        pass
        
    resp = requests.get(f"{API_URL}/logs", headers=headers)
    if resp.status_code == 200:
        logs = resp.json()
        if logs:
            df = pd.DataFrame(logs)
            st.dataframe(
                df,
                column_config={
                    "username": "User",
                    "command": "Command",
                    "status": "Status",
                    "timestamp": "Time",
                    "action_taken": "Rule Action"
                },
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No logs found.")

# --- 3. ADMIN PANEL ---
with t_admin:
    if user['role'] != 'admin':
        st.error("Restricted Area: Admins Only")
    else:
        st.subheader("Admin Control Center")
        
        # Two Columns: Rules & Users
        ac1, ac2 = st.columns(2)
        
        with ac1:
            st.markdown("### 🛑 Security Rules")
            with st.container():
                pat = st.text_input("Block Pattern (Regex)", placeholder="^rm .*")
                act = st.selectbox("Action", ["AUTO_ACCEPT", "AUTO_REJECT"])
                if st.button("Add Rule"):
                    r = requests.post(f"{API_URL}/rules", json={"pattern": pat, "action": act}, headers=headers)
                    if r.status_code == 200: st.success("Rule Added")
                    else: st.error(r.json().get('detail'))
        
        with ac2:
            st.markdown("### 👥 Create User")
            with st.container():
                nu = st.text_input("Username")
                nk = st.text_input("New API Key")
                nr = st.selectbox("Role", ["member", "admin"])
                if st.button("Create User"):
                    r = requests.post(f"{API_URL}/users", json={"username": nu, "api_key": nk, "role": nr}, headers=headers)
                    if r.status_code == 200: st.success(f"User {nu} created")
        
        st.divider()
        
        # USER DIRECTORY TABLE
        st.subheader("📂 User Directory")
        if st.button("Load Users"):
            u_resp = requests.get(f"{API_URL}/users", headers=headers)
            if u_resp.status_code == 200:
                users_df = pd.DataFrame(u_resp.json())
                st.dataframe(
                    users_df[["id", "username", "role", "credits", "api_key"]],
                    use_container_width=True,
                    hide_index=True
                )