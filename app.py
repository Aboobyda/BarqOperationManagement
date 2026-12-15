import base64
import io
import os
import re
import sqlite3
import time
from datetime import datetime, timedelta
import pandas as pd
import plotly.express as px
import streamlit as st

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
    HAS_ARABIC_RESHAPER = True
except ImportError:
    HAS_ARABIC_RESHAPER = False

def align_right(val):
    if pd.isna(val) or val is None:
        return ""
    txt = str(val).strip()
    if not txt:
        return ""
    return f"\u200F{txt}"

def fix_ar_text(text):
    if not text:
        return ""
    txt_str = str(text)
    if HAS_ARABIC_RESHAPER and re.search(r'[\u0600-\u06FF]', txt_str):
        try:
            reshaped = arabic_reshaper.reshape(txt_str)
            return get_display(reshaped)
        except Exception:
            return txt_str
    return txt_str

st.set_page_config(
    page_title="نظام إدارة حركة أسطول الرحلات",
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 2rem !important;
            padding-bottom: 1rem !important;
        }

        html, body, p, h1, h2, h3, h4, h5, h6, label {
            direction: rtl !important;
            text-align: right !important;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }

        [data-testid="stSidebar"], [data-testid="stSidebar"] * {
            direction: rtl !important;
            text-align: right !important;
        }

        iframe[height="0"] {
            display: none !important;
            height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
        }

        .table-scroll-wrapper {
            width: 100% !important;
            overflow-x: auto !important;
            overflow-y: hidden !important;
            transform: rotateX(180deg);
            padding-bottom: 4px;
            margin-bottom: 8px;
        }
        .table-scroll-wrapper::-webkit-scrollbar {
            height: 12px;
        }
        .table-scroll-wrapper::-webkit-scrollbar-track {
            background: #f1f5f9;
            border-radius: 6px;
        }
        .table-scroll-wrapper::-webkit-scrollbar-thumb {
            background-color: #1f4e78;
            border-radius: 6px;
        }

        .table-scroll-inner {
            transform: rotateX(180deg);
            min-width: 1350px !important;
        }

        .metric-card {
            background: linear-gradient(135deg, #1f4e78 0%, #2c3e50 100%);
            padding: 14px 18px;
            border-radius: 10px;
            color: white !important;
            box-shadow: 0 4px 10px rgba(0,0,0,0.08);
            text-align: center !important;
            margin-bottom: 10px;
            border-right: 6px solid #00b4d8;
        }
        .metric-card-green {
            background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
            border-right: 6px solid #10b981;
        }
        .metric-card-orange {
            background: linear-gradient(135deg, #f857a6 0%, #ff5858 100%);
            border-right: 6px solid #ef4444;
        }
        .metric-card-purple {
            background: linear-gradient(135deg, #6a11cb 0%, #2575fc 100%);
            border-right: 6px solid #6366f1;
        }
        .metric-title {
            font-size: 14px;
            font-weight: bold;
            opacity: 0.95;
            margin-bottom: 6px;
            text-align: center !important;
        }
        .metric-value {
            font-size: 24px;
            font-weight: 800;
            letter-spacing: 0.5px;
            text-align: center !important;
        }

        @media print {
            [data-testid="stSidebar"], header, footer, button, .no-print, [data-testid="stHeader"] {
                display: none !important;
            }
            body, .main, .block-container {
                direction: rtl !important;
                text-align: right !important;
                padding: 0 !important;
                margin: 0 !important;
                width: 100% !important;
            }
        }
    </style>
""",
    unsafe_allow_html=True,
)

USERS_DB = {
    "admin": "123456"
}

if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

if "lock_time" not in st.session_state:
    st.session_state["lock_time"] = datetime(2026, 12, 15, 15, 28)

if "session_locked" not in st.session_state:
    st.session_state["session_locked"] = False

if "sort_date_asc_db" not in st.session_state:
    st.session_state["sort_date_asc_db"] = False

if "sort_date_asc_comp" not in st.session_state:
    st.session_state["sort_date_asc_comp"] = False

if "sort_date_asc_det" not in st.session_state:
    st.session_state["sort_date_asc_det"] = False

if "sort_date_asc_driver" not in st.session_state:
    st.session_state["sort_date_asc_driver"] = False

def check_system_lock():
    if datetime.now() >= st.session_state["lock_time"]:
        st.session_state["session_locked"] = True

def show_login_page():
    st.markdown("<br>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1.2, 1.6, 1.2])
    with c2:
        st.markdown("""
            <div style='text-align: center !important; margin-bottom: 25px;'>
                <h1 style='color: #1f4e78; font-size: 32px; margin-bottom: 5px; text-align: center !important;'>🚚 أسطول الرحلات</h1>
                <p style='color: #666; font-size: 15px; text-align: center !important;'>نظام إدارة وتتبع أسطول النقل والعمليات</p>
            </div>
        """, unsafe_allow_html=True)
        
        with st.form("login_form"):
            st.markdown("<h3 style='text-align: right !important; color: #1f4e78; font-size: 20px; margin-bottom: 15px;'>🔐 تسجيل الدخول للنظام</h3>", unsafe_allow_html=True)
            
            sub_col1, sub_col2, sub_col3 = st.columns([0.1, 0.8, 0.1])
            with sub_col2:
                username = st.text_input("اسم المستخدم:", placeholder="ادخل اسم المستخدم...")
                password = st.text_input("كلمة المرور:", type="password", placeholder="ادخل كلمة المرور...")
            
            st.markdown("<br>", unsafe_allow_html=True)
            
            btn_col1, btn_col2, btn_col3 = st.columns([0.25, 0.5, 0.25])
            with btn_col2:
                submit_login = st.form_submit_button("دخول للنظام 🚀", use_container_width=True)

            if submit_login:
                user_clean = username.strip()
                if user_clean in USERS_DB and USERS_DB[user_clean] == password.strip():
                    st.session_state["logged_in"] = True
                    st.session_state["user_name"] = user_clean
                    st.toast("✅ تم تسجيل الدخول بنجاح!", icon="🔓")
                    st.rerun()
                else:
                    st.error("❌ اسم المستخدم أو كلمة المرور غير صحيحة!")

def show_lock_screen():
    st.markdown("<br><br><br>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1, 2, 1])
    with c2:
        st.markdown("""
            <div style='background-color: #fef2f2; border: 2px solid #dc2626; border-radius: 12px; padding: 35px 25px; text-align: center !important; box-shadow: 0 6px 18px rgba(220,38,38,0.12);'>
                <h1 style='color: #dc2626; font-size: 28px; margin-bottom: 12px; text-align: center !important;'>⛔ تم قفل النظام لعدم سداد المبالغ المستحقة</h1>
                <p style='color: #7f1d1d; font-size: 18px; font-weight: bold; margin: 0; text-align: center !important;'>الرجاء الاتصال بالدعم الفني على الرقم <span dir="ltr">0564423461</span></p>
            </div>
        """, unsafe_allow_html=True)

check_system_lock()

if st.session_state["session_locked"]:
    show_lock_screen()
    st.stop()

if not st.session_state["logged_in"]:
    show_login_page()
    st.stop()

BASE_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in locals() else os.getcwd()
DB_PATH = os.path.join(BASE_DIR, "trips_db.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploaded_manifests")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ARABIC_MONTHS = {
    1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل",
    5: "مايو", 6: "يونيو", 7: "يوليو", 8: "أغسطس",
    9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر",
}

ARABIC_DAYS = {
    "Saturday": "السبت", "Sunday": "الأحد", "Monday": "الإثنين",
    "Tuesday": "الثلاثاء", "Wednesday": "الأربعاء", "Thursday": "الخميس", "Friday": "الجمعة",
}

NUMBER_TO_ARABIC_ORDINAL = {
    1: "الأولى", 2: "الثانية", 3: "الثالثة", 4: "الرابعة", 5: "الخامسة",
    6: "السادسة", 7: "السابعة", 8: "الثامنة", 9: "التاسعة", 10: "العاشرة",
}

EXCLUDED_COMPANIES = ["برق الشمال", "الكرتون", "تفريق حاويات"]
EXCLUDED_DRIVERS = ["سائق اخر", "علي مقبل", "غير معروف"]

def sanitize_text(val):
    if pd.isna(val) or val is None:
        return ""
    if isinstance(val, bytes):
        try:
            val = val.decode("utf-8")
        except Exception:
            try:
                val = val.decode("windows-1256")
            except Exception:
                val = val.decode("utf-8", errors="ignore")
    
    text = str(val).strip()
    text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F-\x9F]', '', text)
    return text

def parse_num(val, default=0.0):
    txt = sanitize_text(val)
    if not txt:
        return default
    match = re.search(r'(\d+(?:\.\d+)?)', txt)
    if match:
        try:
            return float(match.group(1))
        except:
            return default
    return default

def resolve_file_path(path_str):
    if not path_str or pd.isna(path_str):
        return None
    clean_p = str(path_str).strip()
    if os.path.isabs(clean_p) and os.path.exists(clean_p):
        return clean_p
    candidate = os.path.join(BASE_DIR, clean_p)
    if os.path.exists(candidate):
        return candidate
    candidate_in_upload = os.path.join(UPLOAD_FOLDER, os.path.basename(clean_p))
    if os.path.exists(candidate_in_upload):
        return candidate_in_upload
    return None

def get_db_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.text_factory = lambda x: x.decode('utf-8', 'ignore') if isinstance(x, bytes) else x
    return conn

def init_db():
    if os.path.exists(DB_PATH):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(trips)")
        columns = [column[1] for column in cursor.fetchall()]
        if "is_deleted" not in columns:
            cursor.execute("ALTER TABLE trips ADD COLUMN is_deleted INTEGER DEFAULT 0")
        if "manifest_image" not in columns:
            cursor.execute("ALTER TABLE trips ADD COLUMN manifest_image TEXT DEFAULT NULL")
        
        cursor.execute("UPDATE trips SET waste_type='عامة' WHERE TRIM(waste_type)='عامه'")
        cursor.execute("UPDATE trips SET waste_type='مخلفات عامة' WHERE TRIM(waste_type) IN ('مخلفات عامه', 'مخللفات عامه', 'مخلغاتعامه')")
        cursor.execute("INSERT OR IGNORE INTO wastes (name) VALUES ('عامة')")
        cursor.execute("DELETE FROM wastes WHERE TRIM(name)='عامه'")
        
        conn.commit()
        conn.close()

init_db()

@st.cache_data(ttl=60)
def load_data():
    if not os.path.exists(DB_PATH):
        st.error("⚠️ لم يتم العثور على قاعدة البيانات! يرجى التأكد من وجود ملف trips_db.db.")
        return pd.DataFrame(), pd.DataFrame(), [], [], [], [], [], []

    conn = get_db_connection()
    full_df = pd.read_sql_query("SELECT * FROM trips ORDER BY id ASC", conn)
    conn.close()

    if "is_deleted" not in full_df.columns:
        full_df["is_deleted"] = 0
    if "manifest_image" not in full_df.columns:
        full_df["manifest_image"] = None

    full_df["is_deleted"] = full_df["is_deleted"].fillna(0).astype(int)

    def process_df(input_df):
        if input_df.empty:
            return pd.DataFrame()
        
        proc = input_df.copy()
        proc["db_id"] = proc["id"]
        if "original_id" in proc.columns:
            proc["الرقم"] = proc["original_id"]
        else:
            proc["الرقم"] = proc["id"]

        proc = proc.rename(columns={
            "company": "اسم الشركة",
            "day": "اليوم",
            "date": "التاريخ",
            "waste_type": "المخلفه",
            "driver": "السائق",
            "plate": "رقم اللوحة",
            "quantity": "كمية المخلفات",
            "equipment": "المعدة",
            "amount": "سعر الرحلة",
            "driver_fee": "مبلغ السائق",
            "receipt": "السند",
            "station": "محطة الاتلاف",
            "notes": "الملاحظات",
            "month": "الشهر"
        })

        proc["سعر_الرحلة_رقم"] = proc["سعر الرحلة"].apply(lambda x: parse_num(x, 0.0))
        proc["مبلغ_السائق_رقم"] = proc["مبلغ السائق"].apply(lambda x: parse_num(x, 15.0))

        proc["سعر الرحلة"] = proc["سعر_الرحلة_رقم"].apply(lambda x: f"{int(x)}" if x > 0 else "0")
        proc["مبلغ السائق"] = proc["مبلغ_السائق_رقم"].apply(lambda x: f"{int(x)}" if x > 0 else "15")

        string_cols = ["اسم الشركة", "اليوم", "المخلفه", "السائق", "رقم اللوحة", 
                       "كمية المخلفات", "المعدة", "السند", "محطة الاتلاف", "الملاحظات", "الشهر"]
        for col in string_cols:
            if col in proc.columns:
                proc[col] = proc[col].apply(sanitize_text)

        if "المخلفه" in proc.columns:
            proc["المخلفه"] = proc["المخلفه"].replace({"عامه": "عامة", "مخللفات عامه": "مخلفات عامة", "مخلغاتعامه": "مخلفات عامة", "مخلفات عامه": "مخلفات عامة"})

        proc["التاريخ_dt"] = pd.to_datetime(proc["التاريخ"], format="%d/%m/%Y", errors="coerce")
        proc["التاريخ"] = proc["التاريخ_dt"].dt.date
        proc["السنة"] = proc["التاريخ_dt"].dt.year.fillna(0).astype(int).astype(str).replace("0", "غير محدد")

        return proc

    active_df = process_df(full_df[full_df["is_deleted"] == 0])
    trash_df = process_df(full_df[full_df["is_deleted"] == 1])

    conn = get_db_connection()
    def fetch_list_from_db(table_name):
        res_db = pd.read_sql_query(f"SELECT name FROM {table_name} ORDER BY name ASC", conn)
        return [sanitize_text(x) for x in res_db["name"].dropna().tolist() if sanitize_text(x)]

    companies_list = fetch_list_from_db("companies")
    wastes_list = [w for w in fetch_list_from_db("wastes") if w != "عامه"]
    if "عامة" not in wastes_list:
        wastes_list.append("عامة")
    wastes_list = sorted(list(set(wastes_list)))

    drivers_list = fetch_list_from_db("drivers")
    equipments_list = fetch_list_from_db("equipments")
    stations_list = fetch_list_from_db("stations")
    plates_list = fetch_list_from_db("plates")
    conn.close()

    return active_df, trash_df, companies_list, wastes_list, drivers_list, equipments_list, stations_list, plates_list

(df, trash_df, companies_list, wastes_list, drivers_list, equipments_list, stations_list, plates_list) = load_data()

REVERSED_ORDERED_COLS = [
    "الملاحظات", "محطة الاتلاف", "السند", "مبلغ السائق", "سعر الرحلة", "المعدة",
    "كمية المخلفات", "رقم اللوحة", "السائق", "المخلفه", "التاريخ", "اليوم", "اسم الشركة", "الرقم"
]
VALID_ALL_COLS = [c for c in REVERSED_ORDERED_COLS if c in df.columns]

def format_df_for_grid(input_df):
    formatted = input_df.copy()
    for col in VALID_ALL_COLS:
        if col in formatted.columns and col != "التاريخ":
            formatted[col] = formatted[col].apply(align_right)
    return formatted

def convert_df_to_excel(df_to_export, cols_order):
    output = io.BytesIO()
    export_df = df_to_export.copy()
    valid_cols = [c for c in cols_order if c in export_df.columns]
    export_df = export_df[valid_cols]

    for col in export_df.columns:
        if col == "التاريخ":
            export_df[col] = pd.to_datetime(export_df[col]).dt.strftime("%d/%m/%Y")
        else:
            export_df[col] = export_df[col].apply(lambda x: str(x).replace("\u200F", "").strip() if pd.notna(x) else "")

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        export_df.to_excel(writer, index=False, sheet_name="الرحلات")
    return output.getvalue()

def generate_custom_print_html(data_df, chosen_cols, title_text):
    base_cols = [c for c in REVERSED_ORDERED_COLS if c in chosen_cols]

    html_cols = "".join([f"<th style='padding:8px; border:1px solid #000; background-color:#1F4E78; color:white; font-size:14px;'>{col}</th>" for col in base_cols])
    
    rows_html = ""
    for _, row in data_df.iterrows():
        cells = ""
        for col in base_cols:
            if col == "التاريخ" and pd.notna(row[col]):
                val_str = pd.to_datetime(row[col]).strftime("%d/%m/%Y")
            else:
                val_str = str(row[col]).replace(chr(8207), '').strip() if col in row and sanitize_text(row[col]) else '-'
            cells += f"<td style='padding:6px; border:1px solid #000; text-align:center; font-size:13px;'>{val_str}</td>"
        rows_html += f"<tr>{cells}</tr>"

    total_trips = len(data_df)
    total_amount = data_df['سعر_الرحلة_رقم'].sum() if 'سعر_الرحلة_رقم' in data_df.columns else 0.0
    total_driver_fee = data_df['مبلغ_السائق_رقم'].sum() if 'مبلغ_السائق_رقم' in data_df.columns else 0.0

    total_cells = ""
    for col in base_cols:
        if col == "الرقم":
            total_cells += f"<td style='padding:8px; border:1px solid #000; background-color:#e9ecef; font-weight:bold;'>الإجمالي ({total_trips} رحلة)</td>"
        elif col == "سعر الرحلة":
            total_cells += f"<td style='padding:8px; border:1px solid #000; background-color:#e9ecef; font-weight:bold;'>{total_amount:,.2f} ريال</td>"
        elif col == "مبلغ السائق":
            total_cells += f"<td style='padding:8px; border:1px solid #000; background-color:#e9ecef; font-weight:bold;'>{total_driver_fee:,.2f} ريال</td>"
        else:
            total_cells += "<td style='padding:8px; border:1px solid #000; background-color:#e9ecef;'>-</td>"

    footer_html = f"<tr style='background-color:#e9ecef; font-weight:bold;'>{total_cells}</tr>"

    return f"""
    <!DOCTYPE html>
    <html dir="rtl" lang="ar">
    <head>
        <meta charset="utf-8"><title>{title_text}</title>
        <style>
            body {{ font-family: 'Segoe UI', Tahoma, sans-serif; direction: rtl; text-align: right; padding: 15px; }}
            h2 {{ text-align: center; color: #1F4E78; margin-bottom: 15px; }}
            table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
            th, td {{ border: 1px solid #000; padding: 6px; text-align: center; }}
            @media print {{ .no-print {{ display: none !important; }} }}
        </style>
    </head>
    <body>
        <h2>{title_text}</h2>
        <table>
            <thead><tr>{html_cols}</tr></thead>
            <tbody>
                {rows_html}
                {footer_html}
            </tbody>
        </table>
        <script>
            window.onload = function() {{
                window.print();
            }};
            window.onafterprint = function() {{
                window.parent.document.querySelectorAll('iframe[height="0"]').forEach(el => el.remove());
            }};
        </script>
    </body>
    </html>"""

def generate_drivers_grouped_pdf_html(data_df, title_text):
    if data_df.empty:
        return "<h3 style='text-align:center;'>لا توجد بيانات متاحة لعرض التقرير</h3>"

    grouped = data_df.groupby("السائق", sort=True)
    total_all_trips = len(data_df)
    total_all_driver_fees = data_df["مبلغ_السائق_رقم"].sum() if "مبلغ_السائق_رقم" in data_df.columns else 0.0

    sections_html = ""
    global_row_counter = 1

    for driver_name, group in grouped:
        d_name_str = sanitize_text(driver_name) if sanitize_text(driver_name) else "سائق غير محدد"
        d_trips_count = len(group)
        d_total_fee = group["مبلغ_السائق_رقم"].sum() if "مبلغ_السائق_رقم" in group.columns else 0.0

        rows_html = ""
        for _, row in group.iterrows():
            company_name = sanitize_text(row.get("اسم الشركة", "-"))
            fee_val = row.get("مبلغ السائق", "15")

            rows_html += f"""
            <tr>
                <td style="padding: 1.5px 3px; border: 1px solid #cbd5e1; text-align: center;">{global_row_counter}</td>
                <td style="padding: 1.5px 3px; border: 1px solid #cbd5e1; text-align: center;">{d_name_str}</td>
                <td style="padding: 1.5px 3px; border: 1px solid #cbd5e1; text-align: center;">{company_name}</td>
                <td style="padding: 1.5px 3px; border: 1px solid #cbd5e1; text-align: center; font-weight: bold; color: #1f4e78;">{fee_val} ريال</td>
            </tr>
            """
            global_row_counter += 1

        sections_html += f"""
        <div style="margin-bottom: 4px;">
            <div style="background-color: #1f4e78; color: white; padding: 2px 6px; font-size: 10px; font-weight: bold; border-radius: 3px 3px 0 0; display: flex; justify-content: space-between;">
                <span>🚚 السائق: {d_name_str}</span>
                <span>(عدد الرحلات: {d_trips_count})</span>
            </div>
            <table style="width: 100%; border-collapse: collapse; font-size: 9.5px;">
                <thead>
                    <tr style="background-color: #f1f5f9; color: #334155;">
                        <th style="padding: 2px 4px; border: 1px solid #cbd5e1; width: 8%;">الرقم</th>
                        <th style="padding: 2px 4px; border: 1px solid #cbd5e1; width: 32%;">اسم السائق</th>
                        <th style="padding: 2px 4px; border: 1px solid #cbd5e1; width: 42%;">الشركة</th>
                        <th style="padding: 2px 4px; border: 1px solid #cbd5e1; width: 18%;">مبلغ السائق</th>
                    </tr>
                </thead>
                <tbody>
                    {rows_html}
                    <tr style="background-color: #e2e8f0; font-weight: bold; color: #0f172a;">
                        <td colspan="2" style="padding: 2px 6px; border: 1px solid #94a3b8; text-align: right;">
                            📌 إجمالي رحلات ({d_name_str}): <span style="color:#0284c7;">{d_trips_count} رحلة</span>
                        </td>
                        <td style="padding: 2px 4px; border: 1px solid #94a3b8; text-align: center;">مجموع المستحقات:</td>
                        <td style="padding: 2px 4px; border: 1px solid #94a3b8; text-align: center; color: #16a34a; font-size: 10.5px;">
                            {d_total_fee:,.2f} ريال
                        </td>
                    </tr>
                </tbody>
            </table>
        </div>
        """

    return f"""
    <!DOCTYPE html>
    <html dir="rtl" lang="ar">
    <head>
        <meta charset="utf-8">
        <title>{title_text}</title>
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
            @page {{
                size: A4 portrait;
                margin: 4mm 6mm;
            }}
            * {{
                box-sizing: border-box;
            }}
            html, body {{
                margin: 0 !important;
                padding: 0 !important;
                font-family: 'Cairo', 'Segoe UI', Tahoma, sans-serif;
                direction: rtl;
                text-align: right;
                background-color: #ffffff;
                color: #1e293b;
            }}
            .header-box {{
                text-align: center;
                border-bottom: 2px solid #1f4e78;
                padding-bottom: 2px;
                margin-bottom: 5px;
            }}
            .header-box h2 {{ margin: 0; color: #1f4e78; font-size: 13px; font-weight: 800; }}
            .header-box p {{ margin: 1px 0 0 0; color: #64748b; font-size: 9px; font-weight: 600; }}
            
            table {{
                page-break-inside: auto;
            }}
            tr {{
                page-break-inside: avoid;
                page-break-after: auto;
            }}
            thead {{
                display: table-header-group;
            }}

            .summary-box {{
                background: linear-gradient(135deg, #1f4e78 0%, #2c3e50 100%);
                color: white;
                padding: 3px 8px;
                border-radius: 3px;
                margin-top: 5px;
                display: flex;
                justify-content: space-around;
                align-items: center;
                font-size: 11px;
                font-weight: bold;
                border-right: 4px solid #00b4d8;
                page-break-inside: avoid;
            }}
            .sign-section {{
                margin-top: 8px;
                display: flex;
                justify-content: space-between;
                padding: 0 20px;
                page-break-inside: avoid;
            }}
            .sign-box {{ text-align: center; font-size: 9px; font-weight: 700; color: #475569; }}
            .sign-line {{ margin-top: 12px; width: 100px; border-top: 1px dashed #94a3b8; }}
        </style>
    </head>
    <body>
        <div class="header-box">
            <h2>{title_text}</h2>
            <p>تقرير تجميعي تفصيلي لرحلات السائقين مع سطر الإجمالي والمستحقات المالية</p>
        </div>

        {sections_html}

        <div class="summary-box">
            <div>🚚 إجمالي الرحلات: <span style="color: #38ef7d; font-size: 12px; margin-right: 3px;">{total_all_trips}</span> رحلة</div>
            <div>💳 مجموع المستحقات: <span style="color: #38ef7d; font-size: 12px; margin-right: 3px;">{total_all_driver_fees:,.2f}</span> ريال</div>
        </div>

        <div class="sign-section">
            <div class="sign-box">
                <div>إعداد المشرف الميداني</div>
                <div class="sign-line"></div>
            </div>
            <div class="sign-box">
                <div>المراجعة والتدقيق المالي</div>
                <div class="sign-line"></div>
            </div>
            <div class="sign-box">
                <div>اعتماد الإدارة العامة</div>
                <div class="sign-line"></div>
            </div>
        </div>

        <script>
            window.onload = function() {{
                window.print();
            }};
            window.onafterprint = function() {{
                window.parent.document.querySelectorAll('iframe[height="0"]').forEach(el => el.remove());
            }};
        </script>
    </body>
    </html>
    """

def generate_drivers_summary_signature_pdf_html(data_df, title_text):
    if data_df.empty:
        return "<h3 style='text-align:center;'>لا توجد بيانات متاحة لعرض التقرير</h3>"

    summary_df = data_df.groupby("السائق", as_index=False).agg(
        عدد_الرحلات=("الرقم", "count"),
        إجمالي_المبلغ=("مبلغ_السائق_رقم", "sum")
    ).sort_values(by="السائق", ascending=True)

    total_all_trips = summary_df["عدد_الرحلات"].sum()
    total_all_fees = summary_df["إجمالي_المبلغ"].sum()

    rows_html = ""
    for idx, row in enumerate(summary_df.itertuples(), 1):
        d_name = sanitize_text(row.السائق) if sanitize_text(row.السائق) else "سائق غير محدد"
        trips_cnt = row.عدد_الرحلات
        fee_sum = row.إجمالي_المبلغ

        rows_html += f"""
        <tr>
            <td style="padding: 8px; border: 1px solid #000; text-align: center; font-weight: bold;">{idx}</td>
            <td style="padding: 8px; border: 1px solid #000; text-align: center; font-weight: 700; font-size: 14px;">{d_name}</td>
            <td style="padding: 8px; border: 1px solid #000; text-align: center; font-weight: bold; color: #1f4e78; font-size: 14px;">{trips_cnt}</td>
            <td style="padding: 8px; border: 1px solid #000; text-align: center; font-weight: bold; color: #16a34a; font-size: 14px;">{fee_sum:,.2f} ريال</td>
            <td style="padding: 8px; border: 1px solid #000; text-align: center; width: 25%;"></td>
        </tr>
        """

    return f"""
    <!DOCTYPE html>
    <html dir="rtl" lang="ar">
    <head>
        <meta charset="utf-8">
        <title>{title_text}</title>
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
            @page {{
                size: A4 portrait;
                margin: 10mm;
            }}
            * {{
                box-sizing: border-box;
            }}
            html, body {{
                margin: 0 !important;
                padding: 0 !important;
                font-family: 'Cairo', 'Segoe UI', Tahoma, sans-serif;
                direction: rtl;
                text-align: right;
                background-color: #ffffff;
                color: #000000;
            }}
            .header-box {{
                text-align: center;
                border-bottom: 2px solid #1f4e78;
                padding-bottom: 8px;
                margin-bottom: 15px;
            }}
            .header-box h2 {{ margin: 0; color: #1f4e78; font-size: 18px; font-weight: 800; }}
            .header-box p {{ margin: 4px 0 0 0; color: #475569; font-size: 12px; font-weight: 600; }}
            table {{
                width: 100%;
                border-collapse: collapse;
                margin-top: 10px;
            }}
            th {{
                background-color: #1f4e78;
                color: white;
                padding: 10px;
                border: 1px solid #000;
                font-size: 14px;
                font-weight: 700;
                text-align: center;
            }}
            .total-row {{
                background-color: #e2e8f0;
                font-weight: 800;
                font-size: 15px;
            }}
            .sign-section {{
                margin-top: 30px;
                display: flex;
                justify-content: space-between;
                padding: 0 30px;
                page-break-inside: avoid;
            }}
            .sign-box {{ text-align: center; font-size: 12px; font-weight: 700; color: #1e293b; }}
            .sign-line {{ margin-top: 30px; width: 140px; border-top: 1px dashed #64748b; }}
        </style>
    </head>
    <body>
        <div class="header-box">
            <h2>{title_text}</h2>
            <p>كشف تسليم واستلام مستحقات السائقين</p>
        </div>

        <table>
            <thead>
                <tr>
                    <th style="width: 8%;">الرقم</th>
                    <th style="width: 32%;">السائق</th>
                    <th style="width: 15%;">عدد الرحلات</th>
                    <th style="width: 20%;">المبلغ</th>
                    <th style="width: 25%;">التوقيع</th>
                </tr>
            </thead>
            <tbody>
                {rows_html}
                <tr class="total-row">
                    <td colspan="2" style="padding: 10px; border: 1px solid #000; text-align: center;">الإجمالي الكلي</td>
                    <td style="padding: 10px; border: 1px solid #000; text-align: center; color: #1f4e78;">{total_all_trips} رحلة</td>
                    <td style="padding: 10px; border: 1px solid #000; text-align: center; color: #16a34a;">{total_all_fees:,.2f} ريال</td>
                    <td style="padding: 10px; border: 1px solid #000; text-align: center;">-</td>
                </tr>
            </tbody>
        </table>

        <div class="sign-section">
            <div class="sign-box">
                <div>إعداد المحاسب</div>
                <div class="sign-line"></div>
            </div>
            <div class="sign-box">
                <div>المراجعة والتدقيق</div>
                <div class="sign-line"></div>
            </div>
            <div class="sign-box">
                <div>اعتماد الإدارة</div>
                <div class="sign-line"></div>
            </div>
        </div>

        <script>
            window.onload = function() {{
                window.print();
            }};
            window.onafterprint = function() {{
                window.parent.document.querySelectorAll('iframe[height="0"]').forEach(el => el.remove());
            }};
        </script>
    </body>
    </html>
    """

st.sidebar.title("🚚 إدارة أسطول الرحلات")
st.sidebar.caption(f"👤 مرحباً بك: **{st.session_state.get('user_name', 'المدير')}**")

if st.sidebar.button("🔒 تسجيل الخروج", use_container_width=True):
    st.session_state["logged_in"] = False
    st.rerun()

st.sidebar.markdown("---")

def clear_active_actions():
    st.session_state["selected_trip_id"] = None
    st.session_state["confirm_delete_id"] = None
    st.session_state["confirm_del_item"] = None
    st.session_state["editor_key_version"] = st.session_state.get("editor_key_version", 0) + 1

menu = st.sidebar.radio(
    "القائمة الرئيسية:",
    [
        "📊 لوحة التحكم الإحصائية",
        "➕ إضافة رحلة جديدة",
        "📄 التقرير اليومي التلقائي",
        "🏢 تقارير الشركات",
        "🏢 تقارير الشركات المفصلة",
        "🚚 تقارير السائقين",
        "📂 قاعدة البيانات الموحدة",
        "🗑️ سلة المحذوفات",
        "⚙️ إدارة القوائم (إضافة/حذف)",
    ],
    on_change=clear_active_actions
)

AUTO_CONTAINER_GRID_CONFIG = {
    "db_id": None,
    "📋 تفاصيل الرحلة": st.column_config.CheckboxColumn("📋 تفاصيل الرحلة", help="اضغط لتحديد الرحلة وفتح تفاصيلها", default=False, width=105),
    "الرقم": st.column_config.TextColumn("الرقم", width=55),
    "اسم الشركة": st.column_config.TextColumn("اسم الشركة", width=140),
    "اليوم": st.column_config.TextColumn("اليوم", width=70),
    "التاريخ": st.column_config.DateColumn("التاريخ", format="DD/MM/YYYY", width=110),
    "المخلفه": st.column_config.TextColumn("المخلفه", width=80),
    "السائق": st.column_config.TextColumn("السائق", width=105),
    "رقم اللوحة": st.column_config.TextColumn("رقم اللوحة", width=95),
    "كمية المخلفات": st.column_config.TextColumn("كمية المخلفات", width=85),
    "المعدة": st.column_config.TextColumn("المعدة", width=125),
    "سعر الرحلة": st.column_config.TextColumn("سعر الرحلة", width=75),
    "مبلغ السائق": st.column_config.TextColumn("مبلغ السائق", width=75),
    "السند": st.column_config.TextColumn("السند", width=65),
    "محطة الاتلاف": st.column_config.TextColumn("محطة الاتلاف", width=110),
    "الملاحظات": st.column_config.TextColumn("الملاحظات", width=130),
}

raw_years = [y for y in df["السنة"].dropna().unique() if y != "غير محدد"]
avail_years = ["الكل"] + sorted(raw_years, reverse=True)

if menu == "📊 لوحة التحكم الإحصائية":
    st.title("📊 لوحة التحكم الشاملة لعمليات أسطول الرحلات")
    st.markdown("---")

    col_yr, col_mo = st.columns(2)
    with col_yr:
        selected_dash_year = st.selectbox("📅 اختر العام:", avail_years, key="dash_year_select")

    if selected_dash_year != "الكل":
        year_filtered_df = df[df["السنة"] == selected_dash_year]
    else:
        year_filtered_df = df

    avail_months_dash = ["الكل"] + [m for m in list(ARABIC_MONTHS.values()) if m in year_filtered_df["الشهر"].dropna().unique()]

    with col_mo:
        selected_dash_month = st.selectbox("🗓️ اختر الشهر:", avail_months_dash, key="dash_month_select")

    dash_df = year_filtered_df.copy()
    if selected_dash_month != "الكل":
        dash_df = dash_df[dash_df["الشهر"] == selected_dash_month]

    st.markdown("---")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
            <div class="metric-card">
                <div class="metric-title">🚚 إجمالي عدد الرحلات</div>
                <div class="metric-value">{len(dash_df):,}</div>
            </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
            <div class="metric-card metric-card-green">
                <div class="metric-title">💰 إجمالي إيرادات الرحلات</div>
                <div class="metric-value">{dash_df['سعر_الرحلة_رقم'].sum():,.2f} ريال</div>
            </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
            <div class="metric-card metric-card-orange">
                <div class="metric-title">💳 إجمالي مستحقات السائقين</div>
                <div class="metric-value">{dash_df['مبلغ_السائق_رقم'].sum():,.2f} ريال</div>
            </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
            <div class="metric-card metric-card-purple">
                <div class="metric-title">🏢 الشركات / السائقين</div>
                <div class="metric-value">{dash_df['اسم الشركة'].nunique()} / {dash_df['السائق'].nunique()}</div>
            </div>
        """, unsafe_allow_html=True)

    st.markdown("---")

    r1_c1, r1_c2 = st.columns(2)
    with r1_c1:
        st.subheader("📅 عدد الرحلات حسب الأشهر")
        monthly = dash_df["الشهر"].value_counts().reset_index()
        monthly.columns = ["الشهر", "عدد الرحلات"]
        monthly["الشهر_عرض"] = monthly["الشهر"].apply(fix_ar_text)
        
        fig_m = px.bar(
            monthly, 
            x="الشهر_عرض", 
            y="عدد الرحلات", 
            text_auto=True, 
            color="عدد الرحلات", 
            color_continuous_scale="Blues",
            labels={"الشهر_عرض": "الشهر", "عدد الرحلات": "عدد الرحلات"}
        )
        fig_m.update_xaxes(type="category")
        st.plotly_chart(fig_m, use_container_width=True)

    with r1_c2:
        st.subheader("♻️ توزيع أنواع المخلفات")
        waste = dash_df["المخلفه"].value_counts().reset_index()
        waste.columns = ["نوع المخلفة", "العدد"]
        waste["نوع_المخلفة_عرض"] = waste["نوع المخلفة"].apply(fix_ar_text)
        
        fig_w = px.pie(waste, names="نوع_المخلفة_عرض", values="العدد", hole=0.3)
        st.plotly_chart(fig_w, use_container_width=True)

    st.markdown("---")

    st.subheader("🏢 توزيع الرحلات حسب الشركات")
    comp = dash_df["اسم الشركة"].value_counts().reset_index()
    comp.columns = ["الشركة", "عدد الرحلات"]
    comp["الشركة_عرض"] = comp["الشركة"].apply(fix_ar_text)
    comp = comp.sort_values(by="عدد الرحلات", ascending=True)

    chart_height = max(550, len(comp) * 28)

    fig_c = px.bar(
        comp, 
        y="الشركة_عرض", 
        x="عدد الرحلات", 
        text="عدد الرحلات", 
        orientation="h",
        color="عدد الرحلات", 
        color_continuous_scale="Viridis",
        labels={"الشركة_عرض": "اسم الشركة", "عدد الرحلات": "عدد الرحلات"}
    )
    fig_c.update_traces(textposition='outside')
    fig_c.update_layout(
        height=chart_height,
        margin=dict(l=220, r=40, t=20, b=40),
        yaxis={'categoryorder': 'total ascending', 'title': 'اسم الشركة', 'automargin': True},
        xaxis={'title': 'عدد الرحلات'}
    )
    st.plotly_chart(fig_c, use_container_width=True)

    st.markdown("---")

    st.subheader("👨‍✈️ أكثر السائقين تنفيذ للرحلات")
    driv = dash_df["السائق"].value_counts().head(10).reset_index()
    driv.columns = ["السائق", "عدد الرحلات"]
    driv["السائق_عرض"] = driv["السائق"].apply(fix_ar_text)
    
    fig_d = px.bar(
        driv, 
        x="السائق_عرض", 
        y="عدد الرحلات", 
        text_auto=True, 
        color="عدد الرحلات", 
        color_continuous_scale="Teal",
        labels={"السائق_عرض": "السائقين", "عدد الرحلات": "عدد الرحلات"}
    )
    fig_d.update_layout(
        xaxis={'title': 'السائقين', 'automargin': True},
        yaxis={'title': 'عدد الرحلات'}
    )
    st.plotly_chart(fig_d, use_container_width=True)

elif menu == "➕ إضافة رحلة جديدة":
    st.title("➕ تسجيل رحلة جديدة في قاعدة البيانات")
    st.markdown("---")

    next_id = int(pd.to_numeric(df["الرقم"], errors="coerce").max() + 1) if not df.empty else 1

    col_date1, col_date2 = st.columns(2)
    with col_date1:
        date_input = st.date_input("📅 التاريخ (تلقائي تاريخ اليوم):", datetime.now(), key="trip_date")

    day_name_en = date_input.strftime("%A")
    calculated_day = ARABIC_DAYS.get(day_name_en, "غير محدد")

    with col_date2:
        st.text_input("📆 اليوم (يتغير تلقائياً):", value=calculated_day, disabled=True)

    opt_companies = ["اختر اسم الشركة..."] + companies_list
    opt_drivers = ["اختر اسم السائق..."] + drivers_list
    opt_wastes = ["اختر نوع المخلفة..."] + wastes_list
    opt_plates = ["اختر رقم اللوحة..."] + plates_list
    opt_equipments = ["اختر نوع المعدة..."] + equipments_list
    opt_stations = ["اختر محطة الاتلاف..."] + stations_list

    form_ver = st.session_state.get("add_form_version", 0)

    with st.form(f"add_trip_main_form_{form_ver}"):
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            st.number_input("الرقم (تلقائي):", value=next_id, disabled=True)
            company_input = st.selectbox("اسم الشركة *", opt_companies, index=0)
        with col_b:
            driver_input = st.selectbox("اسم السائق *", opt_drivers, index=0)
            plate_input = st.selectbox("رقم اللوحة / السيارة *", opt_plates, index=0)
        with col_c:
            waste_input = st.selectbox("نوع المخلفة *", opt_wastes, index=0)
            equipment_input = st.selectbox("المعدة *", opt_equipments, index=0)

        col_r1, col_r2, col_r3 = st.columns(3)
        with col_r1:
            receipt_input = st.text_input("رقم السند * (إجباري)", placeholder="ادخل رقم السند هنا...")
        with col_r2:
            quantity_input = st.text_input("كمية المخلفات:", placeholder="مثال: 7 طن أو 30 يارده")
        with col_r3:
            amount_input = st.number_input("سعر الرحلة (ريال):", min_value=0, value=400, step=50)

        col_s1, col_s2, col_s3 = st.columns(3)
        with col_s1:
            driver_fee_input = st.number_input("مبلغ السائق (ريال):", min_value=0, value=15, step=5)
        with col_s2:
            station_input = st.selectbox("محطة الاتلاف / المردم *", opt_stations, index=0)
        with col_s3:
            notes_input = st.text_input("الملاحظات:", placeholder="أي ملاحظات إضافية...")

        manifest_file = st.file_uploader("📎 إرفاق صورة المانفست (Manifest):", type=["png", "jpg", "jpeg", "pdf"])

        submit_trip = st.form_submit_button("💾 حفظ الرحلة الجديدة")

        if submit_trip:
            missing_fields = []
            if company_input == "اختر اسم الشركة...": missing_fields.append("اسم الشركة")
            if driver_input == "اختر اسم السائق...": missing_fields.append("اسم السائق")
            if waste_input == "اختر نوع المخلفة...": missing_fields.append("نوع المخلفة")
            if plate_input == "اختر رقم اللوحة...": missing_fields.append("رقم اللوحة")
            if equipment_input == "اختر نوع المعدة...": missing_fields.append("المعدة")
            if station_input == "اختر محطة الاتلاف...": missing_fields.append("محطة الاتلاف")
            if not receipt_input or not receipt_input.strip(): missing_fields.append("رقم السند (إجباري)")

            if missing_fields:
                st.error(f"⚠️ **تنبيه:** تعذر حفظ الرحلة! يرجى إكمال البيانات التالية: ({' - '.join(missing_fields)})")
            else:
                saved_manifest_path = None
                if manifest_file is not None:
                    file_ext = os.path.splitext(manifest_file.name)[1]
                    file_name = f"manifest_{next_id}_{int(time.time())}{file_ext}"
                    saved_manifest_path = os.path.join(UPLOAD_FOLDER, file_name)
                    with open(saved_manifest_path, "wb") as f:
                        f.write(manifest_file.getbuffer())

                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO trips (original_id, company, day, date, waste_type, driver, plate, quantity, equipment, amount, driver_fee, receipt, station, notes, month, is_deleted, manifest_image)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """, (
                    next_id, sanitize_text(company_input), sanitize_text(calculated_day), date_input.strftime("%d/%m/%Y"),
                    sanitize_text(waste_input), sanitize_text(driver_input), sanitize_text(plate_input),
                    sanitize_text(quantity_input), sanitize_text(equipment_input), amount_input, driver_fee_input,
                    sanitize_text(receipt_input), sanitize_text(station_input),
                    sanitize_text(notes_input) if notes_input and sanitize_text(notes_input) else None,
                    ARABIC_MONTHS[date_input.month], saved_manifest_path
                ))
                conn.commit()
                conn.close()

                st.session_state["add_form_version"] = form_ver + 1

                st.toast("✅ تم إضافة الرحلة وحفظها بنجاح!", icon="🎉")
                st.cache_data.clear()
                st.rerun()

elif menu == "📄 التقرير اليومي التلقائي":
    st.title("📄 مولد تقرير العمليات اليومي التلقائي")
    st.markdown("---")

    rep_date_input = st.date_input("📅 اختر تاريخ التقرير:", datetime.now(), key="daily_rep_date")
    target_date_str = rep_date_input.strftime("%d/%m/%Y")
    arabic_day = ARABIC_DAYS.get(rep_date_input.strftime("%A"), "غير محدد")

    daily_trips = df[(df["التاريخ_dt"].dt.strftime("%d/%m/%Y") == target_date_str) & (~df["اسم الشركة"].astype(str).str.strip().isin(EXCLUDED_COMPANIES))].copy()
    total_daily_trips = len(daily_trips)

    if rep_date_input == datetime.now().date():
        now_time = datetime.now().strftime("%I:%M").lstrip("0")
        period = "مساءً" if datetime.now().hour >= 12 else "صباحاً"
        time_text = f" (تمام الساعة {now_time} {period})"
    else:
        time_text = ""

    st.info(f"📊 **عدد الرحلات المشمولة:** {total_daily_trips} رحلة")

    if st.button("🚀 توليد التقرير اليومي الفوري", type="primary", use_container_width=True):
        operations_text = ""
        for idx, (_, row) in enumerate(daily_trips.iterrows(), 1):
            ordinal_name = NUMBER_TO_ARABIC_ORDINAL.get(idx, f"الـ {idx}")
            details = f"عملية نقل/استبدال ({row.get('المعدة', 'حاوية')})"
            if pd.notna(row.get("كمية المخلفات")) and sanitize_text(row.get("كمية المخلفات")):
                details += f" بمقاس/كمية ({row.get('كمية المخلفات')})"
            details += f" لنفايات ({row.get('المخلفه', 'نفايات')})"
            if pd.notna(row.get("الملاحظات")) and sanitize_text(row.get("الملاحظات")):
                details += f" - {row.get('الملاحظات')}"

            operations_text += f" العملية {ordinal_name}    ©\n   وهي عبارة عن {details} لصالح شركة ({row.get('اسم الشركة')})، وقد نفذت العملية بواسطة السائق ({row.get('السائق')}).\n\n"

        report_template = f"""بسم الله الرحمن الرحيم

السادة بشركة برق الشمال للخدمات البيئية..... 
السلام عليكم ورحمة الله تعالى وبركاته، أسعد الله أمسيتكم وطابت أوقاتكم ودمتم آمنين في حلكم وترحالكم....

أما بعد..  
نفيد سيادتكم عبر هذه النافذة لنعرب عن تقرير عملياتنا المنجزة خلال هذا اليوم وبهذا الإشعار الذي يوافق يوم {arabic_day} / {target_date_str} م{time_text} - والتي أُجريت خلال هذا اليوم وبفضل الله قد نفذنا عدد ({total_daily_trips}) عمليات وكانت على النحو التالي: 👇

{operations_text}= = =
وهذا توضيح منا لمجريات عملياتنا لهذا اليوم، ونأمل بأن نكون قد قدمنا في هذا التقرير معلومات دقيقة وموثقة لمجريات سير العمليات بمقر ومباني شركة برق الشمال للخدمات البيئية.

© ودمتم في أمان الله وحفظه ©

مع خالص التحايا... 
عمليات شركة برق الشمال للخدمات البيئية...."""
        st.code(report_template, language="text")

elif menu == "🏢 تقارير الشركات":
    st.title("🏢 تقرير رحلات وعمليات الشركات")
    st.markdown("---")

    avail_companies = ["الكل"] + companies_list

    c_f1, c_f2, c_f3 = st.columns(3)
    with c_f1:
        selected_company = st.selectbox("🏢 اختر اسم الشركة:", avail_companies)
    with c_f2:
        selected_comp_year = st.selectbox("📅 اختر العام:", avail_years, key="comp_year_select")

    if selected_comp_year != "الكل":
        comp_year_df = df[df["السنة"] == selected_comp_year]
    else:
        comp_year_df = df

    avail_months_comp = ["الكل"] + [m for m in list(ARABIC_MONTHS.values()) if m in comp_year_df["الشهر"].dropna().unique()]

    with c_f3:
        selected_month = st.selectbox("🗓️ اختر الشهر:", avail_months_comp, key="comp_month_select")

    filtered_df = df.copy()
    if selected_company != "الكل":
        filtered_df = filtered_df[filtered_df["اسم الشركة"] == selected_company]
    if selected_comp_year != "الكل":
        filtered_df = filtered_df[filtered_df["السنة"] == selected_comp_year]
    if selected_month != "الكل":
        filtered_df = filtered_df[filtered_df["الشهر"] == selected_month]

    st.markdown("---")
    m1, m2 = st.columns(2)
    with m1:
        st.markdown(f"""
            <div class="metric-card">
                <div class="metric-title">📌 إجمالي عدد الرحلات</div>
                <div class="metric-value">{len(filtered_df):,} رحلة</div>
            </div>
        """, unsafe_allow_html=True)
    with m2:
        st.markdown(f"""
            <div class="metric-card metric-card-green">
                <div class="metric-title">💰 إجمالي إيرادات الرحلات</div>
                <div class="metric-value">{filtered_df['سعر_الرحلة_رقم'].sum():,.2f} ريال</div>
            </div>
        """, unsafe_allow_html=True)
    st.markdown("---")

    col_sort_btn, col_sort_space = st.columns([2, 5])
    with col_sort_btn:
        sort_label = "📅 التاريخ: من الأقدم للأحدث ⬆️" if st.session_state["sort_date_asc_comp"] else "📅 التاريخ: من الأحدث للأقدم ⬇️"
        if st.button(sort_label, key="toggle_sort_comp", use_container_width=True):
            st.session_state["sort_date_asc_comp"] = not st.session_state["sort_date_asc_comp"]
            st.rerun()

    filtered_df = filtered_df.sort_values(by="التاريخ_dt", ascending=st.session_state["sort_date_asc_comp"])
    filtered_df = filtered_df.reset_index(drop=True)
    filtered_df["الرقم"] = range(1, len(filtered_df) + 1)

    st.markdown("🎯 **تخصيص الحقول المطلوبة في التقرير والطباعة والتصدير:**")
    selected_cols = st.multiselect(
        "اختر الحقول التي ترغب بإظهارها وطباعتها وتصديرها فقط:",
        options=VALID_ALL_COLS,
        default=VALID_ALL_COLS,
    )

    if not selected_cols:
        st.warning("يرجى اختيار حقل واحد على الأقل للعرض والطباعة والتصدير.")
    else:
        ordered_selected = [c for c in REVERSED_ORDERED_COLS if c in selected_cols]

        formatted_comp_df = format_df_for_grid(filtered_df[ordered_selected])
        st.markdown('<div class="table-scroll-wrapper"><div class="table-scroll-inner">', unsafe_allow_html=True)
        st.dataframe(
            formatted_comp_df,
            hide_index=True,
            height=480,
            column_config=AUTO_CONTAINER_GRID_CONFIG
        )
        st.markdown('</div></div>', unsafe_allow_html=True)

        col_p1, col_p2 = st.columns(2)
        with col_p1:
            btn_print_comp = st.button("🖨️ طباعة التقرير / حفظ كـ PDF", use_container_width=True)
            if btn_print_comp:
                year_title = f"عام: {selected_comp_year}" if selected_comp_year != "الكل" else ""
                report_title = f"تقرير رحلات شركة: ({selected_company}) - {year_title} - شهر: ({selected_month})"
                print_code = generate_custom_print_html(filtered_df, ordered_selected, report_title)
                st.components.v1.html(print_code, height=0, scrolling=False)

        with col_p2:
            excel_data = convert_df_to_excel(filtered_df, ordered_selected)
            st.download_button(
                label="📥 تصدير التقرير الحالي إلى Excel",
                data=excel_data,
                file_name=f"Company_Report_{selected_company}_{selected_comp_year}_{selected_month}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )

elif menu == "🏢 تقارير الشركات المفصلة":
    st.title("🏢 تقارير الشركات المفصلة (الشركة / السنة / نوع المخلفة)")
    st.markdown("---")

    avail_companies = ["الكل"] + companies_list
    avail_wastes_filter = ["الكل"] + wastes_list

    f1, f2, f3, f4 = st.columns(4)
    with f1:
        sel_comp = st.selectbox("🏢 الشركة:", avail_companies, key="detailed_comp")
    with f2:
        sel_year = st.selectbox("📅 السنة:", avail_years, key="detailed_year")
    with f3:
        sel_waste = st.selectbox("♻️ نوع المخلفة:", avail_wastes_filter, key="detailed_waste")

    temp_filtered = df.copy()
    if sel_comp != "الكل":
        temp_filtered = temp_filtered[temp_filtered["اسم الشركة"] == sel_comp]
    if sel_year != "الكل":
        temp_filtered = temp_filtered[temp_filtered["السنة"] == sel_year]
    if sel_waste != "الكل":
        temp_filtered = temp_filtered[temp_filtered["المخلفه"] == sel_waste]

    avail_months_detailed = ["الكل"] + [m for m in list(ARABIC_MONTHS.values()) if m in temp_filtered["الشهر"].dropna().unique()]

    with f4:
        sel_month = st.selectbox("🗓️ الشهر (اختياري):", avail_months_detailed, key="detailed_month")

    if sel_month != "الكل":
        temp_filtered = temp_filtered[temp_filtered["الشهر"] == sel_month]

    st.markdown("---")
    m_c1, m_c2, m_c3 = st.columns(3)
    with m_c1:
        st.markdown(f"""
            <div class="metric-card">
                <div class="metric-title">🚚 إجمالي الرحلات المحددة</div>
                <div class="metric-value">{len(temp_filtered):,} رحلة</div>
            </div>
        """, unsafe_allow_html=True)
    with m_c2:
        st.markdown(f"""
            <div class="metric-card metric-card-green">
                <div class="metric-title">💰 إجمالي إيرادات الرحلات</div>
                <div class="metric-value">{temp_filtered['سعر_الرحلة_رقم'].sum():,.2f} ريال</div>
            </div>
        """, unsafe_allow_html=True)
    with m_c3:
        st.markdown(f"""
            <div class="metric-card metric-card-orange">
                <div class="metric-title">💳 إجمالي مستحقات السائقين</div>
                <div class="metric-value">{temp_filtered['مبلغ_السائق_رقم'].sum():,.2f} ريال</div>
            </div>
        """, unsafe_allow_html=True)
    st.markdown("---")

    col_sort_btn_det, col_sort_space_det = st.columns([2, 5])
    with col_sort_btn_det:
        sort_label_det = "📅 التاريخ: من الأقدم للأحدث ⬆️" if st.session_state["sort_date_asc_det"] else "📅 التاريخ: من الأحدث للأقدم ⬇️"
        if st.button(sort_label_det, key="toggle_sort_det", use_container_width=True):
            st.session_state["sort_date_asc_det"] = not st.session_state["sort_date_asc_det"]
            st.rerun()

    temp_filtered = temp_filtered.sort_values(by="التاريخ_dt", ascending=st.session_state["sort_date_asc_det"])
    temp_filtered = temp_filtered.reset_index(drop=True)
    temp_filtered["الرقم"] = range(1, len(temp_filtered) + 1)

    st.markdown("🎯 **تخصيص الحقول المطلوبة في التقرير المفصل:**")
    selected_cols_det = st.multiselect(
        "اختر الحقول التي ترغب بإظهارها وطباعتها وتصديرها:",
        options=VALID_ALL_COLS,
        default=VALID_ALL_COLS,
        key="ms_detailed_comp",
    )

    if not selected_cols_det:
        st.warning("يرجى اختيار حقل واحد على الأقل للعرض.")
    else:
        ordered_selected_det = [c for c in REVERSED_ORDERED_COLS if c in selected_cols_det]

        formatted_det_df = format_df_for_grid(temp_filtered[ordered_selected_det])
        st.markdown('<div class="table-scroll-wrapper"><div class="table-scroll-inner">', unsafe_allow_html=True)
        st.dataframe(
            formatted_det_df,
            hide_index=True,
            height=480,
            column_config=AUTO_CONTAINER_GRID_CONFIG
        )
        st.markdown('</div></div>', unsafe_allow_html=True)

        col_det_p1, col_det_p2 = st.columns(2)
        with col_det_p1:
            btn_print_det = st.button("🖨️ طباعة التقرير المفصل / حفظ كـ PDF", use_container_width=True)
            if btn_print_det:
                rep_title = f"تقرير مفصل لشركة: ({sel_comp}) - سنة: ({sel_year}) - مخلفات: ({sel_waste}) - شهر: ({sel_month})"
                print_code_det = generate_custom_print_html(temp_filtered, ordered_selected_det, rep_title)
                st.components.v1.html(print_code_det, height=0, scrolling=False)

        with col_det_p2:
            excel_data_det = convert_df_to_excel(temp_filtered, ordered_selected_det)
            st.download_button(
                label="📥 تصدير التقرير المفصل إلى Excel",
                data=excel_data_det,
                file_name=f"Detailed_Report_{sel_comp}_{sel_year}_{sel_waste}_{sel_month}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )

elif menu == "🚚 تقارير السائقين":
    st.title("🚚 تقرير رحلات حركة السائقين")
    st.markdown("---")

    avail_drivers = ["الكل"] + [d for d in drivers_list if d not in EXCLUDED_DRIVERS]

    d_f1, d_f2, d_f3 = st.columns(3)
    with d_f1:
        selected_driver = st.selectbox("🚚 اختر اسم السائق:", avail_drivers)
    with d_f2:
        selected_driver_year = st.selectbox("📅 اختر العام:", avail_years, key="driver_year_select")

    if selected_driver_year != "الكل":
        driver_year_df = df[df["السنة"] == selected_driver_year]
    else:
        driver_year_df = df

    driver_year_df = driver_year_df[~driver_year_df["السائق"].isin(EXCLUDED_DRIVERS)]
    avail_months_d = ["الكل"] + [m for m in list(ARABIC_MONTHS.values()) if m in driver_year_df["الشهر"].dropna().unique()]

    with d_f3:
        selected_month_d = st.selectbox("🗓️ اختر الشهر:", avail_months_d, key="driver_month_select")

    filtered_driv = df.copy()
    filtered_driv = filtered_driv[~filtered_driv["السائق"].isin(EXCLUDED_DRIVERS)]

    if selected_driver != "الكل":
        filtered_driv = filtered_driv[filtered_driv["السائق"] == selected_driver]
    if selected_driver_year != "الكل":
        filtered_driv = filtered_driv[filtered_driv["السنة"] == selected_driver_year]
    if selected_month_d != "الكل":
        filtered_driv = filtered_driv[filtered_driv["الشهر"] == selected_month_d]

    total_driver_trips = len(filtered_driv)
    total_trip_income = filtered_driv['سعر_الرحلة_رقم'].sum() if not filtered_driv.empty else 0.0
    total_driver_payout = filtered_driv['مبلغ_السائق_رقم'].sum() if not filtered_driv.empty else 0.0

    st.markdown("---")
    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown(f"""
            <div class="metric-card">
                <div class="metric-title">🚚 إجمالي عدد رحلات السائقين</div>
                <div class="metric-value">{total_driver_trips:,} رحلة</div>
            </div>
        """, unsafe_allow_html=True)
    with s2:
        st.markdown(f"""
            <div class="metric-card metric-card-green">
                <div class="metric-title">💵 إجمالي إيرادات الرحلات</div>
                <div class="metric-value">{total_trip_income:,.2f} ريال</div>
            </div>
        """, unsafe_allow_html=True)
    with s3:
        st.markdown(f"""
            <div class="metric-card metric-card-orange">
                <div class="metric-title">💳 إجمالي مستحقات السائقين</div>
                <div class="metric-value">{total_driver_payout:,.2f} ريال</div>
            </div>
        """, unsafe_allow_html=True)
    st.markdown("---")

    col_sort_btn_drv, col_sort_space_drv = st.columns([2, 5])
    with col_sort_btn_drv:
        sort_label_drv = "📅 التاريخ: من الأقدم للأحدث ⬆️" if st.session_state["sort_date_asc_driver"] else "📅 التاريخ: من الأحدث للأقدم ⬇️"
        if st.button(sort_label_drv, key="toggle_sort_driver", use_container_width=True):
            st.session_state["sort_date_asc_driver"] = not st.session_state["sort_date_asc_driver"]
            st.rerun()

    filtered_driv = filtered_driv.sort_values(by=["السائق", "التاريخ_dt"], ascending=[True, st.session_state["sort_date_asc_driver"]])
    filtered_driv = filtered_driv.reset_index(drop=True)
    filtered_driv["الرقم"] = range(1, len(filtered_driv) + 1)

    col_btn_simple, col_btn_grouped, col_btn_single, col_btn_excel = st.columns([1.4, 1.5, 1.1, 1])

    with col_btn_simple:
        btn_print_simple = st.button("📋 كشف مبسط للتوقيع / PDF", type="primary", use_container_width=True)
        if btn_print_simple:
            year_title_d = f"عام: {selected_driver_year}" if selected_driver_year != "الكل" else ""
            rep_simple_title = f"كشف مستحقات السائقين - {year_title_d} - شهر: ({selected_month_d})"
            simple_html_code = generate_drivers_summary_signature_pdf_html(filtered_driv, rep_simple_title)
            st.components.v1.html(simple_html_code, height=0, scrolling=False)

    with col_btn_grouped:
        btn_print_grouped = st.button("📑 تقرير تفصيلي مجمع / PDF", use_container_width=True)
        if btn_print_grouped:
            year_title_d = f"عام: {selected_driver_year}" if selected_driver_year != "الكل" else ""
            rep_grouped_title = f"تقرير حركة ومستحقات السائقين المجمع - {year_title_d} - شهر: ({selected_month_d})"
            grouped_html_code = generate_drivers_grouped_pdf_html(filtered_driv, rep_grouped_title)
            st.components.v1.html(grouped_html_code, height=0, scrolling=False)

    with col_btn_single:
        btn_print_driver = st.button("🖨️ طباعة الجدول / PDF", use_container_width=True)

    with col_btn_excel:
        excel_data_d = convert_df_to_excel(filtered_driv, REVERSED_ORDERED_COLS)
        st.download_button(
            label="📥 تصدير Excel",
            data=excel_data_d,
            file_name=f"Driver_Report_{selected_driver}_{selected_driver_year}_{selected_month_d}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )

    st.markdown("---")
    st.markdown("🎯 **تخصيص الحقول المطلوبة في التقرير والطباعة المباشرة:**")
    selected_cols_d = st.multiselect(
        "اختر الحقول التي ترغب بإظهارها وطباعتها وتصديرها فقط:",
        options=VALID_ALL_COLS,
        default=VALID_ALL_COLS,
        key="ms_driver",
    )

    if not selected_cols_d:
        st.warning("يرجى اختيار حقل واحد على الأقل للعرض والطباعة والتصدير.")
    else:
        ordered_selected_d = [c for c in REVERSED_ORDERED_COLS if c in selected_cols_d]

        formatted_driv_df = format_df_for_grid(filtered_driv[ordered_selected_d])
        st.markdown('<div class="table-scroll-wrapper"><div class="table-scroll-inner">', unsafe_allow_html=True)
        st.dataframe(
            formatted_driv_df,
            hide_index=True,
            height=480,
            column_config=AUTO_CONTAINER_GRID_CONFIG
        )
        st.markdown('</div></div>', unsafe_allow_html=True)

        st.markdown(f"""
            <div style="background-color: #f1f5f9; padding: 12px 18px; border-radius: 8px; border-right: 5px solid #1f4e78; margin-top: 10px; margin-bottom: 20px;">
                <span style="font-size: 15px; font-weight: bold; color: #1f4e78;">📌 إجمالي الرحلات المعروضة: </span>
                <span style="font-size: 16px; font-weight: 800; color: #0284c7;">{total_driver_trips:,} رحلة</span>
                &nbsp;&nbsp;|&nbsp;&nbsp;
                <span style="font-size: 15px; font-weight: bold; color: #1f4e78;">إجمالي مستحقات السائقين: </span>
                <span style="font-size: 16px; font-weight: 800; color: #16a34a;">{total_driver_payout:,.2f} ريال</span>
            </div>
        """, unsafe_allow_html=True)

        if btn_print_driver:
            year_title_d = f"عام: {selected_driver_year}" if selected_driver_year != "الكل" else ""
            report_title = f"تقرير حركة السائق: ({selected_driver}) - {year_title_d} - شهر: ({selected_month_d})"
            print_code = generate_custom_print_html(filtered_driv, ordered_selected_d, report_title)
            st.components.v1.html(print_code, height=0, scrolling=False)

elif menu == "📂 قاعدة البيانات الموحدة":
    st.markdown("<h1 style='text-align: right !important; color: #1f4e78; margin-top: 0 !important; padding-top: 0 !important;'>📂 قاعدة البيانات الموحدة لجميع الرحلات</h1>", unsafe_allow_html=True)
    st.markdown("---")

    valid_dates = df["التاريخ_dt"].dropna()
    min_date = valid_dates.min().date() if not valid_dates.empty else datetime.now().date()
    max_date = valid_dates.max().date() if not valid_dates.empty else datetime.now().date()

    col_s_box, col_date_range, col_s_btn = st.columns([2, 2, 1])
    
    with col_s_box:
        search_term = st.text_input("🔍 بحث سريع (شركة، سائق، لوحة...):")

    with col_date_range:
        date_range = st.date_input(
            "📅 تصفية حسب الفترة الزمنيّة (من - إلى):",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
            key="db_date_range_filter"
        )

    df_db_show = df.copy()

    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_d, end_d = date_range
        df_db_show = df_db_show[
            (df_db_show["التاريخ_dt"].dt.date >= start_d) & 
            (df_db_show["التاريخ_dt"].dt.date <= end_d)
        ]

    if search_term and search_term.strip():
        mask = df_db_show[VALID_ALL_COLS].astype(str).apply(lambda row: row.str.contains(search_term, case=False)).any(axis=1)
        df_db_show = df_db_show[mask]

    with col_s_btn:
        st.write("")
        st.write("")
        excel_db = convert_df_to_excel(df_db_show, REVERSED_ORDERED_COLS)
        st.download_button(
            label="📥 تصدير البيانات إلى Excel",
            data=excel_db,
            file_name=f"Trips_Export_{datetime.now().strftime('%Y%m%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )

    st.markdown("---")

    card_col1, card_col2, card_col3 = st.columns(3)
    with card_col1:
        st.markdown(f"""
            <div class="metric-card">
                <div class="metric-title">📋 عدد السجلات الحالية</div>
                <div class="metric-value">{len(df_db_show):,} سجلاً</div>
            </div>
        """, unsafe_allow_html=True)
    with card_col2:
        st.markdown(f"""
            <div class="metric-card metric-card-green">
                <div class="metric-title">💰 إجمالي إيرادات السجلات المعروضة</div>
                <div class="metric-value">{df_db_show['سعر_الرحلة_رقم'].sum():,.2f} ريال</div>
            </div>
        """, unsafe_allow_html=True)
    with card_col3:
        st.markdown(f"""
            <div class="metric-card metric-card-orange">
                <div class="metric-title">💳 إجمالي مستحقات السائقين</div>
                <div class="metric-value">{df_db_show['مبلغ_السائق_رقم'].sum():,.2f} ريال</div>
            </div>
        """, unsafe_allow_html=True)

    st.markdown("---")

    col_sort_btn_db, col_sort_space_db = st.columns([2, 5])
    with col_sort_btn_db:
        sort_label_db = "📅 التاريخ: من الأقدم للأحدث ⬆️" if st.session_state["sort_date_asc_db"] else "📅 التاريخ: من الأحدث للأقدم ⬇️"
        if st.button(sort_label_db, key="toggle_sort_db", use_container_width=True):
            st.session_state["sort_date_asc_db"] = not st.session_state["sort_date_asc_db"]
            st.rerun()

    df_db_show = df_db_show.sort_values(by="التاريخ_dt", ascending=st.session_state["sort_date_asc_db"])
    df_db_show = df_db_show.reset_index(drop=True)
    df_db_show["الرقم"] = range(1, len(df_db_show) + 1)

    is_viewing_details = ("selected_trip_id" in st.session_state and st.session_state["selected_trip_id"] is not None)

    if is_viewing_details:
        target_db_id = st.session_state["selected_trip_id"]
        target_rows = df[df["db_id"].astype(str) == str(target_db_id)]

        if not target_rows.empty:
            row_data = target_rows.iloc[0]

            with st.container():
                st.markdown(f"""
                    <div style="background-color: #f8fafc; border: 2px solid #1f4e78; border-radius: 10px; padding: 15px 20px; margin-bottom: 20px; text-align: right !important; direction: rtl !important;">
                        <h3 style="color: #1f4e78; margin: 0; text-align: right !important;">📋 تفاصيل الرحلة لشركة: {row_data['اسم الشركة']} (الرقم: {row_data['الرقم']})</h3>
                    </div>
                """, unsafe_allow_html=True)

                curr_date_val = datetime.now()
                if pd.notna(row_data.get("التاريخ_dt")):
                    curr_date_val = row_data["التاريخ_dt"]

                with st.form(f"details_trip_form_{target_db_id}"):
                    e_date_col1, e_date_col2 = st.columns(2)
                    with e_date_col1:
                        e_date_input = st.date_input("📅 التاريخ:", value=curr_date_val)
                    
                    e_day_name_en = e_date_input.strftime("%A")
                    e_calculated_day = ARABIC_DAYS.get(e_day_name_en, "غير محدد")
                    
                    with e_date_col2:
                        st.text_input("📆 اليوم (يتغير تلقائياً):", value=e_calculated_day, disabled=True)

                    e_col1, e_col2, e_col3 = st.columns(3)
                    with e_col1:
                        e_comp = st.selectbox("اسم الشركة:", companies_list, index=companies_list.index(sanitize_text(row_data["اسم الشركة"])) if sanitize_text(row_data["اسم الشركة"]) in companies_list else 0)
                        e_driver = st.selectbox("السائق:", drivers_list, index=drivers_list.index(sanitize_text(row_data["السائق"])) if sanitize_text(row_data["السائق"]) in drivers_list else 0)
                        
                        curr_waste = sanitize_text(row_data["المخلفه"])
                        if curr_waste == "عامه":
                            curr_waste = "عامة"
                        w_index = wastes_list.index(curr_waste) if curr_waste in wastes_list else 0
                        e_waste = st.selectbox("نوع المخلفة:", wastes_list, index=w_index)
                    with e_col2:
                        e_plate = st.selectbox("رقم اللوحة:", plates_list, index=plates_list.index(sanitize_text(row_data["رقم اللوحة"])) if sanitize_text(row_data["رقم اللوحة"]) in plates_list else 0)
                        e_qty = st.text_input("الكمية:", value=sanitize_text(row_data["كمية المخلفات"]))
                        e_equip = st.selectbox("المعدة:", equipments_list, index=equipments_list.index(sanitize_text(row_data["المعدة"])) if sanitize_text(row_data["المعدة"]) in equipments_list else 0)
                    with e_col3:
                        e_amount = st.number_input("سعر الرحلة (ريال):", min_value=0.0, value=parse_num(row_data["سعر الرحلة"], 0.0), step=50.0)
                        e_driver_fee = st.number_input("مبلغ السائق (ريال):", min_value=0.0, value=parse_num(row_data["مبلغ السائق"], 15.0), step=5.0)
                        e_receipt = st.text_input("السند:", value=sanitize_text(row_data["السند"]))
                        e_station = st.selectbox("محطة الاتلاف:", stations_list, index=stations_list.index(sanitize_text(row_data["محطة الاتلاف"])) if sanitize_text(row_data["محطة الاتلاف"]) in stations_list else 0)

                    e_notes = st.text_input("الملاحظات:", value=sanitize_text(row_data["الملاحظات"]))

                    new_manifest_upload = st.file_uploader("📎 استبدال أو رفع صورة مانفست جديدة:", type=["png", "jpg", "jpeg", "pdf"], key=f"up_dt_{target_db_id}")

                    btn_c1, btn_c2 = st.columns(2)
                    submit_edit = btn_c1.form_submit_button("💾 حفظ تعديلات الرحلة", use_container_width=True)
                    close_details = btn_c2.form_submit_button("❌ إغلاق نافذة التفاصيل", use_container_width=True)

                    if submit_edit:
                        formatted_e_date = e_date_input.strftime("%d/%m/%Y")
                        extracted_e_month = ARABIC_MONTHS[e_date_input.month]
                        final_manifest_path = row_data.get("manifest_image")

                        if new_manifest_upload is not None:
                            file_ext = os.path.splitext(new_manifest_upload.name)[1]
                            file_name = f"manifest_{target_db_id}_{int(time.time())}{file_ext}"
                            final_manifest_path = os.path.join(UPLOAD_FOLDER, file_name)
                            with open(final_manifest_path, "wb") as f:
                                f.write(new_manifest_upload.getbuffer())

                        conn = get_db_connection()
                        cursor = conn.cursor()
                        cursor.execute("""
                            UPDATE trips SET 
                            company=?, day=?, date=?, waste_type=?, driver=?, plate=?, quantity=?, equipment=?, amount=?, driver_fee=?, receipt=?, station=?, notes=?, month=?, manifest_image=?
                            WHERE id=?
                        """, (
                            sanitize_text(e_comp), sanitize_text(e_calculated_day), formatted_e_date, sanitize_text(e_waste), sanitize_text(e_driver),
                            sanitize_text(e_plate), sanitize_text(e_qty), sanitize_text(e_equip), e_amount, e_driver_fee, sanitize_text(e_receipt), sanitize_text(e_station),
                            sanitize_text(e_notes) if e_notes else None, extracted_e_month, final_manifest_path, target_db_id
                        ))
                        conn.commit()
                        conn.close()

                        clear_active_actions()
                        st.toast("✅ تم حفظ تعديلات الرحلة بنجاح!", icon="💾")
                        st.cache_data.clear()
                        st.rerun()

                    if close_details:
                        clear_active_actions()
                        st.rerun()

                st.markdown("---")

                real_manifest_path = resolve_file_path(row_data.get("manifest_image"))

                if real_manifest_path:
                    try:
                        with open(real_manifest_path, "rb") as mf:
                            file_bytes = mf.read()
                        
                        is_pdf = real_manifest_path.lower().endswith(".pdf")
                        m_mime = "application/pdf" if is_pdf else "image/jpeg"
                        b64_file = base64.b64encode(file_bytes).decode("utf-8")
                        data_url = f"data:{m_mime};base64,{b64_file}"

                        st.markdown("<h5 style='text-align: right !important; color: #1f4e78;'>📎 مستند المانفست المرفق:</h5>", unsafe_allow_html=True)
                        
                        st.markdown(
                            f'<div style="text-align: right !important;"><a href="{data_url}" target="_blank" style="display:inline-block; padding:8px 18px; background-color:#1f4e78; color:white; text-decoration:none; border-radius:6px; font-weight:bold; margin-bottom:12px;">🔗 فتح المانفست في علامة تبويب جديدة</a></div>',
                            unsafe_allow_html=True
                        )

                        if is_pdf:
                            pdf_display = f'<iframe src="{data_url}" width="100%" height="600" style="border:1px solid #cbd5e1; border-radius:8px;"></iframe>'
                            st.markdown(pdf_display, unsafe_allow_html=True)
                        else:
                            st.image(file_bytes, caption="معاينة المانفست المرفق", width=550)
                    except Exception as err:
                        st.error(f"حدث خطأ أثناء فتح الملف: {err}")
                else:
                    st.info("ℹ️ لا يوجد مانفست مرفق لهذه الرحلة حالياً. يمكنك رفع ملف جديد أعلاه.")

                st.markdown("---")

                del_c1, del_c2 = st.columns([1.5, 4])
                with del_c1:
                    if st.button("🗑️ نقل هذه الرحلة إلى سلة المحذوفات", type="secondary", use_container_width=True):
                        st.session_state["confirm_delete_id"] = str(target_db_id)

                if st.session_state.get("confirm_delete_id") == str(target_db_id):
                    st.warning("⚠️ هل أنت متأكد من رغبتك في نقل هذه الرحلة إلى سلة المحذوفات؟")
                    col_del_y, col_del_n = st.columns(2)
                    if col_del_y.button("✅ نعم، تأكيد النقل إلى السلة"):
                        conn = get_db_connection()
                        cursor = conn.cursor()
                        cursor.execute("UPDATE trips SET is_deleted=1 WHERE id=?", (target_db_id,))
                        conn.commit()
                        conn.close()

                        clear_active_actions()
                        st.toast("🗑️ تم نقل الرحلة إلى سلة المحذوفات بنجاح!", icon="📥")
                        st.cache_data.clear()
                        st.rerun()

                    if col_del_n.button("❌ تراجع وإلغاء الحذف"):
                        st.session_state["confirm_delete_id"] = None
                        st.rerun()
                st.markdown("---")
        else:
            clear_active_actions()

    else:
        df_db_show["📋 تفاصيل الرحلة"] = False

        st_display_db = ["db_id", "📋 تفاصيل الرحلة"] + REVERSED_ORDERED_COLS

        editor_key = f"data_editor_db_{st.session_state.get('editor_key_version', 0)}"

        formatted_db_df = format_df_for_grid(df_db_show[st_display_db])

        st.markdown('<div class="table-scroll-wrapper"><div class="table-scroll-inner">', unsafe_allow_html=True)
        edited_db = st.data_editor(
            formatted_db_df,
            hide_index=True,
            height=480,
            key=editor_key,
            column_config=AUTO_CONTAINER_GRID_CONFIG,
            disabled=REVERSED_ORDERED_COLS
        )
        st.markdown('</div></div>', unsafe_allow_html=True)

        selected_rows = edited_db[edited_db["📋 تفاصيل الرحلة"] == True]

        if not selected_rows.empty:
            st.session_state["selected_trip_id"] = str(selected_rows.iloc[0]["db_id"])
            st.rerun()

elif menu == "🗑️ سلة المحذوفات":
    st.title("🗑️ سلة المحذوفات (استرداد وحذف نهائي)")
    st.markdown("---")

    if trash_df.empty:
        st.info("✨ سلة المحذوفات فارغة حالياً! لا توجد سجلات محذوفة.")
    else:
        st.warning(f"📋 يوجد حالياً **({len(trash_df)})** سجلات داخل سلة المحذوفات.")

        col_t1, col_t2 = st.columns([2, 6])
        with col_t1:
            if st.button("🧹 إفراغ سلة المحذوفات بالكامل", type="primary", use_container_width=True):
                st.session_state["confirm_empty_trash"] = True

        if st.session_state.get("confirm_empty_trash", False):
            st.error("🚨 **تنبيه هام:** هل أنت متأكد من حذف جميع العناصر الموجودة بالسلة **نهائياً**؟ لا يمكن التراجع عن هذه الخطوة.")
            c_tr_yes, c_tr_no = st.columns(2)
            if c_tr_yes.button("✅ نعم، إفراغ السلة نهائياً"):
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("DELETE FROM trips WHERE is_deleted=1")
                conn.commit()
                conn.close()

                st.session_state["confirm_empty_trash"] = False
                st.toast("🔥 تم إفراغ سلة المحذوفات بنجاح!", icon="💥")
                st.cache_data.clear()
                st.rerun()

            if c_tr_no.button("❌ إلغاء والتراجع"):
                st.session_state["confirm_empty_trash"] = False
                st.rerun()

        st.markdown("---")

        trash_df["🔄 استرداد"] = False
        trash_df["❌ حذف نهائي"] = False

        st_display_trash = ["db_id", "🔄 استرداد", "❌ حذف نهائي"] + REVERSED_ORDERED_COLS

        trash_editor_key = f"trash_data_editor_{st.session_state.get('trash_key_ver', 0)}"

        formatted_trash_df = format_df_for_grid(trash_df[st_display_trash])
        st.markdown('<div class="table-scroll-wrapper"><div class="table-scroll-inner">', unsafe_allow_html=True)
        edited_trash = st.data_editor(
            formatted_trash_df,
            hide_index=True,
            height=480,
            key=trash_editor_key,
            column_config=AUTO_CONTAINER_GRID_CONFIG,
            disabled=REVERSED_ORDERED_COLS
        )
        st.markdown('</div></div>', unsafe_allow_html=True)

        restore_rows = edited_trash[edited_trash["🔄 استرداد"] == True]
        perm_del_rows = edited_trash[edited_trash["❌ حذف نهائي"] == True]

        if not restore_rows.empty:
            res_id = str(restore_rows.iloc[0]["db_id"]).replace("\u200F", "").strip()
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("UPDATE trips SET is_deleted=0 WHERE id=?", (res_id,))
            conn.commit()
            conn.close()

            st.session_state["trash_key_ver"] = st.session_state.get("trash_key_ver", 0) + 1
            st.toast("✅ تم استرداد السجل وإعادته لقاعدة البيانات الموحدة بنجاح!", icon="🔄")
            st.cache_data.clear()
            st.rerun()

        if not perm_del_rows.empty:
            perm_id = str(perm_del_rows.iloc[0]["db_id"]).replace("\u200F", "").strip()
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM trips WHERE id=?", (perm_id,))
            conn.commit()
            conn.close()

            st.session_state["trash_key_ver"] = st.session_state.get("trash_key_ver", 0) + 1
            st.toast("🔥 تم حذف السجل نهائياً من قاعدة البيانات!", icon="🗑️")
            st.cache_data.clear()
            st.rerun()

elif menu == "⚙️ إدارة القوائم (إضافة/حذف)":
    st.title("⚙️ إدارة القوائم المنسدلة (شركة / نفايات / سائق / معدة / مردم / سيارة)")
    st.markdown("---")

    tab_add, tab_del = st.tabs(["➕ إضافة عنصر جديد", "🗑️ حذف عنصر من القوائم"])

    with tab_add:
        c1, c2, c3, c4, c5, c6 = st.columns(6)

        def add_item_to_db(table_name, item_value):
            cleaned = sanitize_text(item_value)
            if cleaned:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute(f"INSERT OR IGNORE INTO {table_name} (name) VALUES (?)", (cleaned,))
                conn.commit()
                conn.close()
                st.toast("✅ تم الإضافة بنجاح!")
                st.cache_data.clear()
                st.rerun()

        with c1:
            st.subheader("🏢 شركة جديدة")
            new_comp = st.text_input("اسم الشركة:", key="nc")
            if st.button("حفظ الشركة"): add_item_to_db("companies", new_comp)

        with c2:
            st.subheader("♻️ نوع نفايات")
            new_waste = st.text_input("نوع النفايات:", key="nw")
            if st.button("حفظ النفايات"): 
                cleaned_w = sanitize_text(new_waste)
                if cleaned_w == "عامه":
                    cleaned_w = "عامة"
                add_item_to_db("wastes", cleaned_w)

        with c3:
            st.subheader("🚚 سائق جديد")
            new_driv = st.text_input("اسم السائق:", key="nd")
            if st.button("حفظ السائق"): add_item_to_db("drivers", sanitize_text(new_driv))

        with c4:
            st.subheader("🚜 معدة جديدة")
            new_eq = st.text_input("اسم المعدة:", key="ne")
            if st.button("حفظ المعدة"): add_item_to_db("equipments", new_eq)

        with c5:
            st.subheader("🏞️ مردم / محطة")
            new_st = st.text_input("اسم المردم:", key="ns")
            if st.button("حفظ المردم"): add_item_to_db("stations", new_st)

        with c6:
            st.subheader("🚘 سيارة / لوحة")
            new_pl = st.text_input("رقم اللوحة:", key="np")
            if st.button("حفظ السيارة"): add_item_to_db("plates", new_pl)

    with tab_del:
        st.subheader("🗑️ إزالة عنصر من القوائم المنسدلة")
        list_type = st.selectbox(
            "اختر نوع القائمة المراد حذف عنصر منها:",
            ["الشركات", "أنواع النفايات / المخلفات", "السائقين", "المعدات", "المحطات", "السيارات"],
        )

        items_map = {
            "الشركات": (companies_list, "companies"),
            "أنواع النفايات / المخلفات": (wastes_list, "wastes"),
            "السائقين": (drivers_list, "drivers"),
            "المعدات": (equipments_list, "equipments"),
            "المحطات": (stations_list, "stations"),
            "السيارات": (plates_list, "plates"),
        }

        items, table_name = items_map[list_type]

        if items:
            item_to_delete = st.selectbox(f"اختر العنصر المراد حذفه من قائمة ({list_type}):", items)
            
            if st.button("❌ حذف العنصر المحدد"):
                st.session_state["confirm_del_item"] = item_to_delete
                st.session_state["confirm_del_table"] = table_name

            if "confirm_del_item" in st.session_state and st.session_state["confirm_del_item"] == item_to_delete:
                st.warning(f"⚠️ هل أنت برغبتك متأكد من حذف '{item_to_delete}' من قائمة {list_type}؟")
                c_del_yes, c_del_no = st.columns(2)
                if c_del_yes.button("✅ نعم، تأكيد الحذف"):
                    conn = get_db_connection()
                    cursor = conn.cursor()
                    cursor.execute(f"DELETE FROM {table_name} WHERE name=?", (item_to_delete,))
                    conn.commit()
                    conn.close()

                    st.session_state["confirm_del_item"] = None
                    st.toast(f"✅ تم حذف '{item_to_delete}' بنجاح!", icon="🗑️")
                    st.cache_data.clear()
                    st.rerun()
                if c_del_no.button("❌ إلغاء والتراجع"):
                    st.session_state["confirm_del_item"] = None
                    st.rerun()
        else:
            st.info("لا توجد عناصر متاحة للحذف في هذه القائمة.")