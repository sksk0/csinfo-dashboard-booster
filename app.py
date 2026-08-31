import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import json
import os
import io
import glob
import time
import uuid
import base64
import copy
import streamlit.components.v1 as components

# -------------------------------------------------------------
# 1. PAGE SETUP, THEMES & AUTHENTICATION CONFIGURATION
# -------------------------------------------------------------
st.set_page_config(
    page_title="Dashboard Booster_BI Workspace",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

STORAGE_DIR = "./saved_projects"
os.makedirs(STORAGE_DIR, exist_ok=True)
USERS_FILE = os.path.join(STORAGE_DIR, "users_db.json")

if not os.path.exists(USERS_FILE):
    default_users = {
        "admin": {"password": "admin", "role": "Admin", "allowed_projects": ["ALL"]},
        "viewer": {"password": "viewer", "role": "Viewer", "allowed_projects": ["ALL"]}
    }
    with open(USERS_FILE, "w") as f:
        json.dump(default_users, f, indent=4)

def load_users():
    with open(USERS_FILE, "r") as f: return json.load(f)

def save_users(db):
    with open(USERS_FILE, "w") as f: json.dump(db, f, indent=4)

USERS_DB = load_users()
DASHBOARD_BROWSER_STATE_KEY = "cs_info_education_bi_dashboard_state_v3"

COLOR_PALETTES = {
    "Classic Excel": ["#4472C4", "#ED7D31", "#A5A5A5", "#FFC000", "#5B9BD5", "#70AD47", "#264478", "#9E480E"],
    "Vibrant Modern": ["#2563eb", "#7c3aed", "#db2777", "#ea580c", "#16a34a", "#0891b2", "#d97706", "#4f46e5"],
    "Sunset Warm": ["#f97316", "#ef4444", "#ec4899", "#8b5cf6", "#f59e0b", "#fb7185", "#c026d3", "#e11d48"],
    "Cool Blues": ["#0284c7", "#0ea5e9", "#38bdf8", "#7dd3fc", "#0369a1", "#075985", "#bae6fd", "#e0f2fe"],
    "Forest Greens": ["#059669", "#10b981", "#34d399", "#6ee7b7", "#047857", "#065f46", "#a7f3d0", "#d1fae5"],
    "Slate Monochrome": ["#0f172a", "#334155", "#475569", "#64748b", "#94a3b8", "#cbd5e1", "#e2e8f0", "#1e293b"]
}

THEMES = {
    "Corporate Slate": { "bg_app": "#f8fafc", "bg_sidebar": "#ffffff", "bg_card": "#ffffff", "text_main": "#0f172a", "text_sub": "#64748b", "border": "#e2e8f0", "header_grad": "linear-gradient(135deg, #0f172a 0%, #1e293b 100%)", "chart_colors": COLOR_PALETTES["Classic Excel"], "plotly_template": "plotly_white" },
    "Emerald Growth": { "bg_app": "#f0fdf4", "bg_sidebar": "#ffffff", "bg_card": "#ffffff", "text_main": "#064e3b", "text_sub": "#047857", "border": "#bbf7d0", "header_grad": "linear-gradient(135deg, #064e3b 0%, #047857 100%)", "chart_colors": COLOR_PALETTES["Forest Greens"], "plotly_template": "plotly_white" },
    "Ocean Blue": { "bg_app": "#f0f9ff", "bg_sidebar": "#ffffff", "bg_card": "#ffffff", "text_main": "#082f49", "text_sub": "#0369a1", "border": "#bae6fd", "header_grad": "linear-gradient(135deg, #075985 0%, #0284c7 100%)", "chart_colors": COLOR_PALETTES["Cool Blues"], "plotly_template": "plotly_white" },
    "Modern Purple": { "bg_app": "#faf5ff", "bg_sidebar": "#ffffff", "bg_card": "#ffffff", "text_main": "#3b0764", "text_sub": "#6b21a8", "border": "#e9d5ff", "header_grad": "linear-gradient(135deg, #581c87 0%, #7e22ce 100%)", "chart_colors": COLOR_PALETTES["Vibrant Modern"], "plotly_template": "plotly_white" },
    "Charcoal Dark": { "bg_app": "#0f172a", "bg_sidebar": "#1e293b", "bg_card": "#1e293b", "text_main": "#f8fafc", "text_sub": "#94a3b8", "border": "#334155", "header_grad": "linear-gradient(135deg, #1e293b 0%, #334155 100%)", "chart_colors": ["#38bdf8", "#818cf8", "#c084fc", "#f472b6", "#4ade80"], "plotly_template": "plotly_dark" }
}

def format_kpi_value(val, fmt="Standard"):
    if pd.isna(val): return "0"
    try:
        val = float(val)
        if fmt == "Compact":
            if val >= 1e9: return f"{val/1e9:,.2f}B"
            elif val >= 1e6: return f"{val/1e6:,.2f}M"
            elif val >= 1e3: return f"{val/1e3:,.2f}K"
            else: return f"{val:,.0f}"
        elif fmt == "Currency ($)": return f"${val:,.2f}"
        elif fmt == "Currency (₹)": return f"₹{val:,.2f}"
        elif fmt == "Percentage": return f"{val:,.2f}%"
        else: return f"{val:,.2f}" if val % 1 != 0 else f"{val:,.0f}"
    except: return str(val)

# Session State Initialization
if "logged_in" not in st.session_state: st.session_state.logged_in = False
if "username" not in st.session_state: st.session_state.username = ""
if "role" not in st.session_state: st.session_state.role = ""

if "transformed_tables" not in st.session_state: st.session_state.transformed_tables = {}
if "relationships" not in st.session_state: st.session_state.relationships = []
if "final_model" not in st.session_state: st.session_state.final_model = None
if "table_positions" not in st.session_state: st.session_state.table_positions = {}
if "dashboard_elements" not in st.session_state: st.session_state.dashboard_elements = []
if "dashboard_slicers" not in st.session_state: st.session_state.dashboard_slicers = []
if "dashboard_initialized" not in st.session_state: st.session_state.dashboard_initialized = False
if "dashboard_pages" not in st.session_state: st.session_state.dashboard_pages = ["Page 1"]
if "current_page" not in st.session_state: st.session_state.current_page = "Page 1"

# Undo / Redo Stacks
if "undo_stack" not in st.session_state: st.session_state.undo_stack = []
if "redo_stack" not in st.session_state: st.session_state.redo_stack = []

def snapshot_state():
    state_snap = {
        "elements": copy.deepcopy(st.session_state.dashboard_elements),
        "slicers": copy.deepcopy(st.session_state.dashboard_slicers)
    }
    st.session_state.undo_stack.append(state_snap)
    st.session_state.redo_stack.clear()

# -------------------------------------------------------------
# 2. AUTO-LOGIN CHECK
# -------------------------------------------------------------
if not st.session_state.logged_in:
    auth_token = st.query_params.get("auth")
    if auth_token:
        try:
            decoded = base64.b64decode(auth_token).decode()
            q_user, q_pwd = decoded.split(":", 1)
            if q_user in USERS_DB and USERS_DB[q_user]["password"] == q_pwd:
                st.session_state.logged_in = True
                st.session_state.username = q_user
                st.session_state.role = USERS_DB[q_user]["role"]
        except: pass

# -------------------------------------------------------------
# 3. LOGIN SCREEN
# -------------------------------------------------------------
if not st.session_state.logged_in:
    st.markdown("<br><br><br>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1, 1, 1])
    with c2:
        st.markdown("""
        <div style='background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%); padding:20px; border-radius:10px; color:white; text-align:center;'>
            <h2>🎓 Dashboard Booster</h2>
            <p>BI Workspace Authorization</p>
        </div>
        """, unsafe_allow_html=True)
        with st.form("login_form"):
            st.markdown("#### Please Sign In")
            login_user = st.text_input("Username")
            login_pwd = st.text_input("Password", type="password")
            submit_login = st.form_submit_button("Secure Login", type="primary", use_container_width=True)
            if submit_login:
                if login_user in USERS_DB and USERS_DB[login_user]["password"] == login_pwd:
                    st.session_state.logged_in = True
                    st.session_state.username = login_user
                    st.session_state.role = USERS_DB[login_user]["role"]
                    b64_auth = base64.b64encode(f"{login_user}:{login_pwd}".encode()).decode()
                    st.query_params["auth"] = b64_auth
                    st.rerun()
                else: st.error("❌ Invalid Username or Password")
    st.stop()

# -------------------------------------------------------------
# 4. SIDEBAR - CONTROLS, ACCESS & PROJECT MANAGER
# -------------------------------------------------------------
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/9908/9908332.png", width=36)
    st.title("Dashboard Booster")
    st.markdown(f"""
    <div style="padding:10px; background:#f1f5f9; border-radius:6px; margin-bottom:15px; border: 1px solid #e2e8f0;">
        <span style="font-size:12px; color:#64748b;">Logged in as:</span><br>
        <b>{st.session_state.username}</b> 
        <span style="background:#2563eb; color:white; padding:2px 6px; border-radius:4px; font-size:10px; margin-left:5px;">{st.session_state.role}</span>
    </div>
    """, unsafe_allow_html=True)
    if st.button("🚪 Logout", use_container_width=True):
        st.session_state.clear()
        st.query_params.clear()
        st.rerun()
    st.divider()

    if st.session_state.role == "Admin":
        with st.expander("🔐 Manage User Access & Sharing"):
            avail_projects = [f.replace(".json", "") for f in os.listdir(STORAGE_DIR) if f.endswith(".json")]
            with st.form("add_user_form"):
                n_user = st.text_input("Username")
                n_pwd = st.text_input("Password", type="password")
                n_role = st.selectbox("Assign Role", ["Viewer", "Admin"])
                n_projects = st.multiselect("Allowed Projects (for Viewers)", ["ALL"] + avail_projects, default=["ALL"])
                col_s1, col_s2 = st.columns(2)
                with col_s1: save_btn = st.form_submit_button("💾 Save User", use_container_width=True)
                with col_s2: del_btn = st.form_submit_button("🗑️ Delete", use_container_width=True)
                
                if save_btn:
                    if n_user and n_pwd:
                        USERS_DB[n_user] = {"password": n_pwd, "role": n_role, "allowed_projects": n_projects}
                        save_users(USERS_DB)
                        st.success(f"Access granted for '{n_user}'.")
                    else: st.error("Fields cannot be empty.")
                elif del_btn:
                    if n_user in USERS_DB and n_user != "admin":
                        del USERS_DB[n_user]
                        save_users(USERS_DB)
                        st.success(f"User '{n_user}' deleted.")
                    elif n_user == "admin": st.error("Cannot delete default admin.")
                    else: st.error("User does not exist.")
            st.markdown("##### Authorized Users")
            for u, details in USERS_DB.items():
                p_list = details.get('allowed_projects', ['ALL'])
                st.caption(f"👤 **{u}** ({details['role']}) ➔ Projects: {', '.join(p_list)}")
        st.divider()

        st.markdown("##### Workspace Controls")
        col_r1, col_r2, col_r3 = st.columns(3)
        with col_r1:
            if st.button("🔄 Ref", use_container_width=True, help="Refresh Model"):
                st.session_state.page_refresh_progress = 10
                st.session_state.page_refresh_status = "Refreshing data..."
                st.cache_data.clear()
                if st.session_state.relationships and st.session_state.transformed_tables:
                    first_tbl = list(st.session_state.transformed_tables.keys())[0]
                    merged = st.session_state.transformed_tables[first_tbl].copy()
                    for rel in st.session_state.relationships:
                        t_right = rel.get("right_table")
                        if t_right in st.session_state.transformed_tables:
                            merged = pd.merge(merged, st.session_state.transformed_tables[t_right], left_on=rel["left_key"], right_on=rel["right_key"], how="left")
                    st.session_state.final_model = merged
                elif st.session_state.transformed_tables:
                    st.session_state.final_model = list(st.session_state.transformed_tables.values())[0]
                st.session_state.page_refresh_progress = 100
                st.session_state.page_refresh_status = "Refresh completed"
                st.rerun()

        with col_r2:
            if st.button("↩️ Undo", use_container_width=True, disabled=not st.session_state.undo_stack):
                st.session_state.redo_stack.append({ "elements": copy.deepcopy(st.session_state.dashboard_elements), "slicers": copy.deepcopy(st.session_state.dashboard_slicers) })
                prev = st.session_state.undo_stack.pop()
                st.session_state.dashboard_elements = prev["elements"]
                st.session_state.dashboard_slicers = prev["slicers"]
                st.rerun()

        with col_r3:
            if st.button("↪️ Redo", use_container_width=True, disabled=not st.session_state.redo_stack):
                st.session_state.undo_stack.append({ "elements": copy.deepcopy(st.session_state.dashboard_elements), "slicers": copy.deepcopy(st.session_state.dashboard_slicers) })
                nxt = st.session_state.redo_stack.pop()
                st.session_state.dashboard_elements = nxt["elements"]
                st.session_state.dashboard_slicers = nxt["slicers"]
                st.rerun()

        st.divider()

    st.subheader("🎨 Custom Theme")
    theme_options = list(THEMES.keys())
    saved_theme_choice = st.session_state.get("saved_theme_choice", theme_options[0])
    theme_index = theme_options.index(saved_theme_choice) if saved_theme_choice in theme_options else 0
    theme_choice = st.selectbox("Select Color Palette", theme_options, index=theme_index, key="theme_choice")
    st.session_state["saved_theme_choice"] = theme_choice
    cfg = THEMES[theme_choice]

    st.divider()

    st.subheader("💾 Project Manager")
    all_saved_projects = [f.replace(".json", "") for f in os.listdir(STORAGE_DIR) if f.endswith(".json")]
    if st.session_state.role != "Admin":
        user_allowed = USERS_DB.get(st.session_state.username, {}).get("allowed_projects", ["ALL"])
        if "ALL" not in user_allowed: all_saved_projects = [p for p in all_saved_projects if p in user_allowed]
            
    if not all_saved_projects and st.session_state.role != "Admin":
        st.info("No projects have been shared with you yet.")
        load_choice = "-- Select a Project --"
    else:
        load_choice = st.selectbox("Select Saved Project", ["-- Select a Project --"] + all_saved_projects)
    
    if load_choice != "-- Select a Project --":
        col_p1, col_p2 = st.columns([2, 1])
        with col_p1:
            if st.button("📂 Open", use_container_width=True):
                meta_path = os.path.join(STORAGE_DIR, f"{load_choice}.json")
                with open(meta_path, "r") as f: meta = json.load(f)
                
                st.session_state.relationships = meta.get("relationships", [])
                st.session_state.table_positions = meta.get("table_positions", {})
                st.session_state.dashboard_elements = meta.get("dashboard_elements", [])
                st.session_state.dashboard_slicers = meta.get("dashboard_slicers", [])
                st.session_state.dashboard_pages = meta.get("dashboard_pages", ["Page 1"])
                st.session_state.current_page = meta.get("current_page", "Page 1")
                st.session_state.undo_stack.clear()
                st.session_state.redo_stack.clear()
                st.session_state.dashboard_initialized = True
                st.session_state["active_project_name"] = load_choice
                
                saved_theme = meta.get("theme")
                if saved_theme in THEMES: st.session_state["saved_theme_choice"] = saved_theme
                
                st.session_state.transformed_tables = {}
                for tname in meta.get("tables", []):
                    t_path = os.path.join(STORAGE_DIR, f"{load_choice}__{tname}.csv")
                    if os.path.exists(t_path): st.session_state.transformed_tables[tname] = pd.read_csv(t_path)
                
                if st.session_state.relationships and st.session_state.transformed_tables:
                    first_tbl = list(st.session_state.transformed_tables.keys())[0]
                    merged = st.session_state.transformed_tables[first_tbl].copy()
                    for rel in st.session_state.relationships:
                        t_right = rel.get("right_table")
                        if t_right in st.session_state.transformed_tables:
                            merged = pd.merge(merged, st.session_state.transformed_tables[t_right], left_on=rel["left_key"], right_on=rel["right_key"], how="left")
                    st.session_state.final_model = merged
                elif st.session_state.transformed_tables:
                    st.session_state.final_model = list(st.session_state.transformed_tables.values())[0]
                st.success(f"✓ Loaded project '{load_choice}'!")
                st.rerun()

        with col_p2:
            if st.session_state.role == "Admin" and st.button("🗑️ Delete", type="primary", use_container_width=True):
                json_path = os.path.join(STORAGE_DIR, f"{load_choice}.json")
                if os.path.exists(json_path): os.remove(json_path)
                csv_files = glob.glob(os.path.join(STORAGE_DIR, f"{load_choice}__*.csv"))
                for f in csv_files: os.remove(f)
                
                if st.session_state.get("active_project_name") == load_choice:
                    keys_to_keep = ["logged_in", "username", "role"]
                    saved_state = {k: st.session_state[k] for k in keys_to_keep}
                    st.session_state.clear()
                    for k, v in saved_state.items(): st.session_state[k] = v
                    st.query_params["reset_dashboard_ui"] = "1"
                st.success(f"Deleted '{load_choice}'!")
                time.sleep(1)
                st.rerun()

# -------------------------------------------------------------
# 5. DYNAMIC THEME INJECTION & TAB ROUTING
# -------------------------------------------------------------
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
    
    html, body, [class*="css"], .stApp {{ font-family: 'Inter', sans-serif !important; background-color: {cfg['bg_app']} !important; color: {cfg['text_main']} !important; }}
    h1, h2, h3, h4, h5, h6, p, label, .stMarkdown, .stCaption {{ color: {cfg['text_main']} !important; }}
    
    section[data-testid="stSidebar"] {{ background-color: {cfg['bg_sidebar']} !important; border-right: 1px solid {cfg['border']} !important; }}
    section[data-testid="stSidebar"] * {{ color: {cfg['text_main']} !important; }}
    
    .header-box {{ background: {cfg['header_grad']} !important; padding: 20px 24px; border-radius: 10px; color: #ffffff !important; margin-bottom: 20px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1); }}
    .header-box * {{ color: #ffffff !important; }}
    
    button[data-baseweb="tab"] {{ color: {cfg['text_sub']} !important; background-color: transparent !important; }}
    button[data-baseweb="tab"][aria-selected="true"] {{ color: {cfg['text_main']} !important; font-weight: 700 !important; border-bottom: 2px solid {cfg['chart_colors'][0]} !important; }}
    
    /* Global Theme Overrides for Inputs, Selects, Textareas */
    div[data-baseweb="select"] > div, div[data-baseweb="input"], div[data-baseweb="input"] > div, input, textarea {{ background-color: {cfg['bg_card']} !important; color: {cfg['text_main']} !important; border-color: {cfg['border']} !important; }}
    
    /* Popovers, Dropdowns, Tags */
    div[data-baseweb="popover"] > div, ul[role="listbox"], ul[role="listbox"] li, div[data-baseweb="tag"] {{ background-color: {cfg['bg_card']} !important; color: {cfg['text_main']} !important; }}
    
    /* Buttons */
    .stButton > button {{ background-color: {cfg['bg_card']} !important; color: {cfg['text_main']} !important; border: 1px solid {cfg['border']} !important; }}
    .stButton > button:hover {{ border-color: {cfg['chart_colors'][0]} !important; color: {cfg['chart_colors'][0]} !important; }}
    
    /* Tables & DataFrames */
    .stDataFrame, .stTable, [data-testid="stDataFrame"] * {{ background-color: {cfg['bg_card']} !important; color: {cfg['text_main']} !important; }}
    .stDataFrame [data-testid="stTable"] th, .stDataFrame [data-testid="stTable"] td {{ border-color: {cfg['border']} !important; }}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="header-box">
    <h2 style="margin:0; font-size:22px;">🎓 Dashboard Booster_BI Workspace</h2>
    <p style="margin:4px 0 0 0;">Power Query ETL • Relational Modeler • Reporting Matrix • Executive Dashboard Canvas</p>
</div>
""", unsafe_allow_html=True)

if "page_refresh_progress" not in st.session_state: st.session_state.page_refresh_progress = 100
if "page_refresh_status" not in st.session_state: st.session_state.page_refresh_status = "Ready"

if st.session_state.page_refresh_progress < 100:
    st.markdown(f"""
    <div id="global-refresh-status" style="margin:-8px 0 12px 0; padding:7px 12px; border:1px solid {cfg['border']}; border-radius:7px; background:{cfg['bg_card']}; font-size:12px;">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;">
            <span>🔄 <b>Workspace Status:</b> {st.session_state.page_refresh_status}</span>
            <span id="global-refresh-percent"><b>{st.session_state.page_refresh_progress}%</b></span>
        </div>
        <div style="height:5px; margin-top:5px; border-radius:5px; overflow:hidden; background:{cfg['border']};">
            <div id="global-refresh-progress" style="width:{st.session_state.page_refresh_progress}%; height:100%; border-radius:5px; transition:width .2s ease; background:{cfg['chart_colors'][0]};"></div>
        </div>
    </div>
    """, unsafe_allow_html=True)

if st.session_state.role == "Admin":
    tab_etl, tab_model, tab_report, tab_dashboard = st.tabs(["🧹 ETL (Get Data & Cleaning)", "🔗 Data Model (Diagram View)", "📄 Report (Tabular Matrix)", "📊 Dashboard (Interactive Canvas)"])
else:
    tab_report, tab_dashboard = st.tabs(["📄 Report (Tabular Matrix)", "📊 Dashboard (Interactive Canvas)"])

# =============================================================
# TAB 1: ETL & MULTI-SOURCE INGESTION (ADMIN ONLY)
# =============================================================
if st.session_state.role == "Admin":
    with tab_etl:
        st.subheader("📥 Ingest Diverse Tables (Power Query)")
        data_source_mode = st.radio("Choose Connector:", ["📁 From Folder (Auto-Combine with Progress)", "📄 Upload Files (Fact/Master Tables)", "📑 Excel Multi-Sheets", "🌐 Web URL (CSV / JSON)", "📋 Create / Paste Table"], horizontal=True)

        if data_source_mode == "📁 From Folder (Auto-Combine with Progress)":
            folder_path = st.text_input("Enter Local Folder Path:", "")
            col_f1, col_f2 = st.columns(2)
            with col_f1: load_as_sep = st.button("📥 Load as Separate Tables", type="primary")
            with col_f2: combine_f = st.button("⚡ Combine into Single Fact Table")
                
            if (load_as_sep or combine_f) and folder_path.strip():
                st.session_state.page_refresh_progress = 5
                st.session_state.page_refresh_status = "Loading folder data..."
                if os.path.exists(folder_path.strip()):
                    file_patterns = ["*.csv", "*.xlsx", "*.xls"]
                    found_files = []
                    for p in file_patterns: found_files.extend(glob.glob(os.path.join(folder_path.strip(), p)))
                    
                    if found_files:
                        total_f = len(found_files)
                        etl_progress = st.progress(0)
                        combined_list = []
                        for idx, fpath in enumerate(found_files):
                            fname = os.path.basename(fpath)
                            etl_progress.progress(int(((idx + 1) / total_f) * 85))
                            try:
                                df_tmp = pd.read_csv(fpath) if fname.endswith(".csv") else pd.read_excel(fpath)
                                df_tmp["Source_File"] = fname
                                st.session_state.transformed_tables[fname] = df_tmp
                                combined_list.append(df_tmp)
                            except Exception as e:
                                st.error(f"Error loading {fname}: {e}")
                        
                        if combine_f and combined_list:
                            folder_combined_df = pd.concat(combined_list, ignore_index=True)
                            st.session_state.transformed_tables["Folder_Combined_Master"] = folder_combined_df
                            st.session_state.final_model = folder_combined_df
                        
                        etl_progress.progress(100)
                        st.session_state.page_refresh_progress = 100
                        st.session_state.page_refresh_status = "Data load completed"
                        time.sleep(0.15)
                        etl_progress.empty()
                        st.rerun()

        elif data_source_mode == "📄 Upload Files (Fact/Master Tables)":
            uploaded_files = st.file_uploader("Upload CSV/Excel:", type=["csv", "xlsx", "xls"], accept_multiple_files=True)
            if uploaded_files:
                for f in uploaded_files:
                    if f.name not in st.session_state.transformed_tables:
                        try:
                            df_in = pd.read_csv(f) if f.name.endswith(".csv") else pd.read_excel(f)
                            st.session_state.transformed_tables[f.name] = df_in
                        except Exception as e: st.error(f"Error loading {f.name}: {e}")
                st.success(f"✓ Loaded {len(st.session_state.transformed_tables)} unique tables.")

        elif data_source_mode == "📑 Excel Multi-Sheets":
            excel_file = st.file_uploader("Upload an Excel file with multiple sheets:", type=["xlsx", "xls"])
            if excel_file:
                try:
                    xls = pd.ExcelFile(excel_file)
                    selected_sheets = st.multiselect("Select worksheets to import:", xls.sheet_names, default=xls.sheet_names)
                    if st.button("📥 Import Selected Sheets"):
                        for s in selected_sheets: st.session_state.transformed_tables[s] = pd.read_excel(excel_file, sheet_name=s)
                        st.success(f"Imported {len(selected_sheets)} worksheets!")
                except Exception as e: st.error(f"Excel read error: {e}")

        elif data_source_mode == "🌐 Web URL (CSV / JSON)":
            web_url = st.text_input("Enter Web URL / API Endpoint:", placeholder="https://example.com/data.csv")
            web_tname = st.text_input("Table Name:", "Web_Table")
            if st.button("🌐 Fetch Data"):
                try:
                    df_web = pd.read_json(web_url) if web_url.endswith(".json") else pd.read_csv(web_url)
                    st.session_state.transformed_tables[web_tname] = df_web
                    st.success(f"Fetched {len(df_web):,} rows into '{web_tname}'!")
                except Exception as e: st.error(f"Fetch failed: {e}")

        elif data_source_mode == "📋 Create / Paste Table":
            clip_tname = st.text_input("New Table Name:", "Custom_Master_Table")
            clipboard_txt = st.text_area("Paste comma or tab-separated data:")
            if st.button("📋 Save Custom Table"):
                try:
                    df_clip = pd.read_csv(io.StringIO(clipboard_txt), sep=None, engine='python')
                    st.session_state.transformed_tables[clip_tname] = df_clip
                    st.success(f"Saved table '{clip_tname}'!")
                except Exception as e: st.error(f"Parse error: {e}")

        st.divider()

        if st.session_state.transformed_tables:
            st.subheader("🛠️ Data Cleaning & Transformations")
            table_to_clean = st.selectbox("Select Active Table to Transform", list(st.session_state.transformed_tables.keys()))
            df_target = st.session_state.transformed_tables[table_to_clean]

            if st.button(f"🗑️ Delete '{table_to_clean}' Table", type="secondary"):
                del st.session_state.transformed_tables[table_to_clean]
                st.session_state.relationships = [r for r in st.session_state.relationships if r["left_table"] != table_to_clean and r["right_table"] != table_to_clean]
                st.success("Table deleted.")
                time.sleep(0.5)
                st.rerun()

            etl_col1, etl_col2, etl_col3, etl_col4 = st.columns(4)
            with etl_col1:
                st.markdown("##### 1. Clean Data")
                if st.button("Trim Whitespace", use_container_width=True):
                    df_target = df_target.apply(lambda col: col.str.strip() if col.dtype == "object" else col)
                    st.session_state.transformed_tables[table_to_clean] = df_target
                    st.success("Trimmed whitespace.")
                if st.button("Drop Duplicates", use_container_width=True):
                    i_len = len(df_target)
                    df_target = df_target.drop_duplicates()
                    st.session_state.transformed_tables[table_to_clean] = df_target
                    st.success(f"Removed {i_len - len(df_target)} duplicates.")

            with etl_col2:
                st.markdown("##### 2. Change Data Type")
                col_to_cast = st.selectbox("Select Column", df_target.columns.tolist(), key="cast_col")
                target_type = st.selectbox("New Data Type", ["Integer", "Float", "String (Text)", "Datetime"], key="target_type")
                if st.button("Apply Type Change", use_container_width=True):
                    try:
                        if target_type == "Integer": df_target[col_to_cast] = pd.to_numeric(df_target[col_to_cast], errors="coerce").fillna(0).astype(int)
                        elif target_type == "Float": df_target[col_to_cast] = pd.to_numeric(df_target[col_to_cast], errors="coerce")
                        elif target_type == "String (Text)": df_target[col_to_cast] = df_target[col_to_cast].astype(str)
                        elif target_type == "Datetime": df_target[col_to_cast] = pd.to_datetime(df_target[col_to_cast], errors="coerce")
                        st.session_state.transformed_tables[table_to_clean] = df_target
                        st.success(f"Column '{col_to_cast}' converted.")
                    except Exception as e: st.error(f"Cast failed: {e}")

            with etl_col3:
                st.markdown("##### 3. Date Formatting")
                date_col_choice = st.selectbox("Date Column", df_target.columns.tolist(), key="date_col_choice")
                DATE_FORMAT_MAP = {"dd-mm-yy": "%d-%m-%y", "dd-mm-yyyy": "%d-%m-%Y", "dd-mm": "%d-%m", "mm-yyyy": "%m-%Y", "yyyy-mm-dd": "%Y-%m-%d"}
                selected_date_fmt_label = st.selectbox("Format", list(DATE_FORMAT_MAP.keys()), key="date_fmt")
                if st.button("🗓️ Apply Date Format", use_container_width=True):
                    try:
                        parsed_dates = pd.to_datetime(df_target[date_col_choice], errors="coerce")
                        df_target[date_col_choice] = parsed_dates.dt.strftime(DATE_FORMAT_MAP[selected_date_fmt_label])
                        st.session_state.transformed_tables[table_to_clean] = df_target
                        st.success(f"Formatted '{date_col_choice}'!")
                    except Exception as e: st.error(f"Date formatting error: {e}")

            with etl_col4:
                st.markdown("##### 4. Formula Builder")
                all_cols_etl = df_target.columns.tolist()
                num_fields = df_target.select_dtypes(include=["number"]).columns.tolist()
                
                calc_type = st.selectbox("Formula Type", ["Math (+, -, *, /)", "Percentage (%)", "Constant Multiplier", "Combine Text (&)", "Change Case", "Date Extraction"])
                new_col_name = st.text_input("New Column Name", f"New_{calc_type.split(' ')[0]}")
                
                if calc_type == "Math (+, -, *, /)":
                    if len(num_fields) >= 2:
                        c_f1 = st.selectbox("Field 1", num_fields, index=0, key="m_f1")
                        op = st.selectbox("Operator", ["+", "-", "*", "/"], index=2, key="m_op")
                        c_f2 = st.selectbox("Field 2", num_fields, index=1, key="m_f2")
                        if st.button("➕ Create Math Column", use_container_width=True):
                            try:
                                if op == "+": df_target[new_col_name] = df_target[c_f1] + df_target[c_f2]
                                elif op == "-": df_target[new_col_name] = df_target[c_f1] - df_target[c_f2]
                                elif op == "*": df_target[new_col_name] = df_target[c_f1] * df_target[c_f2]
                                elif op == "/": df_target[new_col_name] = df_target[c_f1] / df_target[c_f2].replace(0, pd.NA)
                                st.session_state.transformed_tables[table_to_clean] = df_target
                                st.rerun()
                            except Exception as e: st.error(f"Error: {e}")
                    else: st.caption("Need at least 2 numeric columns.")

                elif calc_type == "Percentage (%)":
                    if len(num_fields) >= 2:
                        num_c = st.selectbox("Numerator (e.g. Sales)", num_fields, key="p_num")
                        den_c = st.selectbox("Denominator (e.g. Target)", num_fields, key="p_den")
                        if st.button("➕ Create % Column", use_container_width=True):
                            df_target[new_col_name] = (df_target[num_c] / df_target[den_c].replace(0, pd.NA)) * 100
                            st.session_state.transformed_tables[table_to_clean] = df_target
                            st.rerun()
                    else: st.caption("Need at least 2 numeric columns.")

                elif calc_type == "Constant Multiplier":
                    if num_fields:
                        c_f1 = st.selectbox("Metric Column", num_fields, key="cm_f1")
                        const_val = st.number_input("Multiply by (e.g. 0.15 for 15% Tax)", value=1.18, format="%.4f")
                        if st.button("➕ Create Multiplier Column", use_container_width=True):
                            df_target[new_col_name] = df_target[c_f1] * const_val
                            st.session_state.transformed_tables[table_to_clean] = df_target
                            st.rerun()
                    else: st.caption("No numeric columns found.")

                elif calc_type == "Combine Text (&)":
                    t_f1 = st.selectbox("Text Field 1", all_cols_etl, key="ct_f1")
                    sep = st.text_input("Separator", " - ")
                    t_f2 = st.selectbox("Text Field 2", all_cols_etl, key="ct_f2")
                    if st.button("➕ Create Text Column", use_container_width=True):
                        df_target[new_col_name] = df_target[t_f1].astype(str) + sep + df_target[t_f2].astype(str)
                        st.session_state.transformed_tables[table_to_clean] = df_target
                        st.rerun()

                elif calc_type == "Change Case":
                    t_f1 = st.selectbox("Text Column", all_cols_etl, key="cc_f1")
                    tf_op = st.selectbox("Format", ["UPPERCASE", "lowercase", "Title Case"], key="cc_op")
                    if st.button("➕ Format Column", use_container_width=True):
                        if tf_op == "UPPERCASE": df_target[new_col_name] = df_target[t_f1].astype(str).str.upper()
                        elif tf_op == "lowercase": df_target[new_col_name] = df_target[t_f1].astype(str).str.lower()
                        elif tf_op == "Title Case": df_target[new_col_name] = df_target[t_f1].astype(str).str.title()
                        st.session_state.transformed_tables[table_to_clean] = df_target
                        st.rerun()
                        
                elif calc_type == "Date Extraction":
                    d_col = st.selectbox("Date Column", all_cols_etl, key="de_col")
                    d_op = st.selectbox("Extract", ["Month Name", "Month Number", "Week Number", "Financial Year (Apr-Mar)"], key="de_op")
                    if st.button("➕ Extract Date Part", use_container_width=True):
                        try:
                            temp_dates = pd.to_datetime(df_target[d_col], errors="coerce")
                            if d_op == "Month Name": df_target[new_col_name] = temp_dates.dt.month_name()
                            elif d_op == "Month Number": df_target[new_col_name] = temp_dates.dt.month
                            elif d_op == "Week Number": df_target[new_col_name] = temp_dates.dt.isocalendar().week
                            elif d_op == "Financial Year (Apr-Mar)":
                                fy_mask = temp_dates.notna()
                                fy_start = temp_dates.dt.year.where(temp_dates.dt.month >= 4, temp_dates.dt.year - 1)
                                fy_end = fy_start + 1
                                df_target[new_col_name] = pd.NA
                                df_target.loc[fy_mask, new_col_name] = "FY " + fy_start[fy_mask].astype(int).astype(str) + "-" + fy_end[fy_mask].astype(int).astype(str).str.slice(2, 4)
                            st.session_state.transformed_tables[table_to_clean] = df_target
                            st.rerun()
                        except Exception as e: st.error(f"Error parsing dates: {e}")

            st.dataframe(df_target.head(10), use_container_width=True)

# =============================================================
# TAB 2: DATA MODEL (DIAGRAM VIEW) (ADMIN ONLY)
# =============================================================
if st.session_state.role == "Admin":
    with tab_model:
        st.subheader("🔗 Relational Data Model — Diagram View")
        if not st.session_state.transformed_tables:
            st.info("Ingest tables in the ETL tab first.")
        else:
            table_cards = []
            for idx, (tname, tdf) in enumerate(st.session_state.transformed_tables.items()):
                saved_pos = st.session_state.table_positions.get(tname, None)
                table_cards.append({
                    "id": idx + 1, "name": tname, "rows": len(tdf), "columns": tdf.columns.tolist(),
                    "posX": saved_pos["x"] if saved_pos else (50 + (idx % 3) * 320),
                    "posY": saved_pos["y"] if saved_pos else (40 + (idx // 3) * 340)
                })

            powerpivot_html = f"""
            <!DOCTYPE html>
            <html>
            <head>
              <style>
                * {{ box-sizing: border-box; user-select: none; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }}
                body {{ margin: 0; padding: 0; background-color: #f3f4f6; overflow: hidden; }}
                #canvas-container {{ width: 100%; height: 500px; position: relative; background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; overflow: auto; }}
                #svg-layer {{ position: absolute; top: 0; left: 0; width: 3500px; height: 2500px; pointer-events: none; z-index: 1; }}
                .pp-card {{ position: absolute; width: 260px; max-height: 300px; background: #ffffff; border: 1.5px solid #107c41; border-radius: 4px; box-shadow: 0 4px 10px rgba(0,0,0,0.08); display: flex; flex-direction: column; z-index: 2; cursor: move; }}
                .pp-header {{ background-color: #ffffff; border-bottom: 1.5px solid #107c41; padding: 6px 10px; display: flex; align-items: center; color: #107c41; font-weight: 600; font-size: 13px; }}
                .pp-body {{ overflow-y: auto; padding: 4px 0; max-height: 240px; }}
                .pp-row {{ padding: 3px 12px; font-size: 12px; color: #1f2937; border-bottom: 1px solid #f9fafb; }}
              </style>
            </head>
            <body>
              <div id="canvas-container"><svg id="svg-layer"></svg><div id="cards-container"></div></div>
              <script>
                const tablesData = {json.dumps(table_cards)};
                const relsData = {json.dumps(st.session_state.relationships)};
                const cardsContainer = document.getElementById("cards-container");
                const svg = document.getElementById("svg-layer");
                const positions = {{}};

                tablesData.forEach((tbl) => {{
                  positions[tbl.id] = {{ x: tbl.posX, y: tbl.posY, width: 260, height: 300, name: tbl.name }};
                  const card = document.createElement("div");
                  card.className = "pp-card";
                  card.id = `card-${{tbl.id}}`;
                  card.style.left = `${{tbl.posX}}px`;
                  card.style.top = `${{tbl.posY}}px`;
                  let colsHtml = tbl.columns.map(c => `<div class="pp-row">⊞ ${{c}}</div>`).join("");
                  card.innerHTML = `<div class="pp-header">📁 ${{tbl.name}}</div><div class="pp-body">${{colsHtml}}</div>`;
                  cardsContainer.appendChild(card);
                  makeDraggable(card, tbl.id);
                }});

                function drawConnectors() {{
                  svg.innerHTML = "";
                  relsData.forEach(rel => {{
                    const fromId = Object.keys(positions).find(k => positions[k].name === rel.left_table);
                    const toId = Object.keys(positions).find(k => positions[k].name === rel.right_table);
                    if (!fromId || !toId) return;
                    const startX = positions[fromId].x + 260;
                    const startY = positions[fromId].y + 50;
                    const endX = positions[toId].x;
                    const endY = positions[toId].y + 50;
                    const midX = (startX + endX) / 2;
                    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
                    path.setAttribute("d", `M ${{startX}} ${{startY}} L ${{midX}} ${{startY}} L ${{midX}} ${{endY}} L ${{endX}} ${{endY}}`);
                    path.setAttribute("stroke", "#1f2937"); path.setAttribute("stroke-width", "1.5"); path.setAttribute("fill", "none");
                    svg.appendChild(path);
                  }});
                }}

                function makeDraggable(elm, id) {{
                  let pos1 = 0, pos2 = 0, pos3 = 0, pos4 = 0;
                  elm.onmousedown = function(e) {{
                    e = e || window.event; pos3 = e.clientX; pos4 = e.clientY;
                    document.onmouseup = function() {{ document.onmouseup = null; document.onmousemove = null; }};
                    document.onmousemove = function(e) {{
                      e = e || window.event; pos1 = pos3 - e.clientX; pos2 = pos4 - e.clientY; pos3 = e.clientX; pos4 = e.clientY;
                      elm.style.top = (elm.offsetTop - pos2) + "px"; elm.style.left = (elm.offsetLeft - pos1) + "px";
                      positions[id].x = elm.offsetLeft - pos1; positions[id].y = elm.offsetTop - pos2;
                      drawConnectors();
                    }};
                  }};
                }}
                drawConnectors();
              </script>
            </body>
            </html>
            """
            components.html(powerpivot_html, height=520)

            st.divider()
            st.subheader("➕ Create & Connect Relationships")
            rel_c1, rel_c2, rel_c3, rel_c4 = st.columns(4)
            table_keys = list(st.session_state.transformed_tables.keys())
            with rel_c1: left_table = st.selectbox("Fact Table (*)", table_keys, index=0, key="rel_lt")
            with rel_c2: left_key = st.selectbox("Fact Key Column", st.session_state.transformed_tables[left_table].columns.tolist(), key="rel_lk")
            with rel_c3:
                rem_t = [t for t in table_keys if t != left_table] or table_keys
                right_table = st.selectbox("Master Table (1)", rem_t, index=0, key="rel_rt")
            with rel_c4: right_key = st.selectbox("Master Key Column", st.session_state.transformed_tables[right_table].columns.tolist(), key="rel_rk")

            if st.button("🔗 Connect Relationship", type="primary"):
                df_left = st.session_state.final_model if st.session_state.final_model is not None else st.session_state.transformed_tables[left_table]
                df_right = st.session_state.transformed_tables[right_table]
                try:
                    merged_result = pd.merge(df_left, df_right, left_on=left_key, right_on=right_key, how="left")
                    st.session_state.final_model = merged_result
                    st.session_state.relationships.append({"left_table": left_table, "left_key": left_key, "right_table": right_table, "right_key": right_key})
                    st.success(f"✓ Connected `{left_table}` ➔ `{right_table}`!")
                    st.rerun()
                except Exception as e: st.error(f"Merge error: {e}")

# =============================================================
# TAB 3: REPORT
# =============================================================
with tab_report:
    st.subheader("📄 Enterprise Matrix & Tabular Reports")
    active_df = st.session_state.final_model if st.session_state.final_model is not None else (list(st.session_state.transformed_tables.values())[0] if st.session_state.transformed_tables else None)
    if active_df is None:
        st.info("No active model. Load data in ETL first.")
    else:
        st.dataframe(active_df, use_container_width=True)
        st.download_button(
            label="📥 Export Full Report (CSV)", data=active_df.to_csv(index=False).encode('utf-8'),
            file_name="report_export.csv", mime="text/csv", key="btn_dl_main_rep"
        )

# =============================================================
# TAB 4: DASHBOARD (EXCEL FORMATTING STUDIO CANVAS)
# =============================================================
with tab_dashboard:
    active_df = st.session_state.final_model if st.session_state.final_model is not None else (list(st.session_state.transformed_tables.values())[0] if st.session_state.transformed_tables else None)

    if active_df is None:
        st.info("👈 Ingest data in ETL or Data Model first to build your canvas.")
    else:
        all_cols = active_df.columns.tolist()
        num_cols = active_df.select_dtypes(include=["number"]).columns.tolist()
        if not num_cols: num_cols = all_cols
        cat_cols = active_df.select_dtypes(include=["object", "string", "category"]).columns.tolist()
        if not cat_cols: cat_cols = all_cols

        # -------------------------------------------------------------
        # 4.1 CANVAS HEADER CONTROLS & PAGES
        # -------------------------------------------------------------
        top_c1, top_c2, top_c3 = st.columns([2, 3, 2])
        with top_c1:
            if st.session_state.role == "Admin":
                dashboard_mode = st.radio("Canvas Mode:", ["👁️ View Mode", "🛠️ Edit / Design Mode"], horizontal=True)
            else:
                dashboard_mode = "👁️ View Mode"
                st.info("👁️ Viewing Dashboard as Guest")

        with top_c2:
            if st.session_state.role == "Admin":
                proj_name_input = st.text_input("Project Name", value=st.session_state.get("active_project_name", ""), placeholder="e.g., Hospital_Review", label_visibility="collapsed")
                st.session_state["active_project_name"] = proj_name_input
            else:
                st.write(f"**Project:** {st.session_state.get('active_project_name', 'Untitled')}")

        with top_c3:
            if st.session_state.role == "Admin":
                if st.button("💾 Save Workspace", type="primary", use_container_width=True):
                    st.session_state.page_refresh_progress = 15
                    st.session_state.page_refresh_status = "Saving workspace..."
                    if proj_name_input.strip():
                        proj_id = proj_name_input.strip()
                        meta_bundle = {
                            "theme": theme_choice, "tables": list(st.session_state.transformed_tables.keys()),
                            "relationships": st.session_state.relationships, "dashboard_elements": st.session_state.dashboard_elements,
                            "dashboard_slicers": st.session_state.dashboard_slicers, "dashboard_pages": st.session_state.dashboard_pages,
                            "current_page": st.session_state.current_page, "dashboard_ui_state_version": 3, "project_name": proj_id
                        }
                        with open(os.path.join(STORAGE_DIR, f"{proj_id}.json"), "w") as f: json.dump(meta_bundle, f, indent=4)
                        for tname, tdf in st.session_state.transformed_tables.items(): tdf.to_csv(os.path.join(STORAGE_DIR, f"{proj_id}__{tname}.csv"), index=False)
                        st.session_state.page_refresh_progress = 100
                        st.session_state.page_refresh_status = "Workspace saved"
                        st.success(f"✓ Project '{proj_id}' saved successfully!")
                        time.sleep(0.3)
                        st.rerun()

        # Page Navigation
        st.markdown("### 📑 Dashboards")
        pg_cols = st.columns(len(st.session_state.dashboard_pages) + (1 if st.session_state.role == "Admin" else 0))
        for i, pg in enumerate(st.session_state.dashboard_pages):
            with pg_cols[i]:
                if st.button(pg, type="primary" if st.session_state.current_page == pg else "secondary", use_container_width=True):
                    st.session_state.current_page = pg
                    st.rerun()
        
        if st.session_state.role == "Admin":
            with pg_cols[-1]:
                with st.popover("⚙️ Page Mgmt"):
                    new_page_name = st.text_input("New Page Name")
                    if st.button("➕ Create Page", use_container_width=True):
                        if new_page_name and new_page_name not in st.session_state.dashboard_pages:
                            st.session_state.dashboard_pages.append(new_page_name)
                            st.session_state.current_page = new_page_name
                            st.rerun()
                    st.divider()
                    
                    rename_page_to = st.text_input("Rename Current Page", value=st.session_state.current_page)
                    if st.button("✏️ Rename", use_container_width=True):
                        if rename_page_to and rename_page_to != st.session_state.current_page:
                            idx = st.session_state.dashboard_pages.index(st.session_state.current_page)
                            st.session_state.dashboard_pages[idx] = rename_page_to
                            for el in st.session_state.dashboard_elements:
                                if el.get("page") == st.session_state.current_page: el["page"] = rename_page_to
                            for sl in st.session_state.dashboard_slicers:
                                if sl.get("page") == st.session_state.current_page: sl["page"] = rename_page_to
                            st.session_state.current_page = rename_page_to
                            st.rerun()
                    st.divider()
                    
                    if len(st.session_state.dashboard_pages) > 1:
                        if st.button(f"🗑️ Delete '{st.session_state.current_page}'", type="primary", use_container_width=True):
                            st.session_state.dashboard_elements = [el for el in st.session_state.dashboard_elements if el.get("page") != st.session_state.current_page]
                            st.session_state.dashboard_slicers = [sl for sl in st.session_state.dashboard_slicers if sl.get("page") != st.session_state.current_page]
                            st.session_state.dashboard_pages.remove(st.session_state.current_page)
                            st.session_state.current_page = st.session_state.dashboard_pages[0]
                            st.rerun()

        # Default Elements Initialization
        if not st.session_state.dashboard_initialized and not st.session_state.dashboard_elements and cat_cols and num_cols:
            st.session_state.dashboard_elements = [
                {"id": "kpi_1", "type": "kpi", "page": "Page 1", "title": f"Total {num_cols[0]}", "metric": num_cols[0], "agg": "Sum", "x": 0, "y": 0, "w": 4, "h": 2, "view_mode": "chart", "kpi_icon": "📊", "kpi_color": cfg["chart_colors"][0], "kpi_format": "Standard"},
                {"id": "chart_1", "type": "chart", "page": "Page 1", "chart_type": "Horizontal Bar", "x_col": cat_cols[0], "y_col": num_cols[0], "title": f"Top {cat_cols[0]} by {num_cols[0]}", "x": 0, "y": 2, "w": 6, "h": 6, "top_n": 10, "view_mode": "chart", "show_data_labels": True, "label_format": "Value", "palette_choice": "Classic Excel", "legend_pos": "Right", "show_grid": True, "sort_order": "Descending (High to Low)", "group_col": "None"}
            ]
            st.session_state.dashboard_initialized = True

        current_elements = [el for el in st.session_state.dashboard_elements if el.get("page", "Page 1") == st.session_state.current_page]
        current_slicers = [sl for sl in st.session_state.dashboard_slicers if sl.get("page", "Page 1") == st.session_state.current_page]

        # Slicers Bar
        filtered_df = active_df.copy()
        if current_slicers:
            st.markdown(f"##### 🎛️ Active Slicers & Filters ({st.session_state.current_page})")
            sc_cols = st.columns(min(len(current_slicers), 4))
            for idx, sc in enumerate(current_slicers):
                sc_col = sc["col"]
                sc_type = sc.get("type", "Multi-Select Dropdown")
                sc_id = sc.get("id", str(uuid.uuid4())[:8])
                
                with sc_cols[idx % 4]:
                    if sc_type == "Multi-Select Dropdown":
                        uvals = active_df[sc_col].dropna().unique().tolist()
                        s_sel = st.multiselect(sc_col, uvals, default=uvals[:10] if len(uvals) > 10 else uvals, key=f"sl_val_{sc_id}")
                        if s_sel: filtered_df = filtered_df[filtered_df[sc_col].isin(s_sel)]
                    elif sc_type == "Single-Select Radio":
                        uvals = ["All"] + active_df[sc_col].dropna().unique().tolist()
                        s_sel = st.selectbox(sc_col, uvals, key=f"sl_val_{sc_id}")
                        if s_sel != "All": filtered_df = filtered_df[filtered_df[sc_col] == s_sel]
                    elif sc_type == "Slider (Numeric)":
                        try:
                            min_v, max_v = float(active_df[sc_col].min()), float(active_df[sc_col].max())
                            s_sel = st.slider(sc_col, min_value=min_v, max_value=max_v, value=(min_v, max_v), key=f"sl_val_{sc_id}")
                            filtered_df = filtered_df[(filtered_df[sc_col] >= s_sel[0]) & (filtered_df[sc_col] <= s_sel[1])]
                        except: st.error(f"Cannot use Slider on non-numeric column: {sc_col}")

                    if dashboard_mode == "🛠️ Edit / Design Mode" and st.session_state.role == "Admin":
                        if st.button(f"🗑️ Remove: {sc_col}", key=f"del_sl_{sc_id}"):
                            snapshot_state()
                            st.session_state.dashboard_slicers = [item for item in st.session_state.dashboard_slicers if item['id'] != sc_id]
                            st.rerun()
            st.divider()

        # -------------------------------------------------------------
        # 4.2 SPLIT LAYOUT: CANVAS (LEFT) / PROPERTIES (RIGHT)
        # -------------------------------------------------------------
        is_edit = dashboard_mode == "🛠️ Edit / Design Mode" and st.session_state.role == "Admin"

        if is_edit: canvas_col, settings_col = st.columns([3, 1], gap="large")
        else: canvas_col = st.container(); settings_col = None

        if is_edit:
            with settings_col:
                st.markdown(f"""
                <div style="background:{cfg['header_grad']}; padding:10px 15px; border-radius:8px; margin-bottom:15px; box-shadow:0 2px 4px rgba(0,0,0,0.05);">
                    <h4 style="margin:0; font-size:16px; color:#fff;">⚙️ Properties ({st.session_state.current_page})</h4>
                </div>
                """, unsafe_allow_html=True)
                
                mod_tab1, mod_tab2 = st.tabs(["🛠️ Edit Objects", "➕ Add Object"])
                
                with mod_tab1:
                    if current_elements:
                        for idx, el in enumerate(current_elements):
                            e_id = el["id"]
                            with st.expander(f"{idx+1}. {el.get('title', 'Untitled')} [{el['type'].upper()}]", expanded=(idx==0)):
                                with st.form(f"form_edit_{e_id}"):
                                    new_title = st.text_input("Title", el.get("title", ""))
                                    new_props = {}
                                    
                                    if el["type"] == "chart":
                                        gallery_opts = [
                                            "Dual Axis Combo", "Horizontal Bar", "Vertical Bar", "Donut Pie", "Standard Pie",
                                            "Line Trend", "Area Trend", "Spline Smooth Curve", "Treemap", "Sunburst", "Funnel Chart"
                                        ]
                                        c_idx = gallery_opts.index(el["chart_type"]) if el["chart_type"] in gallery_opts else 1
                                        new_props["chart_type"] = st.selectbox("Chart Type", gallery_opts, index=c_idx)
                                        
                                        c1, c2 = st.columns(2)
                                        with c1:
                                            x_idx = cat_cols.index(el["x_col"]) if el["x_col"] in cat_cols else 0
                                            new_props["x_col"] = st.selectbox("Primary Access (X)", cat_cols, index=x_idx)
                                        with c2:
                                            y_idx = num_cols.index(el["y_col"]) if el["y_col"] in num_cols else 0
                                            new_props["y_col"] = st.selectbox("Primary Metric (Y)", num_cols, index=y_idx)
                                            
                                        if new_props["chart_type"] == "Dual Axis Combo":
                                            y2_idx = num_cols.index(el.get("y2_col", num_cols[0])) if el.get("y2_col") in num_cols else 0
                                            new_props["y2_col"] = st.selectbox("Secondary Metric (Line Y2)", num_cols, index=y2_idx)
                                            new_props["group_col"] = "None"
                                            
                                            c_type1, c_type2 = st.columns(2)
                                            with c_type1:
                                                t1_opts = ["Bar", "Line", "Area"]
                                                t1_idx = t1_opts.index(el.get("primary_type", "Bar")) if el.get("primary_type", "Bar") in t1_opts else 0
                                                new_props["primary_type"] = st.selectbox("Primary Chart Type", t1_opts, index=t1_idx)
                                            with c_type2:
                                                t2_opts = ["Bar", "Line", "Area"]
                                                t2_idx = t2_opts.index(el.get("secondary_type", "Line")) if el.get("secondary_type", "Line") in t2_opts else 1
                                                new_props["secondary_type"] = st.selectbox("Secondary Chart Type", t2_opts, index=t2_idx)
                                        else:
                                            group_opts = ["None"] + cat_cols
                                            cur_group = el.get("group_col", "None")
                                            g_idx = group_opts.index(cur_group) if cur_group in group_opts else 0
                                            new_props["group_col"] = st.selectbox("Secondary Access (Group/Color)", group_opts, index=g_idx)

                                        st.markdown("<hr style='margin: 10px 0;'>", unsafe_allow_html=True)
                                        f_tab1, f_tab2 = st.tabs(["🎨 Style & Colors", "🎛️ Layout"])
                                        
                                        with f_tab1:
                                            pal_list = list(COLOR_PALETTES.keys()) + ["Custom Single Color"]
                                            cur_pal = el.get("palette_choice", "Classic Excel")
                                            p_idx = pal_list.index(cur_pal) if cur_pal in pal_list else 0
                                            new_props["palette_choice"] = st.selectbox("Color Theme", pal_list, index=p_idx)
                                            
                                            pc1, pc2 = st.columns(2)
                                            with pc1: new_props["custom_color"] = st.color_picker("Primary Color", el.get("custom_color", "#4472C4"))
                                            with pc2: new_props["label_color"] = st.color_picker("Label Text", el.get("label_color", "#ffffff" if "Pie" in el["chart_type"] else cfg["text_main"]))
                                            
                                            new_props["show_data_labels"] = st.checkbox("Show Data Labels", value=el.get("show_data_labels", True))
                                            new_props["label_format"] = st.selectbox("Label Format", ["Value", "Percentage", "Label + Value", "Label + Percentage"], index=["Value", "Percentage", "Label + Value", "Label + Percentage"].index(el.get("label_format", "Value")))
                                            new_props["label_font_size"] = st.slider("Font Size", 8, 24, value=el.get("label_font_size", 11))
                                                
                                        with f_tab2:
                                            leg_opts = ["Right", "Left", "Top", "Bottom", "Hidden"]
                                            l_idx = leg_opts.index(el.get("legend_pos", "Right")) if el.get("legend_pos", "Right") in leg_opts else 0
                                            new_props["legend_pos"] = st.selectbox("Legend Position", leg_opts, index=l_idx)
                                            
                                            sort_opts = ["Descending (High to Low)", "Ascending (Low to High)", "Original Order"]
                                            s_idx = sort_opts.index(el.get("sort_order", "Descending (High to Low)")) if el.get("sort_order", "Descending (High to Low)") in sort_opts else 0
                                            new_props["sort_order"] = st.selectbox("Sort By", sort_opts, index=s_idx)
                                            
                                            new_props["show_grid"] = st.checkbox("Show Gridlines", value=el.get("show_grid", True))
                                            new_props["top_n"] = st.number_input("Top N Items", min_value=1, max_value=100, value=el.get("top_n", 10), step=1)
                                            if "Donut" in el["chart_type"]: new_props["donut_hole"] = st.slider("Donut Hole %", 10, 80, value=el.get("donut_hole", 55))

                                    elif el["type"] == "kpi":
                                        c1, c2 = st.columns(2)
                                        with c1:
                                            agg_opts = ["Sum", "Average", "Count", "Distinct Count", "Min", "Max"]
                                            a_idx = agg_opts.index(el.get("agg", "Sum")) if el.get("agg", "Sum") in agg_opts else 0
                                            new_props["agg"] = st.selectbox("Aggregation", agg_opts, index=a_idx)
                                        with c2:
                                            m_idx = all_cols.index(el.get("metric")) if el.get("metric") in all_cols else 0
                                            new_props["metric"] = st.selectbox("Metric Column", all_cols, index=m_idx)
                                            
                                        st.markdown("<hr style='margin: 10px 0;'>", unsafe_allow_html=True)
                                        k_tab1, k_tab2 = st.tabs(["🎨 Style & Icon", "🔢 Value Format"])
                                        with k_tab1:
                                            col_k1, col_k2 = st.columns(2)
                                            with col_k1:
                                                uploaded_icon = st.file_uploader("Upload Custom Icon (PNG/JPG)", type=['png', 'jpg', 'jpeg'], key=f"up_{e_id}")
                                                if uploaded_icon:
                                                    b64_img = base64.b64encode(uploaded_icon.read()).decode()
                                                    img_mime = "image/png" if uploaded_icon.name.endswith('png') else "image/jpeg"
                                                    new_props["kpi_icon"] = f"data:{img_mime};base64,{b64_img}"
                                                else:
                                                    new_props["kpi_icon"] = st.text_input("Or Emoji / Image URL", el.get("kpi_icon", "📊"))
                                            with col_k2:
                                                new_props["kpi_color"] = st.color_picker("Icon/Text Color", el.get("kpi_color", cfg["chart_colors"][0]))
                                        with k_tab2:
                                            fmt_opts = ["Standard", "Compact", "Currency ($)", "Currency (₹)", "Percentage"]
                                            f_idx = fmt_opts.index(el.get("kpi_format", "Standard")) if el.get("kpi_format", "Standard") in fmt_opts else 0
                                            new_props["kpi_format"] = st.selectbox("Number Format", fmt_opts, index=f_idx)

                                    st.markdown("<br>", unsafe_allow_html=True)
                                    if st.form_submit_button("🔄 Apply & Render Changes", type="primary", use_container_width=True):
                                        snapshot_state()
                                        for m_el in st.session_state.dashboard_elements:
                                            if m_el["id"] == e_id:
                                                m_el["title"] = new_title
                                                for k, v in new_props.items(): m_el[k] = v
                                        st.rerun()

                                if st.button("🗑️ Delete Visual", key=f"del_mod_{e_id}", use_container_width=True):
                                    snapshot_state()
                                    st.session_state.dashboard_elements = [item for item in st.session_state.dashboard_elements if item['id'] != e_id]
                                    st.rerun()
                    else: st.info("No elements on canvas.")

                with mod_tab2:
                    obj_type = st.radio("Select Object Type:", ["📊 Graph", "🃏 KPI Card", "🎛️ Filter / Slicer"], horizontal=True)
                    st.divider()
                    
                    if obj_type == "📊 Graph":
                        gt = st.selectbox("Chart Type", ["Dual Axis Combo", "Horizontal Bar", "Vertical Bar", "Donut Pie", "Standard Pie", "Line Trend", "Area Trend", "Spline Smooth Curve", "Treemap", "Sunburst", "Funnel Chart"], key="ag_t")
                        gx = st.selectbox("Primary Access (X)", cat_cols, key="ag_x")
                        g_group = st.selectbox("Secondary Access (Group/Color)", ["None"] + cat_cols, key="ag_group") if gt != "Dual Axis Combo" else "None"
                        gy = st.selectbox("Primary Metric (Y)", num_cols, key="ag_y")
                        gy2 = st.selectbox("Secondary Metric (Line Y2)", num_cols, key="ag_y2") if gt == "Dual Axis Combo" else None
                        
                        if st.button("➕ Insert Graph", type="primary", use_container_width=True):
                            snapshot_state()
                            st.session_state.dashboard_elements.append({
                                "id": str(uuid.uuid4())[:8], "page": st.session_state.current_page, "type": "chart", 
                                "chart_type": gt, "x_col": gx, "y_col": gy, "y2_col": gy2, "group_col": g_group,
                                "primary_type": "Bar", "secondary_type": "Line",
                                "title": f"{gt}: {gy} by {gx}", "x": 0, "y": 0, "w": 6, "h": 6, "top_n": 10, "view_mode": "chart",
                                "show_data_labels": True, "label_format": "Value" if "Pie" not in gt else "Percentage",
                                "palette_choice": "Classic Excel", "legend_pos": "Right", "show_grid": True, "sort_order": "Descending (High to Low)",
                                "donut_hole": 55, "label_font_size": 11
                            })
                            st.rerun()
                            
                    elif obj_type == "🃏 KPI Card":
                        km = st.selectbox("Metric", all_cols, key="ak_m")
                        ka = st.selectbox("Aggregation", ["Sum", "Average", "Count", "Distinct Count", "Min", "Max"], key="ak_a")
                        kt = st.text_input("Title", f"{ka} of {km}", key="ak_t")
                        if st.button("➕ Insert KPI Card", type="primary", use_container_width=True):
                            snapshot_state()
                            st.session_state.dashboard_elements.append({
                                "id": str(uuid.uuid4())[:8], "page": st.session_state.current_page, "type": "kpi", 
                                "title": kt, "metric": km, "agg": ka, "x": 0, "y": 0, "w": 4, "h": 2, "view_mode": "chart",
                                "kpi_icon": "📊", "kpi_color": cfg["chart_colors"][0], "kpi_format": "Standard"
                            })
                            st.rerun()
                            
                    else:
                        sl_col = st.selectbox("Filter Column", all_cols, key="as_col")
                        sl_type = st.selectbox("Filter Display Type", ["Multi-Select Dropdown", "Single-Select Radio", "Slider (Numeric)"], key="as_type")
                        if st.button("➕ Insert Filter", type="primary", use_container_width=True):
                            exists = any(sc.get("col") == sl_col and sc.get("page") == st.session_state.current_page for sc in st.session_state.dashboard_slicers)
                            if not exists:
                                snapshot_state()
                                st.session_state.dashboard_slicers.append({ "id": str(uuid.uuid4())[:8], "page": st.session_state.current_page, "col": sl_col, "type": sl_type })
                                st.rerun()

        # -------------------------------------------------------------
        # 4.3 COMPILE DATA & RENDER CANVAS (LEFT COLUMN)
        # -------------------------------------------------------------
        with canvas_col:
            grid_items = []
            for elem in current_elements:
                e_id = elem["id"]
                e_vmode = elem.get("view_mode", "chart")

                if elem["type"] == "kpi":
                    val = 0
                    metric_col = elem["metric"]
                    agg_type = elem.get("agg", "Sum")
                    if metric_col in filtered_df:
                        if agg_type == "Sum": val = pd.to_numeric(filtered_df[metric_col], errors='coerce').sum()
                        elif agg_type == "Average": val = pd.to_numeric(filtered_df[metric_col], errors='coerce').mean()
                        elif agg_type == "Count": val = filtered_df[metric_col].count()
                        elif agg_type == "Distinct Count": val = filtered_df[metric_col].nunique(dropna=True)
                        elif agg_type == "Min": val = pd.to_numeric(filtered_df[metric_col], errors='coerce').min()
                        else: val = pd.to_numeric(filtered_df[metric_col], errors='coerce').max()
                    
                    val_str = format_kpi_value(val, elem.get("kpi_format", "Standard"))
                    kpi_csv = f"Metric,{elem['metric']}%0AAggregation,{elem['agg']}%0AValue,{val}%0A"

                    grid_items.append({
                        "id": e_id, "type": "kpi", "x": elem.get("x", 0), "y": elem.get("y", 0),
                        "w": elem.get("w", 4), "h": elem.get("h", 2),
                        "title": elem["title"], "value": val_str, "sub": f"{elem['agg']} Metric",
                        "kpi_icon": elem.get("kpi_icon", "📊"), "kpi_color": elem.get("kpi_color", cfg["chart_colors"][0]),
                        "csv_data": kpi_csv, "view_mode": e_vmode
                    })

                elif elem["type"] == "chart":
                    xc, yc, ct = elem["x_col"], elem["y_col"], elem["chart_type"]
                    group_col = elem.get("group_col", "None")
                    top_n = elem.get("top_n", 10)
                    sort_order = elem.get("sort_order", "Descending (High to Low)")
                    
                    labels, values, values2 = [], [], []
                    grouped_data = None
                    matrix_html = ""
                    chart_csv = f"{xc},{yc}%0A"
                    
                    if xc in filtered_df and yc in filtered_df:
                        clean_filtered = filtered_df.copy()
                        clean_filtered[yc] = pd.to_numeric(clean_filtered[yc], errors='coerce').fillna(0)
                        
                        if ct == "Dual Axis Combo":
                            y2c = elem.get("y2_col", num_cols[0])
                            if y2c in clean_filtered: clean_filtered[y2c] = pd.to_numeric(clean_filtered[y2c], errors='coerce').fillna(0)
                            
                            metrics_to_sum = [yc]
                            if y2c != yc and y2c in clean_filtered.columns:
                                metrics_to_sum.append(y2c)
                            
                            sub_df = clean_filtered.groupby(xc, as_index=False)[metrics_to_sum].sum()
                            if sort_order == "Descending (High to Low)": sub_df = sub_df.sort_values(by=yc, ascending=False).head(top_n)
                            elif sort_order == "Ascending (Low to High)": sub_df = sub_df.sort_values(by=yc, ascending=True).head(top_n)
                            else: sub_df = sub_df.head(top_n)
                            
                            labels = sub_df[xc].astype(str).tolist()
                            values = sub_df[yc].tolist()
                            values2 = sub_df[y2c].tolist() if y2c in sub_df.columns else values if y2c == yc else []
                            
                            matrix_html = "<table class='matrix-tbl'>"
                            matrix_html += f"<tr><th>{xc}</th><th>{yc}</th><th>{y2c}</th></tr>"
                            for _, r in sub_df.iterrows(): matrix_html += f"<tr><td>{r[xc]}</td><td>{r[yc]:,.0f}</td><td>{r.get(y2c, r.get(yc, 0)):,.0f}</td></tr>"
                            matrix_html += "</table>"
                            
                            chart_csv = f"{xc},{yc},{y2c}%0A" + "%0A".join([f'"{r[xc]}",{r[yc]},{r.get(y2c, r.get(yc, 0))}' for _, r in sub_df.iterrows()])

                        else:
                            if sort_order == "Descending (High to Low)": top_x = clean_filtered.groupby(xc)[yc].sum().sort_values(ascending=False).head(top_n).index
                            elif sort_order == "Ascending (Low to High)": top_x = clean_filtered.groupby(xc)[yc].sum().sort_values(ascending=True).head(top_n).index
                            else: top_x = clean_filtered.groupby(xc)[yc].sum().head(top_n).index
                                
                            filtered_top = clean_filtered[clean_filtered[xc].isin(top_x)]
                            
                            if group_col != "None" and group_col != xc and group_col in clean_filtered and "Pie" not in ct and "Treemap" not in ct and "Funnel" not in ct:
                                sub_df = filtered_top.groupby([xc, group_col], as_index=False)[yc].sum()
                                grouped_data = {}
                                pivot_df = sub_df.pivot(index=xc, columns=group_col, values=yc).fillna(0).reindex(top_x)
                                matrix_html = pivot_df.to_html(classes="matrix-tbl", border=0)
                                chart_csv = pivot_df.to_csv().replace('\n', '%0A')
                                
                                for g_name, g_data in sub_df.groupby(group_col):
                                    g_data = g_data.set_index(xc).reindex(top_x).fillna(0).reset_index()
                                    grouped_data[str(g_name)] = { "labels": g_data[xc].astype(str).tolist(), "values": g_data[yc].tolist() }
                            else:
                                sub_df = filtered_top.groupby(xc, as_index=False)[yc].sum().set_index(xc).reindex(top_x).fillna(0).reset_index()
                                labels = sub_df[xc].astype(str).tolist()
                                values = sub_df[yc].tolist()
                                
                                matrix_html = "<table class='matrix-tbl'>"
                                matrix_html += f"<tr><th>{xc}</th><th>{yc}</th></tr>"
                                for _, r in sub_df.iterrows(): matrix_html += f"<tr><td>{r[xc]}</td><td>{r[yc]:,.0f}</td></tr>"
                                matrix_html += "</table>"
                                
                                chart_csv = f"{xc},{yc}%0A" + "%0A".join([f'"{r[xc]}",{r[yc]}' for _, r in sub_df.iterrows()])

                    p_choice = elem.get("palette_choice", "Classic Excel")
                    resolved_colors = COLOR_PALETTES.get(p_choice, cfg["chart_colors"]) if p_choice != "Custom Single Color" else [elem.get("custom_color", "#4472C4")] * 10

                    grid_items.append({
                        "id": e_id, "type": "chart", "chart_type": ct, "x": elem.get("x", 0), "y": elem.get("y", 0),
                        "w": elem.get("w", 6), "h": elem.get("h", 6), "title": elem["title"],
                        "labels": labels, "values": values, "values2": values2,
                        "y_col": yc, "y2_col": elem.get("y2_col", ""),
                        "primary_type": elem.get("primary_type", "Bar"), "secondary_type": elem.get("secondary_type", "Line"),
                        "grouped_data": grouped_data, "group_col": group_col,
                        "theme_colors": resolved_colors, "primary_color": elem.get("custom_color", resolved_colors[0]),
                        "legend_pos": elem.get("legend_pos", "Right"), "show_data_labels": elem.get("show_data_labels", True),
                        "label_format": elem.get("label_format", "Value"), "label_font_size": elem.get("label_font_size", 11),
                        "label_color": elem.get("label_color", "#ffffff" if "Pie" in ct else cfg["text_main"]),
                        "show_grid": elem.get("show_grid", True), "donut_hole": elem.get("donut_hole", 55) / 100.0,
                        "matrix_html": matrix_html, "csv_data": chart_csv, "view_mode": e_vmode
                    })

            safe_proj = st.session_state.get("active_project_name", "default").replace(" ", "_")
            safe_page = st.session_state.current_page.replace(" ", "_")
            browser_state_key = f"{DASHBOARD_BROWSER_STATE_KEY}_{safe_proj}_{safe_page}"

            gridstack_html = f"""
            <!DOCTYPE html>
            <html>
            <head>
              <meta charset="utf-8">
              <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/gridstack@7.2.3/dist/gridstack.min.css" />
              <script src="https://cdn.jsdelivr.net/npm/gridstack@7.2.3/dist/gridstack-all.js"></script>
              <script src="https://cdn.plot.ly/plotly-2.24.1.min.js"></script>
              <style>
                * {{ box-sizing: border-box; font-family: 'Inter', sans-serif; }}
                body {{ margin: 0; background: transparent; user-select: none; overflow-x: hidden; }}
                .grid-stack-item-content {{ background: {cfg['bg_card']}; border: { '1.5px dashed #3b82f6' if is_edit else f"1px solid {cfg['border']}" }; border-radius: 8px; box-shadow: 0 1px 4px rgba(0,0,0,0.05); padding: 8px; display: flex; flex-direction: column; overflow: hidden; position: relative; }}
                .card-header {{ display: flex; justify-content: space-between; align-items: center; font-size: 11px; font-weight: 600; color: {cfg['text_sub']}; text-transform: uppercase; margin-bottom: 4px; cursor: {'move' if is_edit else 'default'}; border-bottom: 1px solid {cfg['border']}; padding-bottom:4px; }}
                .kpi-body {{ display: flex; flex-direction: row; align-items: center; justify-content: flex-start; height: 100%; padding-left: 10px; }}
                .kpi-val {{ font-size: 26px; font-weight: 700; }}
                .kpi-sub {{ font-size: 12px; color: {cfg['text_sub']}; font-weight: 500; }}
                .chart-body {{ flex: 1; width: 100%; min-height: 80px; margin-top:5px; }}
                .matrix-container {{ flex: 1; overflow-y: auto; width: 100%; padding: 4px; background: {cfg['bg_card']}; color: {cfg['text_main']}; }}
                .matrix-tbl {{ width:100%; border-collapse:collapse; font-size:11px; text-align:left; }}
                .matrix-tbl th {{ border-bottom:1px solid #cbd5e1; padding:4px; }}
                .matrix-tbl td {{ border-bottom:1px solid #f1f5f9; padding:4px; }}
                #custom-context-menu {{ display: none; position: fixed; z-index: 10000; background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; box-shadow: 0 8px 16px rgba(0,0,0,0.12); width: 190px; padding: 4px 0; }}
                .ctx-item {{ padding: 8px 12px; font-size: 12px; color: #1e293b; display: flex; align-items: center; gap: 8px; cursor: pointer; transition: background 0.15s ease; }}
                .ctx-item:hover {{ background-color: #f1f5f9; color: #2563eb; }}
                .ctx-separator {{ height: 1px; background: #e2e8f0; margin: 4px 0; }}
              </style>
            </head>
            <body>
              <div class="grid-stack"></div>
              <div id="custom-context-menu">
                <div class="ctx-item" onclick="triggerDownloadCSV()">📥 Download Data (CSV)</div>
                <div class="ctx-item" onclick="triggerDownloadPNG()">📸 Download Graph (PNG)</div>
                <div class="ctx-separator"></div>
                <div class="ctx-item" onclick="triggerToggleMatrix()">⊞ Toggle Data Matrix</div>
              </div>
              <script>
                const items = {json.dumps(grid_items)};
                const isEdit = {json.dumps(is_edit)};
                const STORAGE_KEY = "{browser_state_key}";
                
                function loadBrowserState() {{
                  try {{ return JSON.parse(localStorage.getItem(STORAGE_KEY) || "{{}}"); }} catch (e) {{ return {{}}; }}
                }}

                function saveBrowserState() {{
                  if (!isEdit) return;
                  const state = {{ items: {{}}, views: {{}} }};
                  document.querySelectorAll(".grid-stack-item").forEach(el => {{
                    const id = el.getAttribute("gs-id");
                    if (!id) return;
                    state.items[id] = {{ x: Number(el.getAttribute("gs-x") || 0), y: Number(el.getAttribute("gs-y") || 0), w: Number(el.getAttribute("gs-w") || 1), h: Number(el.getAttribute("gs-h") || 1) }};
                    const plotDiv = document.getElementById("plot-" + id);
                    const matrixDiv = document.getElementById("matrix-" + id);
                    if (plotDiv && matrixDiv) {{ state.views[id] = plotDiv.style.display === "none" ? "matrix" : "chart"; }}
                  }});
                  try {{ localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); }} catch (e) {{}}
                }}

                const browserState = loadBrowserState();
                const grid = GridStack.init({{ cellHeight: 70, margin: 10, disableDrag: !isEdit, disableResize: !isEdit, animate: false, float: false }});

                items.forEach(item => {{
                  const saved = browserState.items && browserState.items[item.id];
                  
                  let content = '';
                  const iconBar = `<div style="font-size: 11px; opacity: 0.7; cursor:pointer;">${{isEdit ? '✥ MOVE' : ''}}</div>`;

                  if (item.type === 'kpi') {{
                    let iconHtml = '';
                    if (item.kpi_icon && (item.kpi_icon.startsWith('http') || item.kpi_icon.startsWith('data:image'))) {{
                        iconHtml = `<img src="${{item.kpi_icon}}" style="height:45px; width:45px; object-fit:contain; margin-right:15px;">`;
                    }} else {{
                        iconHtml = `<span style="font-size:35px; margin-right:15px; color:${{item.kpi_color}};">${{item.kpi_icon}}</span>`;
                    }}
                    
                    content = `
                      <div class="card-header"><span>${{item.title}}</span> ${{iconBar}}</div>
                      <div class="kpi-body">
                        ${{iconHtml}}
                        <div style="display:flex; flex-direction:column; justify-content:center;">
                            <div class="kpi-val" style="color:${{item.kpi_color}};">${{item.value}}</div>
                            <div class="kpi-sub">${{item.sub}}</div>
                        </div>
                      </div>
                    `;
                  }} else {{
                    content = `<div class="card-header"><span>${{item.title}}</span> ${{iconBar}}</div><div id="plot-${{item.id}}" class="chart-body"></div><div id="matrix-${{item.id}}" class="matrix-container" style="display:none;">${{item.matrix_html}}</div>`;
                  }}

                  let widgetConfig = {{ id: item.id, w: parseInt(item.w) || 4, h: parseInt(item.h) || 2, content: content }};
                  if (saved) {{
                      widgetConfig.x = saved.x;
                      widgetConfig.y = saved.y;
                      widgetConfig.w = saved.w;
                      widgetConfig.h = saved.h;
                  }} else {{
                      widgetConfig.autoPosition = true;
                  }}

                  const el = grid.addWidget(widgetConfig);

                  const savedView = browserState.views && browserState.views[item.id];
                  if (savedView === "matrix" && item.type === "chart") {{
                    const plotDiv = document.getElementById("plot-" + item.id);
                    const matrixDiv = document.getElementById("matrix-" + item.id);
                    if (plotDiv && matrixDiv) {{ plotDiv.style.display = "none"; matrixDiv.style.display = "block"; }}
                  }}

                  el.addEventListener('contextmenu', function(e) {{
                    e.preventDefault(); activeContextItem = item;
                    const menu = document.getElementById('custom-context-menu');
                    menu.style.display = 'block'; menu.style.left = e.clientX + 'px'; menu.style.top = e.clientY + 'px';
                  }});

                  if (item.type === 'chart') {{ setTimeout(() => {{ renderPlot(item); }}, 50); }}
                }});

                document.addEventListener('click', function() {{ document.getElementById('custom-context-menu').style.display = 'none'; }});

                function renderPlot(item) {{
                  const pId = 'plot-' + item.id;
                  let traces = [];
                  let legendConfig = {{}};
                  if (item.legend_pos === 'Hidden') {{ legendConfig = {{ showlegend: false }}; }} 
                  else if (item.legend_pos === 'Bottom') {{ legendConfig = {{ showlegend: true, legend: {{ orientation: 'h', y: -0.25, x: 0.5, xanchor: 'center' }} }}; }} 
                  else if (item.legend_pos === 'Top') {{ legendConfig = {{ showlegend: true, legend: {{ orientation: 'h', y: 1.15, x: 0.5, xanchor: 'center' }} }}; }} 
                  else if (item.legend_pos === 'Left') {{ legendConfig = {{ showlegend: true, legend: {{ orientation: 'v', x: -0.2, y: 0.5 }} }}; }} 
                  else {{ legendConfig = {{ showlegend: true, legend: {{ orientation: 'v', x: 1.02, y: 0.5 }} }}; }}

                  let layout = {{
                    margin: {{ l: 30, r: 25, t: 25, b: 30, pad: 4 }},
                    paper_bgcolor: '{cfg['bg_card']}', plot_bgcolor: '{cfg['bg_card']}',
                    font: {{ color: '{cfg['text_main']}', size: 10 }},
                    autosize: true, barmode: 'group',
                    xaxis: {{ automargin: true, showgrid: item.show_grid, gridcolor: '{cfg['border']}' }},
                    yaxis: {{ automargin: true, showgrid: item.show_grid, gridcolor: '{cfg['border']}' }},
                    ...legendConfig
                  }};
                  
                  let palette = item.theme_colors;
                  let textInfo = 'none';
                  if (item.show_data_labels) {{
                    if (item.label_format === 'Percentage') textInfo = 'percent';
                    else if (item.label_format === 'Value') textInfo = 'value';
                    else if (item.label_format === 'Label + Value') textInfo = 'label+value';
                    else if (item.label_format === 'Label + Percentage') textInfo = 'label+percent';
                  }}

                  if (item.chart_type === 'Dual Axis Combo') {{
                    function getTraceType(typeStr, color, isSecondary) {{
                        let base = {{ textposition: 'auto', textfont: {{ color: item.label_color, size: item.label_font_size }} }};
                        if (typeStr === 'Bar') {{
                            return {{ ...base, type: 'bar', marker: {{ color: color }} }};
                        }} else if (typeStr === 'Area') {{
                            return {{ ...base, type: 'scatter', fill: 'tozeroy', line: {{ color: color }}, mode: item.show_data_labels ? 'lines+markers+text' : 'lines+markers', textposition: 'top center' }};
                        }} else {{
                            return {{ ...base, type: 'scatter', line: {{ color: color }}, mode: item.show_data_labels ? 'lines+markers+text' : 'lines+markers', textposition: 'top center' }};
                        }}
                    }}

                    let trace1 = getTraceType(item.primary_type, palette[0] || item.primary_color, false);
                    trace1.x = item.labels; trace1.y = item.values; trace1.name = item.y_col || 'Primary';
                    if(item.show_data_labels) trace1.text = item.values.map(v => Number(v).toLocaleString());
                    
                    let trace2 = getTraceType(item.secondary_type, palette[1] || '#ff0000', true);
                    trace2.x = item.labels; trace2.y = item.values2; trace2.name = item.y2_col || 'Secondary'; trace2.yaxis = 'y2';
                    if(item.show_data_labels) trace2.text = item.values2.map(v => Number(v).toLocaleString());

                    traces.push(trace1); traces.push(trace2);
                    layout.yaxis2 = {{ overlaying: 'y', side: 'right', showgrid: false, automargin: true }};
                    if (item.primary_type === 'Bar' && item.secondary_type === 'Bar') {{ layout.barmode = 'group'; }}
                    
                  }} else {{
                    let isGrouped = (item.grouped_data && item.group_col !== "None");
                    let iterData = isGrouped ? item.grouped_data : {{ "Series": {{ labels: item.labels, values: item.values }} }};
                    let colorIndex = 0;

                    for (const [g_name, g_data] of Object.entries(iterData)) {{
                        let trace = {{}};
                        let traceColor = isGrouped ? palette[colorIndex % palette.length] : item.primary_color;

                        if (item.chart_type === 'Horizontal Bar') {{
                          let revLabels = [...g_data.labels].reverse(); let revValues = [...g_data.values].reverse();
                          trace = {{ x: revValues, y: revLabels, type: 'bar', orientation: 'h', name: g_name, marker: {{ color: traceColor }}, text: item.show_data_labels ? revValues.map(v => Number(v).toLocaleString()) : undefined, textposition: 'auto', textfont: {{ color: item.label_color, size: item.label_font_size }} }};
                        }} else if (item.chart_type === 'Vertical Bar') {{
                          trace = {{ x: g_data.labels, y: g_data.values, type: 'bar', name: g_name, marker: {{ color: traceColor }}, text: item.show_data_labels ? g_data.values.map(v => Number(v).toLocaleString()) : undefined, textposition: 'auto', textfont: {{ color: item.label_color, size: item.label_font_size }} }};
                        }} else if (item.chart_type === 'Donut Pie') {{
                          trace = {{ labels: g_data.labels, values: g_data.values, type: 'pie', hole: item.donut_hole, name: g_name, marker: {{ colors: palette }}, textinfo: textInfo, textfont: {{ color: item.label_color, size: item.label_font_size }} }};
                        }} else if (item.chart_type === 'Standard Pie') {{
                          trace = {{ labels: g_data.labels, values: g_data.values, type: 'pie', name: g_name, marker: {{ colors: palette }}, textinfo: textInfo, textfont: {{ color: item.label_color, size: item.label_font_size }} }};
                        }} else if (item.chart_type === 'Area Trend') {{
                          trace = {{ x: g_data.labels, y: g_data.values, type: 'scatter', fill: 'tozeroy', name: g_name, line: {{ color: traceColor }}, mode: item.show_data_labels ? 'lines+markers+text' : 'lines+markers', text: item.show_data_labels ? g_data.values.map(v => Number(v).toLocaleString()) : undefined, textposition: 'top center', textfont: {{ color: item.label_color, size: item.label_font_size }} }};
                        }} else if (item.chart_type === 'Spline Smooth Curve') {{
                          trace = {{ x: g_data.labels, y: g_data.values, type: 'scatter', name: g_name, line: {{ shape: 'spline', color: traceColor }}, mode: item.show_data_labels ? 'lines+markers+text' : 'lines+markers', text: item.show_data_labels ? g_data.values.map(v => Number(v).toLocaleString()) : undefined, textposition: 'top center', textfont: {{ color: item.label_color, size: item.label_font_size }} }};
                        }} else if (item.chart_type === 'Treemap') {{
                          trace = {{ labels: g_data.labels, values: g_data.values, parents: g_data.labels.map(() => ''), name: g_name, type: 'treemap', marker: {{ colors: palette }} }};
                        }} else if (item.chart_type === 'Funnel Chart') {{
                          trace = {{ y: g_data.labels, x: g_data.values, type: 'funnel', name: g_name, marker: {{ color: traceColor }}, textinfo: textInfo }};
                        }} else {{
                          trace = {{ x: g_data.labels, y: g_data.values, type: 'scatter', name: g_name, mode: item.show_data_labels ? 'lines+markers+text' : 'lines+markers', line: {{ color: traceColor }}, text: item.show_data_labels ? g_data.values.map(v => Number(v).toLocaleString()) : undefined, textposition: 'top center', textfont: {{ color: item.label_color, size: item.label_font_size }} }};
                        }}
                        traces.push(trace); colorIndex++;
                    }}
                  }}

                  Plotly.newPlot(pId, traces, layout, {{ responsive: true, displayModeBar: false }});
                }}

                function triggerDownloadCSV() {{
                  if (!activeContextItem) return;
                  const csvContent = "data:text/csv;charset=utf-8," + activeContextItem.csv_data;
                  const link = document.createElement("a");
                  link.setAttribute("href", csvContent);
                  link.setAttribute("download", activeContextItem.title.replace(/\\s+/g, '_') + ".csv");
                  document.body.appendChild(link); link.click(); document.body.removeChild(link);
                }}

                function triggerDownloadPNG() {{
                  if (!activeContextItem || activeContextItem.type !== 'chart') return;
                  const pId = 'plot-' + activeContextItem.id;
                  Plotly.downloadImage(pId, {{ format: 'png', width: 1200, height: 700, filename: activeContextItem.title.replace(/\\s+/g, '_') }});
                }}

                function triggerToggleMatrix() {{
                  if (!activeContextItem || activeContextItem.type !== 'chart') return;
                  const plotDiv = document.getElementById('plot-' + activeContextItem.id);
                  const matrixDiv = document.getElementById('matrix-' + activeContextItem.id);
                  if (plotDiv.style.display === 'none') {{ plotDiv.style.display = 'block'; matrixDiv.style.display = 'none'; Plotly.Plots.resize(plotDiv); }} 
                  else {{ plotDiv.style.display = 'none'; matrixDiv.style.display = 'block'; }}
                  saveBrowserState();
                }}

                grid.on('change', function() {{ saveBrowserState(); }});
                grid.on('resizestop', function(event, el) {{
                  const id = el.getAttribute('gs-id'); const plotDiv = document.getElementById('plot-' + id);
                  if (plotDiv && plotDiv.style.display !== 'none') {{ Plotly.Plots.resize(plotDiv); }}
                  saveBrowserState();
                }});
                setTimeout(saveBrowserState, 200);
              </script>
            </body>
            </html>
            """
            components.html(gridstack_html, height=850, scrolling=True)