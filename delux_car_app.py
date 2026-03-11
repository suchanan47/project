import os
import shutil
import sys
import shlex
import random
import string
import re
import sqlite3
import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, filedialog, ttk
from PIL import Image, ImageTk, ImageDraw, ImageFont
from datetime import datetime, timedelta
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle
import json
import bcrypt
from tkcalendar import Calendar
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# Import สำหรับสร้างกราฟ
import matplotlib.pyplot as plt
import pandas as pd
import matplotlib
# ใช้ 'Agg' backend สำหรับการบันทึกไฟล์ (ไม่แสดงผลบนหน้าจอ)
matplotlib.use('Agg') 
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


# ----------------- CONFIG -----------------
DB_FILE = "database/delux_car.db"
IMAGES_DIR = "images"
PROFILE_DIR = "profile_pics"
DOCUMENTS_DIR = "user_docs" # 💡 [สำคัญ] โฟลเดอร์สำหรับเอกสารผู้ใช้
SESSION_FILE = "session.json"
ASSETS_DIR = "assets"
COMPANY_ADDRESS = "123 Delux Tower, Bangkok, 10110"
COMPANY_TAX_ID = "1234567890123"
THAI_FONT_NAME = "THSarabunNew"
THAI_FONT_PATH = os.path.join(ASSETS_DIR, "THSarabunNew.ttf")
FALLBACK_FONT = "Helvetica" # ฟอนต์สำรอง

# ปรับธีม Dark/Gold
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

COLOR_BG = "#0f172a"        # พื้นหลังหลัก (Dark Slate Blue)
COLOR_SIDEBAR = "#1e293b"   # พื้นหลัง Sidebar
COLOR_PRIMARY = "#f59e0b"   # สีไฮไลท์/ทอง (Amber)
COLOR_HOVER = "#d97706"     # สี Hover (Darker Amber)
COLOR_ACCENT = "#3b82f6"    # ฟ้าเสริม
TEXT_COLOR = "#f8fafc"      # ข้อความสีขาวนวล

# ตรวจสอบและสร้างโฟลเดอร์ที่จำเป็น
for d in (os.path.dirname(DB_FILE) or ".", IMAGES_DIR, PROFILE_DIR, DOCUMENTS_DIR, ASSETS_DIR): 
    if d and not os.path.exists(d):
        os.makedirs(d, exist_ok=True)

DEFAULT_IMAGE_PATH = os.path.join(IMAGES_DIR, "default_car.png")
# ตรวจสอบและสร้างภาพเริ่มต้น
if not os.path.exists(DEFAULT_IMAGE_PATH):
    try:
        img = Image.new("RGBA", (800, 500), (40, 40, 40))
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("arial.ttf", 40)
        except IOError:
            font = ImageFont.load_default()
            
        bbox = draw.textbbox((0, 0), "No Image", font=font) 
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        x = (800 - w) / 2
        y = (500 - h) / 2
        
        draw.text((x, y), "No Image", fill=(180, 180, 180), font=font)
        img.save(DEFAULT_IMAGE_PATH)
    except Exception as e:
        print(f"Warning: Could not create default image. Error: {e}")


# ----------------- FONT REGISTRATION (GLOBAL SCOPE) -----------------
CURRENT_PDF_FONT = THAI_FONT_NAME
if os.path.exists(THAI_FONT_PATH):
    try:
        # 💡 ลงทะเบียนฟอนต์ภาษาไทยใน Global Scope
        pdfmetrics.registerFont(TTFont(THAI_FONT_NAME, THAI_FONT_PATH))
        CURRENT_PDF_FONT = THAI_FONT_NAME
    except Exception as e:
        print(f"Warning: Failed to register Thai font ({THAI_FONT_PATH}). Using {FALLBACK_FONT}. Error: {e}")
        CURRENT_PDF_FONT = FALLBACK_FONT
else:         
    print(f"Warning: Thai font file not found at {THAI_FONT_PATH}. Using {FALLBACK_FONT}.")
    CURRENT_PDF_FONT = FALLBACK_FONT
# ---------------------------------------------------------------------


# ----------------- DATABASE -----------------
conn = sqlite3.connect(DB_FILE)
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT,
    email TEXT,
    tel TEXT,
    profile_pic TEXT,
    role TEXT DEFAULT 'user',
    first_name TEXT, 
    last_name TEXT,
    id_card_num TEXT,
    id_card_pic TEXT,
    house_reg_pic TEXT,
    address TEXT
)''')

c.execute('''CREATE TABLE IF NOT EXISTS cars (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand TEXT,
    model TEXT,
    price_1day INTEGER,
    price_7day INTEGER,
    price_15day INTEGER,
    price_30day INTEGER,
    image_path TEXT
)''')

c.execute('''CREATE TABLE IF NOT EXISTS rentals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    car_id INTEGER,
    days INTEGER,
    start_date TEXT,
    end_date TEXT, 
    total_price REAL,
    vat REAL,
    total_with_vat REAL,
    delivery_type TEXT DEFAULT 'pickup',  
    delivery_fee INTEGER DEFAULT 0,      
    slip_path TEXT,                     
    created_at TEXT DEFAULT (datetime('now','localtime')),
    status TEXT DEFAULT 'pending_cart', 
    return_status TEXT DEFAULT 'pending'      
)''')

conn.commit()

# --- ตรวจสอบและเพิ่มคอลัมน์ที่ขาดไป (ป้องกันโค้ดรันครั้งแรกไม่ได้) ---
def check_and_add_column(cursor, table, column, definition):
    try:
        cursor.execute(f"SELECT {column} FROM {table} LIMIT 1")
    except sqlite3.OperationalError:
        print(f"Adding missing column: {column} to {table}")
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        conn.commit()

# ตรวจสอบคอลัมน์ใหม่ทั้งหมด
check_and_add_column(c, "rentals", "delivery_fee", "INTEGER DEFAULT 0")
check_and_add_column(c, "rentals", "delivery_type", "TEXT DEFAULT 'pickup'")
check_and_add_column(c, "rentals", "slip_path", "TEXT")
check_and_add_column(c, "rentals", "return_status", "TEXT DEFAULT 'pending'")
check_and_add_column(c, "users", "first_name", "TEXT")
check_and_add_column(c, "users", "last_name", "TEXT")
check_and_add_column(c, "users", "id_card_num", "TEXT")
check_and_add_column(c, "users", "id_card_pic", "TEXT")
check_and_add_column(c, "users", "house_reg_pic", "TEXT")
check_and_add_column(c, "users", "address", "TEXT")
# ---------------------------------------------------------------------

try:
    c.execute("INSERT INTO users (username, password, email, tel, role) VALUES (?, ?, ?, ?, ?)",
              ("admin", "Admin1234", "admin@delux.local", "000-000-0000", "admin"))
    conn.commit()
except sqlite3.IntegrityError:
    pass


# ----------------- UTIL -----------------
def hash_password(password):
    # 🔑 ใช้ bcrypt เพื่อ hash รหัสผ่าน
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def check_password(password, hashed_password):
    # 🔑 ใช้ bcrypt เพื่อตรวจสอบรหัสผ่าน
    return bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))

def generate_reset_password(length=8):
    """สร้างรหัสผ่านชั่วคราวที่มีความซับซ้อน"""
    first = random.choice(string.ascii_uppercase)
    rest = ''.join(random.choices(string.ascii_letters + string.digits + string.punctuation, k=max(1, length-1)))
    # สุ่มผสม
    temp_pass = list(first + rest)
    random.shuffle(temp_pass)
    return ''.join(temp_pass)

# ... (โค้ด Admin password update) ...
c.execute("SELECT password FROM users WHERE username='admin'")
r = c.fetchone()
if not r:
    admin_password_hashed = hash_password("Admin1234") 
    try:
        c.execute("INSERT INTO users (username, password, email, tel, role) VALUES (?, ?, ?, ?, ?)",
                  ("admin", admin_password_hashed, "admin@delux.local", "000-000-0000", "admin"))
        conn.commit()
    except sqlite3.IntegrityError:
        pass
elif r[0] == "Admin1234" or len(r[0]) < 10: 
    admin_password_hashed = hash_password("Admin1234") 
    c.execute("UPDATE users SET password=? WHERE username='admin'", (admin_password_hashed,))
    conn.commit()

def copy_profile_picture(src_path, username):
    ext = os.path.splitext(src_path)[1]
    safe_name = f"{username}_profile{ext}"
    dest = os.path.join(PROFILE_DIR, safe_name)
    try:
        shutil.copy(src_path, dest)
        return dest
    except Exception:
        return None

def copy_car_image(src_path, brand, model):
    ext = os.path.splitext(src_path)[1]
    base = f"{brand}_{model}_{int(datetime.now().timestamp())}"
    base = "".join(ch for ch in base if ch.isalnum() or ch in ("_", "-"))
    dest_name = f"{base}{ext}"
    dest = os.path.join(IMAGES_DIR, dest_name)
    try:
        shutil.copy(src_path, dest)
        return dest
    except Exception:
        return None
        
def copy_payment_slip(src_path, rental_id):
    ext = os.path.splitext(src_path)[1]
    dest_name = f"slip_{rental_id}_{int(datetime.now().timestamp())}{ext}"
    dest = os.path.join(IMAGES_DIR, dest_name)
    try:
        shutil.copy(src_path, dest)
        return dest
    except Exception:
        return None

# 💡 [ใหม่] ฟังก์ชันสำหรับคัดลอกไฟล์เอกสาร (บัตรประชาชน, ทะเบียนบ้าน)
def copy_user_document(src_path, username, doc_type):
    """doc_type: 'id_card' หรือ 'house_reg'"""
    user_doc_dir = os.path.join(DOCUMENTS_DIR, username)
    os.makedirs(user_doc_dir, exist_ok=True)
    
    ext = os.path.splitext(src_path)[1]
    safe_name = f"{username}_{doc_type}_{int(datetime.now().timestamp())}{ext}"
    dest = os.path.join(user_doc_dir, safe_name)
    try:
        shutil.copy(src_path, dest)
        return dest
    except Exception:
        return None
        
# 💡 [ใหม่] ฟังก์ชันสำหรับสร้าง OTP 6 หลัก
def generate_otp():
    """สร้างรหัส OTP 6 หลักแบบสุ่ม"""
    return ''.join(random.choices(string.digits, k=6))
    
# 💡 [ใหม่] จำลองการเก็บ OTP
OTP_STORAGE = {} # {username/email/tel: otp_code}

# 💡 [ใหม่] ฟังก์ชันจำลองการส่ง OTP
def send_otp_simulation(destination, otp):
    """จำลองการส่ง OTP ไปยังเบอร์โทรศัพท์/อีเมล"""
    print(f"\n--- OTP SIMULATION ---")
    print(f"Destination: {destination}")
    print(f"OTP Code: {otp}")
    print(f"----------------------\n")

def pretty_currency(n):
    try:
        return f"{int(round(n)):,}" 
    except:
        return str(n)


# ----------------- UTIL (PDF/ReportLab Thai Helpers) [FIX: Global Scope] -----------------

# 💡 ฟังก์ชันช่วยวาดข้อความภาษาไทย (ใช้ฟอนต์ที่ลงทะเบียนแล้ว)
def draw_thai_string(canvas_obj, x, y, text, font_size=12, font_name=CURRENT_PDF_FONT):
    # ใช้ฟอนต์ที่กำหนดไว้ใน Global Scope
    canvas_obj.setFont(font_name, font_size)
    canvas_obj.drawString(x, y, text)

def draw_thai_right_string(canvas_obj, x, y, text, font_size=12, font_name=CURRENT_PDF_FONT):
    # ใช้ฟอนต์ที่กำหนดไว้ใน Global Scope
    canvas_obj.setFont(font_name, font_size)
    canvas_obj.drawRightString(x, y, text)

# 💡 ฟังก์ชันช่วยสร้าง Table ที่รองรับภาษาไทย
def create_thai_table(data, colWidths, font_name=CURRENT_PDF_FONT):
    table_style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.8, 0.8, 0.8)), 
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('ALIGN', (1, 1), (1, -1), 'CENTER'),
        ('ALIGN', (2, 1), (3, -1), 'RIGHT'), 
        ('FONTNAME', (0, 0), (-1, 0), font_name), 
        ('FONTNAME', (0, 1), (-1, -1), font_name), 
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 1), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
    ])
    return Table(data, colWidths=colWidths, style=table_style)

# ----------------- UTIL (Availability Check & Tier Price) -----------------
def is_car_available(car_id, start_date_str, end_date_str, exclude_rental_id=None):

    try:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
    except ValueError:
        return False 

    query = """
    SELECT start_date, end_date
    FROM rentals
    WHERE car_id = ? 
    AND (status = 'paid' OR status = 'unpaid')
    """
    params = [car_id]
    
    if exclude_rental_id:
        query += " AND id != ?"
        params.append(exclude_rental_id)

    c.execute(query, tuple(params))
    
    for rental_start_str, rental_end_str in c.fetchall():
        rental_start = datetime.strptime(rental_start_str, '%Y-%m-%d').date()
        rental_end = datetime.strptime(rental_end_str, '%Y-%m-%d').date()
        
        if start_date <= rental_end and end_date >= rental_start:
            return False 

    return True 

def get_price_info(days, p1, p7, p15, p30):
    """
    คืนค่า (total_price, rate_per_day) โดยคำนึงถึง Fixed Rate และ Ad Hoc Rate
    """
    
    if days == 30:
        return p30, p30 / 30.0
    if days == 15:
        return p15, p15 / 15.0
    if days == 7:
        return p7, p7 / 7.0
    if days == 1:
        return p1, p1 / 1.0

    rate_30 = p30 / 30.0
    rate_15 = p15 / 15.0
    rate_7 = p7 / 7.0
    rate_1 = p1 / 1.0
    
    if days > 15:
        best_rate = rate_30
    elif days > 7:
        best_rate = rate_15
    elif days > 1: 
        best_rate = rate_7 
    else: 
        best_rate = rate_1

    best_rate = min(best_rate, rate_1)

    total_price = days * best_rate
    return total_price, best_rate

def get_most_rented_cars(limit=5):
    """
    ดึงรายการรถที่ถูกเช่ามากที่สุด (สถานะ paid) พร้อมจำนวนครั้งที่ถูกเช่า
    """
    c.execute("""
        SELECT 
            c.id, 
            c.brand, 
            c.model, 
            c.image_path,
            COUNT(r.id) as rental_count
        FROM cars c
        JOIN rentals r ON c.id = r.car_id
        WHERE r.status = 'paid'
        GROUP BY c.id, c.brand, c.model, c.image_path
        ORDER BY rental_count DESC
        LIMIT ?
    """, (limit,))
    # คืนค่าเป็น List ของ Tuple: (id, brand, model, image_path, rental_count)
    return c.fetchall()

# 💡 [แก้ไข] เพิ่มการตรวจสอบไฟล์ที่เข้มงวดใน load_icon
def load_icon(name, size=(24, 24)):
    path = os.path.join(ASSETS_DIR, f"icon_{name}.png")
    if not os.path.exists(path):
        return None
    try:
        img = Image.open(path).convert("RGBA")
        img.thumbnail(size, Image.Resampling.LANCZOS) 
        return ctk.CTkImage(light_image=img, size=size)
    except Exception as e:
        return None

def load_image_thumbnail(path, size=(240,160)):
    if not path or not os.path.exists(path):
        path = DEFAULT_IMAGE_PATH
    try:
        img = Image.open(path).convert("RGBA")
        img.thumbnail(size, Image.Resampling.LANCZOS) 
        return ctk.CTkImage(light_image=img, size=img.size)
    except Exception:
        return None

# ----------------- SESSION -----------------
def save_session(username, role):
    try:
        with open(SESSION_FILE, "w", encoding="utf-8") as f:
            json.dump({"username": username, "role": role}, f)
    except Exception:
        pass
        
def is_strong_password(password):

    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not any(char.isupper() for char in password):
        return False, "Password must contain at least one uppercase letter."
    if not any(char.isdigit() for char in password):
        return False, "Password must contain at least one digit."
    special_chars = string.punctuation
    if not any(char in special_chars for char in password):
        return False, "Password must contain at least one special character."
    
    # \u0e01 คือ ก ไก่, \u0e2e คือ ฮ นกฮูก (พยัญชนะหลัก 44 ตัวที่ใช้งาน)
    thai_consonant_pattern = r'[\u0e01-\u0e2e]' 
    if re.search(thai_consonant_pattern, password):
        return False, "Password cannot contain Thai consonants (ก-ฮ)."
    
    return True, "Password is strong."

def is_valid_email(email):
    """ตรวจสอบรูปแบบ Email"""
    email_regex = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return re.fullmatch(email_regex, email)

def is_valid_phone(phone):
    """ตรวจสอบรูปแบบเบอร์โทรศัพท์ (เลข 9-15 หลัก, อาจมีขีดคั่น, ไม่นับ +)"""
    phone_number = re.sub(r'[\s\-\+\(\)]', '', phone)
    return len(phone_number) >= 9 and len(phone_number) <= 15 and phone_number.isdigit()

def generate_monthly_income_graph(data, filename="monthly_income.png"):
    """
    ดึงข้อมูลรายได้รายเดือนและสร้างกราฟแท่ง
    """
    
    # 1. เตรียมข้อมูลด้วย Pandas
    df = pd.DataFrame(data, columns=['created_at', 'total_with_vat'])
    
    # แปลงวันที่เป็น datetime และตั้งเป็น index
    df['created_at'] = pd.to_datetime(df['created_at'])
    df = df.set_index('created_at')
    
    # 💡 [แก้ไข] เปลี่ยน 'M' (Month End - Deprecated) เป็น 'ME' (Month End) เพื่อเลี่ยง FutureWarning
    monthly_income = df['total_with_vat'].resample('ME').sum()
    
    # 2. ตั้งค่า Matplotlib
    plt.style.use('dark_background')
    fig, ax = plt.subplots(figsize=(8, 4))
    
    # 3. สร้างกราฟ
    # ใช้ monthly_income.index.to_pydatetime() เพื่อให้เข้ากันได้กับ DateFormatter
    bars = ax.bar(monthly_income.index.to_pydatetime(), monthly_income.values, 
                   width=20, color=COLOR_PRIMARY, alpha=0.8) # width=20 days
    
    # 4. จัดรูปแบบแกน
    # จัดรูปแบบแกน X (วันที่)
    ax.xaxis.set_major_formatter(plt.matplotlib.dates.DateFormatter('%b %Y'))
    ax.tick_params(axis='x', rotation=45, labelsize=10)
    
    # จัดรูปแบบแกน Y (รายได้)
    def currency_formatter(x, pos):
        if x >= 1_000_000:
            return f'{x*1e-6:.1f}M'
        if x >= 1000:
            return f'{int(x/1000)}k'
        return f'{int(x)}'
    
    ax.yaxis.set_major_formatter(plt.FuncFormatter(currency_formatter))
    
    # ตั้งชื่อ
    ax.set_title('Monthly Rental Income (THB)', color=TEXT_COLOR, fontsize=14)
    ax.set_xlabel('Month', color=TEXT_COLOR, fontsize=12)
    ax.set_ylabel('Income (THB)', color=TEXT_COLOR, fontsize=12)
    
    # ปรับแต่ง
    ax.grid(axis='y', linestyle='--', alpha=0.5)
    fig.tight_layout()
    
    # 5. บันทึกไฟล์
    full_path = os.path.join(IMAGES_DIR, filename)
    plt.savefig(full_path, format='png', transparent=True)
    plt.close(fig) # ปิด figure เพื่อไม่ให้เกิดปัญหาหน่วยความจำ
    
    return full_path

def generate_monthly_rental_graph(selected_month=None, selected_year=None, filename="monthly_rental_count.png"):
    """
    ดึงข้อมูลจำนวนการเช่ารถแต่ละรุ่นในแต่ละเดือนและสร้างกราฟแท่งแบบ Grouped Bar Chart
    """
    
    # 1. เตรียมข้อมูล
    c.execute("""
        SELECT r.created_at, c.brand AS car_name 
        FROM rentals r JOIN cars c ON r.car_id = c.id
        WHERE r.status='paid'
        ORDER BY r.created_at
    """)
    data = c.fetchall()
    
    # 🚨 [สำคัญ] หากไม่มีข้อมูลเลยตั้งแต่แรก ให้คืนค่า None
    if not data:
        return None 
        
    df = pd.DataFrame(data, columns=['created_at', 'car_name'])
    
    # แปลงวันที่เป็น datetime และจัดกลุ่มตามเดือน
    df['created_at'] = pd.to_datetime(df['created_at'])
    df['YearMonth'] = df['created_at'].dt.to_period('M') 

    # 💡 [ใหม่] กรองข้อมูลตามที่ผู้ใช้เลือก (Month/Year)
    filtered_df = df.copy() # ใช้สำเนาเพื่อไม่ให้กระทบ df เดิม
    
    selected_year_str = selected_year
    selected_month_str = selected_month
    
    if selected_year and selected_year != 'All Years':
        filtered_df = filtered_df[filtered_df['created_at'].dt.year == int(selected_year)]
    
    if selected_month and selected_month != 'All Months':
        try:
            month_num = datetime.strptime(selected_month, '%B').month
            filtered_df = filtered_df[filtered_df['created_at'].dt.month == month_num]
        except ValueError:
             # กรณีที่แปลงชื่อเดือนไม่ได้ (ไม่ควรเกิดถ้าใช้ค่าใน list)
             pass
        
    # 🚨 [จุดสำคัญของการแก้ไข] ตรวจสอบว่าหลังจากกรองแล้วมีข้อมูลเหลืออยู่หรือไม่
    if filtered_df.empty:
        # 1. ตั้งค่า Matplotlib (สร้าง Figure เปล่า)
        plt.style.use('dark_background')
        fig, ax = plt.subplots(figsize=(12, 5.5))
        
        # 2. ปรับแกนให้เหมาะสมกับการแสดงข้อความ
        ax.set_xticks([]) # ลบแกน X
        ax.set_yticks([]) # ลบแกน Y
        ax.set_frame_on(False) # ลบกรอบกราฟ

        # 3. สร้างข้อความแจ้งเตือนกลางกราฟ
        if selected_month_str != 'All Months' and selected_year_str != 'All Years':
             text_msg = f"No paid rental data available for {selected_month_str} {selected_year_str}."
             title = f"Most Rented Cars in {selected_month_str} {selected_year_str}"
        elif selected_year_str != 'All Years':
             text_msg = f"No paid rental data available for Year {selected_year_str}."
             title = f"Most Rented Cars in Year {selected_year_str}"
        else:
             text_msg = "No paid rental data available."
             title = "Most Rented Cars by Month"
             
        ax.text(0.5, 0.5, text_msg, 
                horizontalalignment='center', 
                verticalalignment='center', 
                transform=ax.transAxes, 
                color='#ffc107', 
                fontsize=16)
        
        ax.set_title(title, color=TEXT_COLOR, fontsize=14)
        
        # 4. บันทึกไฟล์และคืนค่า
        full_path = os.path.join(IMAGES_DIR, filename)
        plt.savefig(full_path, format='png', transparent=True)
        plt.close(fig)
        return full_path


    # --- โหมดแสดงแท่งเดียว (เมื่อเลือกเดือนและปี) ---
    if selected_month_str != 'All Months' and selected_year_str != 'All Years':
        # ... (โค้ด Groupby และ Plot เดิมของโหมดแท่งเดียว ใช้ filtered_df) ...
        monthly_rentals = filtered_df.groupby('car_name').size().sort_values(ascending=False).to_frame(name='Total Rentals')
        
        plt.style.use('dark_background')
        fig, ax = plt.subplots(figsize=(10, 5)) 
        
        monthly_rentals['Total Rentals'].plot(kind='bar', ax=ax, color=COLOR_PRIMARY, alpha=0.8)
        
        ax.set_xticklabels(monthly_rentals.index, rotation=45, ha='right', fontsize=10)
        ax.set_xlabel('Car Model', color=TEXT_COLOR, fontsize=12)
        ax.set_ylabel('Rental Count', color=TEXT_COLOR, fontsize=12) # 💡 [เพิ่ม] แกน Y
        ax.set_title(f"Most Rented Cars in {selected_month_str} {selected_year_str}", color=TEXT_COLOR, fontsize=14)
        ax.legend().set_visible(False) 
        
    # --- โหมดแสดงหลายเดือน (All Months หรือ All Years) ---
    else:
        # ... (โค้ด Grouped Bar Chart เดิม ใช้ filtered_df) ...
        monthly_rentals = filtered_df.groupby(['YearMonth', 'car_name']).size().unstack(fill_value=0)
        
        plt.style.use('dark_background')
        fig, ax = plt.subplots(figsize=(12, 5.5)) 
        
        monthly_rentals.plot(kind='bar', ax=ax, width=0.8)

        ax.set_xticklabels([str(m) for m in monthly_rentals.index], rotation=45, ha='right', fontsize=10)
        
        ax.set_ylabel('Rental Count', color=TEXT_COLOR, fontsize=12) # 💡 [เพิ่ม] แกน Y
        ax.set_xlabel('Month', color=TEXT_COLOR, fontsize=12)
        ax.set_title('Most Rented Cars by Month', color=TEXT_COLOR, fontsize=14)
        
        # 💡 [แก้ไขจุดสำคัญ] ปรับ Legend
        ax.legend(title='Car Brand', loc='upper left', bbox_to_anchor=(1.01, 1.05), 
                  fontsize=18, 
                  title_fontsize=18, 
                  fancybox=True, shadow=True)
        ax.grid(axis='y', linestyle='--', alpha=0.5)
        fig.tight_layout()
    
    # 5. บันทึกไฟล์
    full_path = os.path.join(IMAGES_DIR, filename)
    plt.savefig(full_path, format='png', transparent=True)
    plt.close(fig) 
    
    return full_path


def load_session():
    if not os.path.exists(SESSION_FILE):
        return None
    try:
        with open(SESSION_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        c.execute("SELECT role FROM users WHERE username=?", (data.get("username"),))
        r = c.fetchone()
        if r:
            return {"username": data.get("username"), "role": r[0]}
    except Exception:
        pass
    return None

def clear_session():
    if os.path.exists(SESSION_FILE):
        try:
            os.remove(SESSION_FILE)
        except Exception:
            pass

# -----------------------------------------------------------------
# 🏠 คลาส Frame ที่ถูกย้ายขึ้นมาด้านบน (แก้ไข NameError)
# -----------------------------------------------------------------

class ScrollableFrame(tk.Frame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.canvas = tk.Canvas(self, bg=COLOR_BG, highlightthickness=0)
        # 💡 [ปรับปรุง] ใช้ ctk.CTkScrollbar แทน ttk.Scrollbar เพื่อให้เข้ากับธีม
        self.scrollbar = ctk.CTkScrollbar(self, orientation="vertical", command=self.canvas.yview) 
        # 💡 [ปรับปรุง] ใช้ ctk.CTkFrame แทน tk.Frame ใน Scrollable_frame เพื่อให้ใช้สีของ ctk ได้
        self.scrollable_frame = ctk.CTkFrame(self.canvas, fg_color=COLOR_BG) 

        # 1. กำหนด scrollregion เมื่อ inner frame เปลี่ยนขนาด
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        # 2. สร้าง window ใน canvas และเก็บ Reference
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        
        # 💡 [โค้ดที่เพิ่ม] บังคับให้ Frame ด้านในมีขนาดเท่า Canvas เมื่อ Canvas เปลี่ยนขนาด
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        
        # 💡 [โค้ด Mouse Wheel] ผูก Mouse Wheel Event (จากที่แก้ไขไปแล้ว)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind_all("<Button-4>", self._on_mousewheel_linux) 
        self.canvas.bind_all("<Button-5>", self._on_mousewheel_linux)

        self.bind("<Destroy>", self._on_destroy)

    # 💡 [โค้ดที่เพิ่ม] ฟังก์ชันจัดการการปรับขนาด Canvas
    def _on_canvas_resize(self, event):
        # ตั้งค่าความกว้างของ Frame ด้านใน (self.scrollable_frame) ให้เท่ากับความกว้างใหม่ของ Canvas
        self.canvas.itemconfig(self.canvas_window, width=event.width)

    # 💡 [โค้ด Mouse Wheel] ฟังก์ชันจัดการการเลื่อนเมาส์ (Windows/Mac)
    def _on_mousewheel(self, event):
        # 💡 [แก้ไข] ป้องกัน TclError เมื่อมีการเลื่อนเมาส์แล้ว Frame ถูกทำลายไปแล้ว
        try:
             self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except tk.TclError:
             pass 

    # 💡 [โค้ด Mouse Wheel] ฟังก์ชันจัดการการเลื่อนเมาส์ (Linux)
    def _on_mousewheel_linux(self, event):
        try:
            if event.num == 4:
                self.canvas.yview_scroll(-1, "units")
            elif event.num == 5:
                self.canvas.yview_scroll(1, "units")
        except tk.TclError:
             pass

    def _on_destroy(self, event):
        # Unbind global mouse wheel events เพื่อป้องกัน TclError
        try:
            self.canvas.unbind_all("<MouseWheel>")
            self.canvas.unbind_all("<Button-4>")
            self.canvas.unbind_all("<Button-5>")
        except Exception:
            # อาจมีข้อผิดพลาดถ้า Canvas ถูกทำลายไปแล้ว แต่ให้ผ่านไป
            pass


class HomeFrame(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=COLOR_BG)
        self.app = app
        self.card_image_refs = [] 

        # 💡 [แก้ไข] สร้าง ScrollableFrame เพื่อให้เนื้อหาทั้งหมดเลื่อนได้
        self.vertical_scroll_frame = ctk.CTkScrollableFrame(self, fg_color=COLOR_BG, corner_radius=0)
        self.vertical_scroll_frame.pack(fill="both", expand=True) 

        # 1. Welcome Banner
        # 💡 [แก้ไข] เปลี่ยน parent ของ welcome_frame เป็น self.vertical_scroll_frame
        welcome_frame = ctk.CTkFrame(self.vertical_scroll_frame, fg_color=COLOR_SIDEBAR, corner_radius=15)
        welcome_frame.pack(fill="x", padx=20, pady=(20, 20)) 
        welcome_frame.grid_columnconfigure(0, weight=1)

        # Text Section
        text_frame = ctk.CTkFrame(welcome_frame, fg_color="transparent")
        text_frame.grid(row=0, column=0, padx=30, pady=30, sticky="nsew")
        
        ctk.CTkLabel(text_frame, text="WELCOME TO DELUX CAR 🚘", 
                     font=("Segoe UI Black", 36), text_color=COLOR_PRIMARY).pack(anchor="center", pady=(0, 10))
        
        user_text = f"Hello, {app.current_user}!" if app.current_user else "Sign in to start your journey."
        ctk.CTkLabel(text_frame, text=user_text, font=("Segoe UI Bold", 20)).pack(anchor="center", pady=(0, 20))
        
        ctk.CTkLabel(text_frame, text="Unlock an unparalleled driving experience. Premium fleet, seamless service, and luxury at your fingertips.", 
                     font=("Segoe UI", 16), justify="center", wraplength=800).pack(anchor="center", pady=(0, 40))
        # Main Call to Action Button
        ctk.CTkButton(text_frame, text="BROWSE ALL CARS", height=50, width=300, 
                      font=("Segoe UI Black", 18), fg_color=COLOR_ACCENT, hover_color="#3b82f6",
                      command=self.app.show_car_page).pack(anchor="center")
                  
        # --- 2. Most Rented Car Banner (Horizontal Scroll) ---
        # 💡 [แก้ไข] เปลี่ยน parent ของ CTkLabel เป็น self.vertical_scroll_frame
        ctk.CTkLabel(self.vertical_scroll_frame, text="🔥 Most Rented Cars (Top 5)", font=("Segoe UI Black", 24), text_color=TEXT_COLOR).pack(pady=(30, 15), padx=20, anchor="w")

        # 💡 [แก้ไข] เปลี่ยน parent ของ self.banner_frame เป็น self.vertical_scroll_frame
        self.banner_frame = ctk.CTkScrollableFrame(self.vertical_scroll_frame, fg_color=COLOR_SIDEBAR, corner_radius=15, 
                                                   orientation="horizontal", 
                                                   label_text="Cars Loved by Our Customers",
                                                   label_font=("Segoe UI Bold", 16), 
                                                   label_text_color=COLOR_PRIMARY,
                                                   height=400) 
        self.banner_frame.pack(fill="x", padx=20, pady=10)
        self.load_most_rented_cars()

        # 💡 [ใหม่] ผูก Mouse Wheel Event เพื่อเลื่อนแนวนอน (Shift + Scroll)
        # Mouse Wheel (Windows/Mac) -> <Shift-MouseWheel>
        self.banner_frame.bind_all("<Shift-MouseWheel>", self._on_horizontal_mousewheel) 
        # Button-4/Button-5 (Linux) -> <Shift-Button-4>/<Shift-Button-5>
        self.banner_frame.bind_all("<Shift-Button-4>", lambda e: self._on_horizontal_mousewheel_linux(e, -1))
        self.banner_frame.bind_all("<Shift-Button-5>", lambda e: self._on_horizontal_mousewheel_linux(e, 1))

        # --- 3. Key Features/Highlights (ย้ายไปอยู่ข้างล่าง) ---
        ctk.CTkLabel(self.vertical_scroll_frame, text="✨ Delux Features", font=("Segoe UI Black", 24), text_color=TEXT_COLOR).pack(pady=(30, 15), padx=20, anchor="w")

        features_data = [
            ("Premium Fleet", "The latest models, meticulously maintained.", "check"),
            ("Flexible Rentals", "Daily, weekly, or monthly-we adapt to your needs.", "calendar"),
            ("24/7 Support", "Round-the-clock assistance for peace of mind.", "support"),
        ]
        
        # 💡 [แก้ไข] เปลี่ยน parent ของ features_frame เป็น self.vertical_scroll_frame
        features_frame = ctk.CTkFrame(self.vertical_scroll_frame, fg_color="transparent")
        features_frame.pack(fill="x", padx=20, pady=10)
        features_frame.grid_columnconfigure((0, 1, 2), weight=1)
        
        self.icon_refs = [] 

        for i, (title, desc, icon_name) in enumerate(features_data):
            f_card = ctk.CTkFrame(features_frame, fg_color=COLOR_SIDEBAR, corner_radius=15, height=180)
            f_card.grid(row=0, column=i, padx=15, sticky="nsew")
            f_card.pack_propagate(False)

            icon = load_icon(icon_name, size=(48, 48))
            if icon:
                self.icon_refs.append(icon)
                ctk.CTkLabel(f_card, image=icon, text="").pack(pady=(15, 5)) # 💡 [แก้ไข] ลด pady ของไอคอนลง

            # 💡 [การแก้ไข] สร้าง Frame ครอบสำหรับ Title และ Description
            text_wrapper = ctk.CTkFrame(f_card, fg_color="transparent")
            # 💡 [การแก้ไข] ให้ Frame ครอบนี้ขยายเต็มพื้นที่ที่เหลือ และจัดวิดเจ็ตในแนวกึ่งกลาง
            text_wrapper.pack(padx=10, pady=5, fill="both", expand=True) 
            text_wrapper.grid_rowconfigure(0, weight=1) # บังคับให้ Row 0 ขยาย (ช่องว่างด้านบน)
            text_wrapper.grid_rowconfigure(3, weight=1) # บังคับให้ Row 3 ขยาย (ช่องว่างด้านล่าง)
            text_wrapper.grid_columnconfigure(0, weight=1)

            # 💡 [การแก้ไข] วาง Title ใน Row 1
            ctk.CTkLabel(text_wrapper, text=title, font=("Segoe UI Bold", 18), text_color=COLOR_PRIMARY).grid(row=1, column=0, pady=(0, 2), sticky="n")
            
            # 💡 [การแก้ไข] วาง Description ใน Row 2
            ctk.CTkLabel(text_wrapper, text=desc, font=("Segoe UI", 14), wraplength=250, 
                         justify="center", anchor="center").grid(row=2, column=0, sticky="n")
            
            # 💡 [ใหม่] เพิ่ม Label เปล่าเพื่อดัน Title และ Description ไปตรงกลาง (ใช้ grid weight)
            ctk.CTkLabel(text_wrapper, text="", fg_color="transparent").grid(row=0, column=0, sticky="nsew")
            ctk.CTkLabel(text_wrapper, text="", fg_color="transparent").grid(row=3, column=0, sticky="nsew")
    # 💡 [ใหม่] ฟังก์ชันจัดการการเลื่อนเมาส์ในแนวนอน (Windows/Mac)
    def _on_horizontal_mousewheel(self, event):
        try:
             # 🚨 [การแก้ไข] คูณด้วย 10 เพื่อเพิ่มความเร็วในการเลื่อน (Scroll 10x faster)
             scroll_amount = int(-1 * (event.delta / 120) * 10) 
             self.banner_frame._parent_canvas.xview_scroll(scroll_amount, "units")
        except tk.TclError:
             pass 
        return "break"
    
    # 💡 [ใหม่] ฟังก์ชันจัดการการเลื่อนเมาส์ในแนวนอน (Linux)
    def _on_horizontal_mousewheel_linux(self, event, direction):
        try:
            # 🚨 [การแก้ไข] คูณด้วย 10 เพื่อเพิ่มความเร็วในการเลื่อน
            self.banner_frame._parent_canvas.xview_scroll(direction * 10, "units") 
        except tk.TclError:
             pass
        return "break"
        
    # ... (เพิ่มเมธอด _on_destroy เพื่อ unbind global events) ...
    def _on_destroy(self, event):
        # Unbind global mouse wheel events เพื่อป้องกัน TclError
        try:
            self.banner_frame.unbind_all("<Shift-MouseWheel>")
            self.banner_frame.unbind_all("<Shift-Button-4>")
            self.banner_frame.unbind_all("<Shift-Button-5>")
        except Exception:
            pass

    def load_most_rented_cars(self):
        # ล้าง Card เก่า
        for w in self.banner_frame.winfo_children(): w.destroy()
        self.card_image_refs = []

        most_rented_cars = get_most_rented_cars(limit=5)
        
        if not most_rented_cars:
            ctk.CTkLabel(self.banner_frame, text="No paid rental data available yet to determine the most rented cars.", 
                         font=("Segoe UI", 14), text_color="gray").pack(padx=30, pady=20)
            return

        for i, car in enumerate(most_rented_cars):
            cid, brand, model, imgpath, rental_count = car
            
            # 💡 [แก้ไข] สร้าง card ให้มีขนาดใหญ่ขึ้น (กว้าง 280, สูง 320)
            card = ctk.CTkFrame(self.banner_frame, fg_color="#334155", corner_radius=10, width=280, height=320)
            card.pack_propagate(False) # บังคับให้ Card คงขนาดที่กำหนด
            card.grid(row=0, column=i, padx=15, pady=15, sticky="nsw") 
            
            # 1. Image
            # 💡 [แก้ไข] ใช้ขนาดภาพที่ใหญ่ขึ้น (260x170) 
            thumb = load_image_thumbnail(imgpath, size=(260, 170)) 
            if thumb:
                lbl = ctk.CTkLabel(card, image=thumb, text="")
                lbl.image = thumb
                lbl.pack(padx=10, pady=(10, 5)) 
                self.card_image_refs.append(thumb) 
            else:
                ctk.CTkLabel(card, text="No Image", font=("Segoe UI", 12), fg_color="#222").pack(padx=10, pady=(10, 5), fill="x")

            # 2. Details
            # 💡 [แก้ไข] เพิ่มขนาดตัวอักษรของชื่อรถและใช้ wraplength
            ctk.CTkLabel(card, text=f"#{i+1}: {brand} {model}", font=("Segoe UI Bold", 18), text_color=COLOR_PRIMARY, wraplength=260).pack(pady=(5, 2), padx=10)
            ctk.CTkLabel(card, text=f"Rented: {rental_count} times", font=("Segoe UI", 14)).pack(pady=(0, 10))
            
            # 3. Button
            # 💡 [แก้ไข] ปรับขนาดปุ่ม
            ctk.CTkButton(card, text="View & Rent", fg_color=COLOR_ACCENT, hover_color="#3b82f6",
                             corner_radius=8, height=35, width=240, # 💡 ปรับความกว้างปุ่ม
                             command=lambda cid=cid: self.app.show_rent_detail_page(cid)).pack(pady=(0, 15), padx=20)
            
            
class RentCarsFrame(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=COLOR_BG)
        self.app = app
        self.card_image_refs = [] # Keep image refs
        
        header = ctk.CTkFrame(self, fg_color=COLOR_SIDEBAR, corner_radius=12)
        header.pack(fill="x", padx=6, pady=(8,12))

        # 1. 🔍 [ใหม่] Filtering and Sorting Controls
        control_frame = ctk.CTkFrame(header, fg_color="transparent")
        control_frame.pack(fill="x", padx=15, pady=10)
        
        # 1.1 Brand Filter
        ctk.CTkLabel(control_frame, text="Filter by Brand:", font=("Segoe UI Bold", 14)).pack(side="left", padx=(0, 10))
        c = conn.cursor()
        c.execute("SELECT DISTINCT brand FROM cars ORDER BY brand")
        brands = ["All Brands"] + [r[0] for r in c.fetchall()]
        self.brand_filter = ctk.CTkComboBox(control_frame, values=brands, width=150, command=self.load_cars)
        self.brand_filter.set("All Brands")
        self.brand_filter.pack(side="left", padx=10)
        
        # 1.2 Sorting
        ctk.CTkLabel(control_frame, text="Sort by:", font=("Segoe UI Bold", 14)).pack(side="left", padx=(30, 10))
        sort_options = ["Model (A-Z)", "Price (Low to High)", "Price (High to Low)"]
        self.sort_option = ctk.CTkComboBox(control_frame, values=sort_options, width=200, command=self.load_cars)
        self.sort_option.set("Model (A-Z)")
        self.sort_option.pack(side="left", padx=10)

        # 2. Header Text
        ctk.CTkLabel(header, text="DELUX CAR FLEET", font=("Segoe UI Black", 30), text_color=COLOR_PRIMARY).pack(pady=(5, 5), anchor="center")
        ctk.CTkLabel(header, text="Drive Anywhere, Anytime - Quality Cars, Just a Click Away !", font=("Segoe UI", 16)).pack(pady=(0,15), anchor="center")

        self.scroll = ScrollableFrame(self, fg_color=COLOR_BG) 
        self.scroll.pack(fill="both", expand=True, padx=12, pady=6)
        
        self.load_cars()

    def load_cars(self, *args):
        # Clear previous items
        for w in self.scroll.winfo_children(): 
            w.destroy()
        self.card_image_refs = []

        selected_brand = self.brand_filter.get()
        sort_by = self.sort_option.get()

        query = """
            SELECT id, brand, model, price_1day, image_path 
            FROM cars 
        """
        params = []
        
        # 1. Filtering
        if selected_brand != "All Brands":
            query += " WHERE brand = ?"
            params.append(selected_brand)
            
        # 2. Sorting
        if sort_by == "Model (A-Z)":
            query += " ORDER BY model ASC"
        elif sort_by == "Price (Low to High)":
            query += " ORDER BY price_1day ASC"
        elif sort_by == "Price (High to Low)":
            query += " ORDER BY price_1day DESC"
        
        local_c = conn.cursor()
        local_c.execute(query, tuple(params))
        cars = local_c.fetchall()

        cols = 4
        row = 0
        col = 0
        
        for car in cars:
            cid, brand, model, pday, imgpath = car
            # 💡 [แก้ไข] จุดที่ 2: สร้าง card ภายใน self.scroll โดยตรง
            card = ctk.CTkFrame(self.scroll, fg_color=COLOR_SIDEBAR, corner_radius=15, border_color="#334155", border_width=1)
            card.grid(row=row, column=col, padx=15, pady=15, sticky="nsew")
            
            thumb = load_image_thumbnail(imgpath, size=(360,240))
            if thumb:
                lbl = ctk.CTkLabel(card, image=thumb, text="")
                lbl.image = thumb
                lbl.pack(padx=12, pady=(15,10))
                self.card_image_refs.append(thumb)
            else:
                ctk.CTkLabel(card, text="No Image", font=("Segoe UI", 12), text_color="gray").pack(padx=12, pady=(15,10))

            ctk.CTkLabel(card, text=f"{brand}", font=("Segoe UI Bold", 18), text_color=COLOR_PRIMARY).pack(padx=12, pady=(0, 2))
            ctk.CTkLabel(card, text=f"{model}", font=("Segoe UI", 16), text_color=TEXT_COLOR).pack(padx=12, pady=(0, 6))
            ctk.CTkLabel(card, text=f"Start at {pretty_currency(pday)} THB / Day", font=("Segoe UI Bold", 14), text_color=COLOR_ACCENT).pack(pady=(0,10))
            
            ctk.CTkButton(card, text="View & Rent →", fg_color=COLOR_PRIMARY, hover_color=COLOR_HOVER,
                             corner_radius=10, height=35, command=lambda cid=cid: self.app.show_rent_detail_page(cid)).pack(pady=(0,20), padx=20, fill="x")

            col += 1
            if col >= cols:
                col = 0
                row += 1
        for i in range(cols):
            self.scroll.grid_columnconfigure(i, weight=1)


class CartFrame(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=COLOR_BG)
        self.app = app
        self.checkout_items = []  # Store rental IDs selected for checkout
        
        ctk.CTkLabel(self, text="🛒 Rental Cart", font=("Segoe UI Black", 30), 
                     text_color=COLOR_PRIMARY).pack(pady=(20, 15))
        
        self.list_frame = ctk.CTkFrame(self, fg_color=COLOR_SIDEBAR, corner_radius=15)
        self.list_frame.pack(padx=20, pady=15, fill="both", expand=True)
        
        self.checkout_frame = ctk.CTkFrame(self, fg_color=COLOR_SIDEBAR, corner_radius=15)
        self.checkout_frame.pack(padx=20, pady=(0, 20), fill="x")
        
        self.load_cart_items()

    def load_cart_items(self):
        # Clear previous list
        for w in self.list_frame.winfo_children():
            w.destroy()
        
        self.checkout_items = []
        self.cart_total = 0.0
        
        c = conn.cursor()
        # 💡 ดึงรายการที่สถานะเป็น 'pending_cart' เท่านั้น
        c.execute("""
            SELECT r.id, c.brand, c.model, r.days, r.total_with_vat
            FROM rentals r JOIN cars c ON r.car_id = c.id 
            WHERE r.username=? AND r.status='pending_cart'
            ORDER BY r.created_at DESC
        """, (self.app.current_user,))
        
        items = c.fetchall()
        
        if not items:
            ctk.CTkLabel(self.list_frame, text="Your cart is empty.", 
                         font=("Segoe UI Bold", 20)).pack(padx=20, pady=50)
            self.update_checkout_summary()
            return

        for rid, brand, model, days, total in items:
            self.checkout_items.append(rid) # Add all items to be checked out by default
            self.cart_total += total
            
            item_frame = ctk.CTkFrame(self.list_frame, fg_color="#334155", corner_radius=10)
            item_frame.pack(fill="x", padx=15, pady=5)
            item_frame.grid_columnconfigure(0, weight=1)

            # Left side: Car details
            detail_text = f"{brand} {model} ({days} days) - Total: {pretty_currency(total)} THB"
            ctk.CTkLabel(item_frame, text=detail_text, font=("Segoe UI", 16), 
                         anchor="w", justify="left").grid(row=0, column=0, sticky="w", padx=15, pady=10)

            # Right side: Remove button
            remove_btn = ctk.CTkButton(item_frame, text="❌ Remove", fg_color="#dc3545", 
                                        hover_color="#c82333", width=100,
                                        command=lambda rid=rid: self.remove_item(rid))
            remove_btn.grid(row=0, column=1, sticky="e", padx=15, pady=10)
        
        self.update_checkout_summary()

    def remove_item(self, rental_id):
        if messagebox.askyesno("Confirm Remove", "Are you sure you want to remove this item from your cart?"):
            c = conn.cursor()
            # 💡 เปลี่ยนสถานะเป็น 'cancelled' แทนการลบรายการ (เก็บประวัติ)
            c.execute("UPDATE rentals SET status='cancelled' WHERE id=?", (rental_id,))
            conn.commit()
            messagebox.showinfo("Removed", "Item has been removed from your cart.")
            self.load_cart_items()

    def update_checkout_summary(self):
        for w in self.checkout_frame.winfo_children(): w.destroy()
        
        ctk.CTkLabel(self.checkout_frame, text=f"Items in Cart: {len(self.checkout_items)}", 
                     font=("Segoe UI Bold", 18)).pack(side="left", padx=20, pady=15)
                     
        ctk.CTkLabel(self.checkout_frame, text=f"SUBTOTAL: {pretty_currency(self.cart_total)} THB", 
                     font=("Segoe UI Black", 22), text_color=COLOR_PRIMARY).pack(side="left", padx=20, pady=15)
        
        checkout_btn = ctk.CTkButton(self.checkout_frame, text="✅ Proceed to Checkout", 
                                      fg_color="#28a745", hover_color="#1e7e34", height=40,
                                      font=("Segoe UI Bold", 16), command=self.proceed_to_checkout)
        checkout_btn.pack(side="right", padx=20, pady=15)
        
        if not self.checkout_items:
            checkout_btn.configure(state="disabled", text="Cart is Empty")
            
    def proceed_to_checkout(self):
        if not self.checkout_items:
            messagebox.showwarning("Warning", "Your cart is empty.")
            return

        c = conn.cursor()
        placeholders = ','.join('?' * len(self.checkout_items))
        
        try:
            # 💡 [Transaction] อัปเดตสถานะของทุกรายการในตะกร้า
            c.execute(f"UPDATE rentals SET status='unpaid', return_status='pending' WHERE id IN ({placeholders})", self.checkout_items)
            conn.commit()
            
            messagebox.showinfo("Checkout", f"Your cart items are ready for payment (Order ID: {self.checkout_items[0]}).")
            self.app.show_summary_page(self.checkout_items[0], all_cart_ids=self.checkout_items) 

        except Exception as e:
            # 🛡️ [Transaction Management] Rollback หากมีข้อผิดพลาด
            conn.rollback()
            messagebox.showerror("Error", f"Could not proceed to checkout: {e}")


class RentDetailFrame(ctk.CTkFrame):
    def __init__(self, parent, app, car_id):
        super().__init__(parent, fg_color=COLOR_BG)
        self.app = app
        self.car_id = car_id
        self.price = None
        self.vat = None
        self.total = None
        self.delivery_fee = 0
        self.delivery_fee_label = None 
        # 📅 [ใหม่] ตัวแปรสำหรับเก็บวันที่
        self.selected_start_date = None
        self.selected_end_date = None

        local_c = conn.cursor()
        local_c.execute("""
            SELECT brand, model, price_1day, price_7day, price_15day, price_30day, image_path
            FROM cars WHERE id=?
        """, (car_id,))
        r = local_c.fetchone()
        if not r:
            messagebox.showerror("Error", "ไม่พบข้อมูลรถที่เลือก")
            app.show_home_page()
            return

        self.brand, self.model, self.p1, self.p7, self.p15, self.p30, imgpath = r 

        main_frame = ctk.CTkFrame(self, fg_color=COLOR_SIDEBAR, corner_radius=15)
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        main_frame.grid_columnconfigure(0, weight=1)
        main_frame.grid_columnconfigure(1, weight=1)

        # --- 1. Left Side: Image and Prices ---
        left_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        left_frame.grid(row=0, column=0, sticky="nsew", padx=20, pady=20)
        
        ctk.CTkLabel(left_frame, text=f"🚗 {self.brand} {self.model}", font=("Segoe UI Black", 32), 
                     text_color=COLOR_PRIMARY).pack(pady=(0, 15), anchor="w")

        img = load_image_thumbnail(imgpath, size=(500, 320))
        if img:
            img_label = ctk.CTkLabel(left_frame, image=img, text="")
            lbl = img_label.image = img
            img_label.pack(pady=10)
            self.img_ref = lbl
        else:
            ctk.CTkLabel(left_frame, text="No Image", font=("Segoe UI", 16)).pack(pady=10)

        price_box = ctk.CTkFrame(left_frame, fg_color="#334155", corner_radius=10)
        price_box.pack(pady=20, fill="x", padx=10)
        
        ctk.CTkLabel(price_box, text="Rental Price Tiers (THB)", font=("Segoe UI Bold", 16), text_color=COLOR_PRIMARY).grid(row=0, column=0, columnspan=2, pady=10)
        
        tiers = [(1, self.p1), (7, self.p7), (15, self.p15), (30, self.p30)]
        for i, (days, price) in enumerate(tiers):
            ctk.CTkLabel(price_box, text=f"{days} Days:", anchor="w").grid(row=i+1, column=0, padx=15, pady=5, sticky="w")
            ctk.CTkLabel(price_box, text=f"{pretty_currency(price)}", anchor="e", font=("Segoe UI Bold", 14)).grid(row=i+1, column=1, padx=15, pady=5, sticky="e")
        price_box.grid_columnconfigure(1, weight=1)

        # --- 2. Right Side: Selection and Summary ---
        right_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        right_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        
        ctk.CTkLabel(right_frame, text="🛒 Configure Rental", font=("Segoe UI Bold", 24), text_color=TEXT_COLOR).pack(pady=(0, 20), anchor="w")
        
        # 📅 [ใหม่] Date Selection Area
        date_frame = ctk.CTkFrame(right_frame, fg_color="#334155", corner_radius=10)
        date_frame.pack(pady=15, fill="x")

        ctk.CTkLabel(date_frame, text="Select Rental Dates:", font=("Segoe UI Bold", 16)).pack(padx=15, pady=(10, 5), anchor="w")
        
        # Delivery Option
        delivery_frame = ctk.CTkFrame(right_frame, fg_color="#334155", corner_radius=10)
        delivery_frame.pack(pady=15, fill="x")

        ctk.CTkLabel(delivery_frame, text="Select Delivery Option:", font=("Segoe UI Bold", 16)).pack(padx=15, pady=(10, 5), anchor="w")
        
        self.delivery_type = tk.StringVar(value="pickup") # Default: รับเอง
        
        ctk.CTkRadioButton(delivery_frame, text="Pick up at Store (Free)", variable=self.delivery_type, value="pickup", 
                           command=self.calculate, text_color=TEXT_COLOR).pack(anchor="w", padx=25, pady=5)
                           
        ctk.CTkRadioButton(delivery_frame, text="Delivery to Address (1,500 THB)", variable=self.delivery_type, value="delivery", 
                           command=self.calculate, text_color=TEXT_COLOR).pack(anchor="w", padx=25, pady=5)
        
        # Start Date
        start_frame = ctk.CTkFrame(date_frame, fg_color="transparent")
        start_frame.pack(fill="x", padx=15, pady=5)
        ctk.CTkLabel(start_frame, text="Start Date:", width=100, anchor="w").pack(side="left")
        self.start_date_label = ctk.CTkLabel(start_frame, text="Click to Select...", width=150, fg_color="#475569", corner_radius=5)
        self.start_date_label.pack(side="left", padx=5)
        self.start_date_label.bind("<Button-1>", lambda e: self.open_calendar("start"))

        # End Date
        end_frame = ctk.CTkFrame(date_frame, fg_color="transparent")
        end_frame.pack(fill="x", padx=15, pady=5)
        ctk.CTkLabel(end_frame, text="End Date:", width=100, anchor="w").pack(side="left")
        self.end_date_label = ctk.CTkLabel(end_frame, text="Click to Select...", width=150, fg_color="#475569", corner_radius=5)
        self.end_date_label.pack(side="left", padx=5)
        self.end_date_label.bind("<Button-1>", lambda e: self.open_calendar("end"))
        
        # Availability Status
        self.availability_label = ctk.CTkLabel(date_frame, text="🟡 Select dates to check availability", font=("Segoe UI Bold", 14), text_color="#ffc107")
        self.availability_label.pack(padx=15, pady=(5, 10), anchor="w")

        # Summary Area
        summary_box = ctk.CTkFrame(right_frame, fg_color="#334155", corner_radius=10, border_color=COLOR_ACCENT, border_width=1)
        summary_box.pack(pady=20, fill="x", padx=0, expand=True)

        ctk.CTkLabel(summary_box, text="Total Summary", font=("Segoe UI Black", 20), text_color=COLOR_PRIMARY).pack(pady=(15, 10))

        self.price_label = ctk.CTkLabel(summary_box, text="Base Price: -", font=("Segoe UI", 16), anchor="w")
        self.price_label.pack(pady=5, padx=20, fill="x")
        
        # 💡 [แก้ไข] สร้าง delivery_fee_label ที่นี่ (ถึงแม้จะไม่มีข้อมูล)
        self.delivery_fee_label = ctk.CTkLabel(summary_box, text="Delivery Fee: -", font=("Segoe UI", 16), anchor="w")
        self.delivery_fee_label.pack(pady=5, padx=20, fill="x")

        self.vat_label = ctk.CTkLabel(summary_box, text="VAT (3%): -", font=("Segoe UI", 16), anchor="w")
        self.vat_label.pack(pady=5, padx=20, fill="x")
        
        self.total_label = ctk.CTkLabel(summary_box, text="TOTAL DUE: -", font=("Segoe UI Black", 22), text_color="#28a745", anchor="w")
        self.total_label.pack(pady=(10, 20), padx=20, fill="x")


        # Action Buttons
        btn_frame = ctk.CTkFrame(right_frame, fg_color="transparent")
        btn_frame.pack(pady=5, fill="x")

        self.add_to_cart_btn = ctk.CTkButton(btn_frame, text="➕ Add to Cart", fg_color="#28a745", hover_color="#1e7e34", width=250, height=40,
                      font=("Segoe UI Bold", 16), command=self.confirm_rental, state="disabled")
        self.add_to_cart_btn.pack(pady=5)
        
        ctk.CTkButton(btn_frame, text="← Back to Fleet", fg_color="#334155", hover_color="#475569", width=250, height=35,
                      command=lambda: app.show_car_page()).pack(pady=5)
        
        # 💡 [สำคัญ] เริ่มต้นด้วยการตั้งค่าวันที่เริ่มต้นเป็นวันนี้
        self.selected_start_date = datetime.now().date()
        self.start_date_label.configure(text=self.selected_start_date.strftime('%Y-%m-%d'))
        self.check_availability()
        
    # 📅 Date Picker Helper
    def open_calendar(self, date_type):
        def grab_date():
            # ดึงวันที่จาก Calendar widget
            try:
                # tkcalendar ใช้ MM/dd/yy เป็นรูปแบบมาตรฐานในการส่งค่ากลับ
                selected_date_str = cal.get_date()
                selected_date = datetime.strptime(selected_date_str, '%m/%d/%y').date()
            except ValueError:
                messagebox.showerror("Invalid Date", "รูปแบบวันที่ไม่ถูกต้อง")
                return
            
            # ตรวจสอบว่าวันที่ที่เลือกถูกต้องตามเงื่อนไขหรือไม่
            is_valid = True
            error_msg = ""
            
            if date_type == "start":
                if self.selected_end_date and selected_date > self.selected_end_date:
                    is_valid = False
                    error_msg = "Start date cannot be after End date."
                
                # ไม่อนุญาตให้เลือกวันที่ผ่านไปแล้ว
                if selected_date < datetime.now().date():
                    is_valid = False
                    error_msg = "Start date cannot be in the past."
                
                if is_valid:
                    self.selected_start_date = selected_date
                    self.start_date_label.configure(text=selected_date.strftime('%Y-%m-%d'))
                
            elif date_type == "end":
                if self.selected_start_date and selected_date < self.selected_start_date:
                    is_valid = False
                    error_msg = "End date must be after Start date."
                
                if is_valid:
                    self.selected_end_date = selected_date
                    self.end_date_label.configure(text=selected_date.strftime('%Y-%m-%d'))

            if not is_valid:
                messagebox.showerror("Invalid Date", error_msg)
            else:
                top.destroy()
                self.check_availability()

        top = ctk.CTkToplevel(self.app)
        top.title(f"Select {date_type.capitalize()} Date")
        top.grab_set() 
        top.resizable(False, False)
        top.configure(fg_color="#1e293b")
        
        # 📅 สร้าง Calendar Widget
        # กำหนดวันที่เริ่มต้น
        initial_date = datetime.now().date()
        if date_type == "start" and self.selected_start_date:
            initial_date = self.selected_start_date
        elif date_type == "end" and self.selected_end_date:
            initial_date = self.selected_end_date
        
        # 💡 [แก้ไข] กำหนด mindate ให้ถูกต้องเมื่อเลือก End Date
        mindate_val = datetime.now().date()
        if date_type == "end" and self.selected_start_date:
             mindate_val = self.selected_start_date
             
        cal = Calendar(top, selectmode='day', 
                       date_pattern='MM/dd/yy', 
                       mindate=mindate_val,
                       year=initial_date.year,
                       month=initial_date.month,
                       day=initial_date.day)
                       
        cal.pack(pady=10, padx=10)
        
        ctk.CTkButton(top, text="Confirm Date", command=grab_date, fg_color=COLOR_PRIMARY, hover_color=COLOR_HOVER).pack(pady=10)
        
    # 💡 Availability and Calculation Logic
    def check_availability(self):
        # 1. รีเซ็ตสถานะ
        self.add_to_cart_btn.configure(state="disabled")
        self.availability_label.configure(text="🟡 Select dates to check availability", text_color="#ffc107")
        self.price, self.vat, self.total = None, None, None
        
        if not self.selected_start_date or not self.selected_end_date:
            self.calculate() # อัปเดต Summary เป็นค่าว่าง
            return

        # ตรวจสอบว่าวันที่เริ่มต้นมาก่อนวันที่สิ้นสุด
        if self.selected_start_date > self.selected_end_date:
            self.availability_label.configure(text="❌ Invalid Date Range!", text_color="#dc3545")
            self.calculate()
            return
            
        # 💡 [แก้ไข] ต้องมีจำนวนวันอย่างน้อย 1 วัน
        if (self.selected_end_date - self.selected_start_date).days < 0:
             self.availability_label.configure(text="❌ End date must be on or after Start date!", text_color="#dc3545")
             self.calculate()
             return

        start_str = self.selected_start_date.strftime('%Y-%m-%d')
        end_str = self.selected_end_date.strftime('%Y-%m-%d')
        
        # 2. ตรวจสอบการว่าง (เรียกใช้ฟังก์ชัน UTIL)
        is_available = is_car_available(self.car_id, start_str, end_str)

        if not is_available:
            self.availability_label.configure(text="❌ Not Available in this period!", text_color="#dc3545")
            self.calculate() # อัปเดต Summary เป็นค่าว่าง
            return
        
        self.availability_label.configure(text="✅ Available! Calculating price...", text_color="#28a745")
        self.add_to_cart_btn.configure(state="normal")
        self.calculate()

    def calculate(self):
        if not self.selected_start_date or not self.selected_end_date or (self.selected_end_date - self.selected_start_date).days < 0:
            days = 0
            # 💡 [แก้ไข] ตรวจสอบว่า delivery_fee_label ถูกสร้างแล้วหรือไม่ก่อนจะเรียก configure
            if self.delivery_fee_label: 
                self.delivery_fee_label.configure(text="Delivery Fee: -") 
                
            self.price_label.configure(text="Base Price (0 days): -")
            self.vat_label.configure(text="VAT (3%): -")
            self.total_label.configure(text="TOTAL DUE: -")
            return
            
        # คำนวณจำนวนวัน: +1 เพราะรวมวันเริ่มต้นด้วย
        days = (self.selected_end_date - self.selected_start_date).days + 1
        
        # 💡 [แก้ไข] เรียกใช้ get_price_info เพื่อให้ได้ราคารวม (price) และ rate_per_day
        price, rate_per_day = get_price_info(days, self.p1, self.p7, self.p15, self.p30)

        vat_rate = 0.03
        # 💡 [ปรับปรุง] ใช้ round() เพื่อปัดเศษค่า VAT
        vat = round(price * vat_rate)
        
        delivery_fee = 1500 if self.delivery_type.get() == "delivery" else 0
        total = price + vat + delivery_fee # รวมค่าจัดส่ง
        self.price, self.vat, self.total, self.delivery_fee = price, vat, total, delivery_fee

        delivery_text = f"Delivery Fee: {pretty_currency(delivery_fee)} THB"
        
        # 💡 [แก้ไข] เนื่องจากถูกสร้างใน __init__ แล้ว จึงเรียกใช้ configure ได้เลย
        self.delivery_fee_label.configure(text=delivery_text)
        
        # 💡 [แก้ไข] แสดง rate_per_day เป็นจำนวนเต็ม
        self.price_label.configure(text=f"Base Price ({days} days): {pretty_currency(price)} THB ({pretty_currency(rate_per_day)}/day)")
        self.vat_label.configure(text=f"VAT (3%): {pretty_currency(vat)} THB")
        self.total_label.configure(text=f"TOTAL DUE: {pretty_currency(total)} THB")

    def confirm_rental(self):
        # 💡 [แก้ไข] ตรวจสอบว่า self.price ถูกคำนวณแล้ว (ไม่ใช่ None)
        if self.price is None or not self.selected_start_date or not self.selected_end_date:
            messagebox.showwarning("Warning", "กรุณาเลือกวันที่และคำนวณราคาก่อน")
            return
            
        days = (self.selected_end_date - self.selected_start_date).days + 1
        start_str = self.selected_start_date.strftime('%Y-%m-%d')
        end_str = self.selected_end_date.strftime('%Y-%m-%d')

        # 💡 [สำคัญ] เพิ่ม 2 บรรทัดนี้เพื่อดึงค่าจัดส่ง
        delivery_type = self.delivery_type.get()
        delivery_fee = self.delivery_fee 
        
        # 💡 [แก้ไข] ควรเรียก check_availability() อีกครั้งก่อนบันทึกเพื่อความแน่ใจ
        if not is_car_available(self.car_id, start_str, end_str):
             messagebox.showerror("Error", "รถไม่ว่างในช่วงวันที่นี้อีกต่อไป กรุณาตรวจสอบอีกครั้ง")
             self.check_availability() # อัปเดต UI
             return
            
        local_c = conn.cursor()
        local_c.execute("""
            INSERT INTO rentals (username, car_id, days, start_date, end_date, total_price, vat, total_with_vat, delivery_type, delivery_fee, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending_cart')
        """, (
            self.app.current_user, self.car_id, days, start_str, end_str,
            self.price, self.vat, self.total, delivery_type, delivery_fee 
        ))
        conn.commit()
        messagebox.showinfo("Added to Cart", "เพิ่มรายการลงในตะกร้าเรียบร้อยแล้ว!")
        self.app.show_cart_page()


class SummaryPaymentFrame(ctk.CTkFrame):
    # 💡 เพิ่ม all_cart_ids=None ใน __init__
    def __init__(self, parent, app, rental_id, all_cart_ids=None):
        super().__init__(parent, fg_color=COLOR_BG)
        self.app = app
        self.rental_id = rental_id # ID ตัวแทน
        self.all_cart_ids = all_cart_ids if all_cart_ids else [rental_id] 
        self.countdown_time = 15
        self.timer_running = False
        self.upload_slip_path = None
        
        c = conn.cursor()
        
        # 💡 คำนวณยอดรวมของรายการทั้งหมดในตะกร้าที่ถูกส่งมา (ถ้ามีหลายรายการ)
        placeholders = ','.join('?' * len(self.all_cart_ids))
        # 📄 เพิ่ม start_date, end_date ในการ Query
        c.execute(f"""
            SELECT SUM(total_price), SUM(vat), SUM(total_with_vat), SUM(delivery_fee), status, GROUP_CONCAT(c.brand || ' ' || c.model || ' (' || r.days || ' days)')
            FROM rentals r JOIN cars c ON r.car_id = c.id WHERE r.id IN ({placeholders})
        """, self.all_cart_ids)

        summary_result = c.fetchone()
        
        if not summary_result or summary_result[0] is None:
            messagebox.showerror("Error", "ไม่พบข้อมูลการเช่าสำหรับการชำระเงิน")
            app.show_home_page()
            return
            
        price, vat, total_with_vat, total_delivery_fee, status, item_list_str = summary_result
        rid = rental_id # ใช้ ID ตัวแทน
        
        # 📄 ดึงวันที่เริ่มต้นและสิ้นสุดของรายการแรก (ใช้เป็นตัวแทน)
        c.execute("SELECT start_date, end_date, slip_path FROM rentals WHERE id=?", (rid,))
        date_info = c.fetchone()
        start_date = date_info[0] if date_info else 'N/A'
        end_date = date_info[1] if date_info else 'N/A'
        initial_slip_path = date_info[2]
        self.upload_slip_path = initial_slip_path


        ctk.CTkLabel(self, text="📄 Rental Summary & Payment", font=("Segoe UI Black", 30), 
                     text_color=COLOR_PRIMARY).pack(pady=(20, 15))
        
        main_frame = ctk.CTkFrame(self, fg_color=COLOR_SIDEBAR, corner_radius=15)
        main_frame.pack(padx=30, pady=15, fill="both", expand=True)
        main_frame.grid_columnconfigure(0, weight=1)
        main_frame.grid_columnconfigure(1, weight=1)

        # 1. Summary Box
        summary_box = ctk.CTkFrame(main_frame, fg_color="#334155", corner_radius=10, border_color=COLOR_PRIMARY, border_width=2)
        summary_box.grid(row=0, column=0, sticky="nsew", padx=20, pady=20)
        
        ctk.CTkLabel(summary_box, text="Booking Details", font=("Segoe UI Black", 20), text_color=COLOR_PRIMARY).pack(pady=(15, 10))
        
        # 📄 คำนวณจำนวนวันรวม
        total_days_query = c.execute(f"SELECT SUM(days) FROM rentals WHERE id IN ({placeholders})", self.all_cart_ids).fetchone()
        total_days = total_days_query[0] if total_days_query else 0
        
        info = f"""
Order ID (Representative): {rid}
Items: {len(self.all_cart_ids)} Car(s)
Duration: {total_days} Day(s)
Start Date: {start_date}
End Date: {end_date}

---

Price (Before VAT): {pretty_currency(price)} THB

Delivery Fee: {pretty_currency(total_delivery_fee)} THB  

VAT (3%): {pretty_currency(vat)} THB

TOTAL DUE: {pretty_currency(total_with_vat)} THB
"""
        ctk.CTkLabel(summary_box, text=info, font=("Segoe UI", 16), justify="left").pack(padx=20, pady=10)
        
        status_color = "#28a745" if status == "paid" else "#dc3545"
        status_text = "STATUS: PAID" if status == "paid" else "STATUS: UNPAID"
        ctk.CTkLabel(summary_box, text=status_text, font=("Segoe UI Black", 22), text_color=status_color).pack(pady=(10, 20))
        
        if status == "paid":
            # 💡 [ใหม่] ปุ่มดาวน์โหลดใบเสร็จเมื่อชำระเงินแล้ว
             ctk.CTkButton(summary_box, text="⬇️ Download Receipt (PDF)", 
                           fg_color=COLOR_ACCENT, hover_color="#3b82f6", height=40,
                           command=lambda: self.download_receipt(rid, price, vat, total_with_vat, total_delivery_fee, item_list_str, start_date, end_date)).pack(pady=(0, 15))


        # 2. Payment/Action Area
        payment_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        payment_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        
        if status == "unpaid":
            ctk.CTkLabel(payment_frame, text="💳 Proceed to Payment", font=("Segoe UI Bold", 24), text_color=TEXT_COLOR).pack(pady=(0, 15), anchor="w")
            self.build_payment_controls(payment_frame, total_with_vat)
            self.check_initial_slip_status() # 💡 ตรวจสอบสลิปที่อาจแนบไว้ก่อนหน้า
        else:
            ctk.CTkLabel(payment_frame, text="✅ Payment Completed", font=("Segoe UI Black", 28), text_color="#28a745").pack(pady=(50, 20))
            ctk.CTkLabel(payment_frame, text="Thank you for your business!", font=("Segoe UI", 16)).pack(pady=5)
        
        ctk.CTkButton(self, text="← Back to History", fg_color="#334155", hover_color="#475569", 
                      width=250, command=lambda: app.show_history_page()).pack(pady=10)

    def build_payment_controls(self, parent_frame, total_amount):
        ctk.CTkLabel(parent_frame, text=f"Amount Due: {pretty_currency(total_amount)} THB", font=("Segoe UI Black", 15), text_color="#dc3545").pack(pady=5, anchor="w")
        
        ctk.CTkLabel(parent_frame, text="Select Payment Method:", font=("Segoe UI", 16)).pack(pady=(10, 8), anchor="w")

        self.method = tk.StringVar(value="QR Code")
        method_frame = ctk.CTkFrame(parent_frame, fg_color="#334155", corner_radius=10)
        method_frame.pack(pady=10, fill="x")

        for m in ["QR Code", "Bank Transfer", "Credit Card (Simulated)"]:
            ctk.CTkRadioButton(method_frame, text=m, variable=self.method, value=m, command=self.show_payment_method).pack(anchor="w", padx=15, pady=5)

        self.display_area = ctk.CTkFrame(parent_frame, fg_color="#111111", corner_radius=10)
        self.display_area.pack(pady=15, fill="both", expand=True)

        self.upload_btn = ctk.CTkButton(parent_frame, text="📎 Upload Payment Slip", fg_color=COLOR_PRIMARY, hover_color=COLOR_HOVER, command=self.upload_slip)
        self.upload_btn.pack(pady=8, fill="x")
        
        self.slip_status_label = ctk.CTkLabel(parent_frame, text="Status: No slip attached", text_color="#ffc107")
        self.slip_status_label.pack(pady=5, anchor="w")
        
        self.confirm_paid_btn = ctk.CTkButton(parent_frame, text="✅ Confirm Payment", fg_color="#28a745", hover_color="#1e7e34", command=self.complete_payment, state="disabled")
        self.confirm_paid_btn.pack(pady=10, fill="x")

        self.show_payment_method()

    # --- Payment Methods ---
    def show_payment_method(self):
        # ไม่มีการนับถอยหลังในการปรับปรุงนี้
        
        for widget in self.display_area.winfo_children():
            widget.destroy()

        method = self.method.get()

        if method == "QR Code":
            self.show_qr_code_payment()
        elif method == "Bank Transfer":
            self.show_bank_transfer()
        elif method == "Credit Card (Simulated)":
            self.show_fake_credit()
    
    def upload_slip(self):
        p = filedialog.askopenfilename(title="Choose payment slip image", filetypes=[("Images",".png;.jpg;*.jpeg")])
        if not p: return
        
        # 💡 คัดลอกและบันทึกสลิป (ใช้ ID ตัวแทน)
        dest = copy_payment_slip(p, self.rental_id) 
        
        if dest:
            self.upload_slip_path = dest
            self.slip_status_label.configure(text=f"Status: Slip attached (Ready to confirm)", text_color="#28a745")
            self.confirm_paid_btn.configure(state="normal")
            messagebox.showinfo("Slip Uploaded", "สลิปถูกแนบเรียบร้อยแล้ว กรุณากดยืนยันการชำระเงิน")
        else:
            messagebox.showerror("Error", "ไม่สามารถคัดลอกไฟล์สลิปได้")
            
    def check_initial_slip_status(self):
        # ตรวจสอบว่ามีสลิปแนบอยู่แล้วหรือไม่
        if self.upload_slip_path:
            if os.path.exists(self.upload_slip_path):
                 self.slip_status_label.configure(text="Status: Slip already attached", text_color="#28a745")
                 self.confirm_paid_btn.configure(state="normal")
                 # 💡 เปิดให้ผู้ใช้สามารถอัปโหลดใหม่ได้หากต้องการ
                 # self.upload_btn.configure(state="disabled") 
            else:
                 # กรณี path มีอยู่แต่ไฟล์ไม่อยู่
                 self.upload_slip_path = None
                 self.slip_status_label.configure(text="Status: Previous slip not found. Please upload again.", text_color="#ffc107")
                 self.confirm_paid_btn.configure(state="disabled")

    def show_qr_code_payment(self):
        ctk.CTkLabel(self.display_area, text="📱 Scan QR Code (Simulated)", font=("Segoe UI Bold", 18), text_color=COLOR_PRIMARY).pack(pady=10)

        try:
            # 💡 [แก้ไข] เปลี่ยนชื่อไฟล์ให้ถูกต้อง
            img = Image.open(os.path.join(ASSETS_DIR, "fake_qr.jpg")) 
            # 💡 [แก้ไข] ปรับเป็น Image.Resampling.LANCZOS แทน Image.LANCZOS
            img = img.resize((200, 200), Image.Resampling.LANCZOS) 
            qr_img = ctk.CTkImage(light_image=img, size=(200, 200))
            qr_label = ctk.CTkLabel(self.display_area, image=qr_img, text="")
            qr_label.image = qr_img
            qr_label.pack(pady=10)
            self.qr_img_ref = qr_img
        except Exception as e:
            ctk.CTkLabel(self.display_area, text=f"[QR Image Missing: assets/fake_qr.jpg]", text_color="gray").pack(pady=10)

    def show_bank_transfer(self):
        info = "🏦 Bank: DELUX BANK\nAccount Name: DELUX CAR RENTAL\nAccount No: 123-456-7890\n\nUpload slip and click 'Confirm Payment'."
        ctk.CTkLabel(self.display_area, text=info, font=("Segoe UI", 16), justify="left", text_color="white").pack(pady=15, padx=20)

    def show_fake_credit(self):
        ctk.CTkLabel(self.display_area, text="💳 Enter Card Details (Simulated)", font=("Segoe UI Bold", 18), text_color=COLOR_PRIMARY).pack(pady=10)
        frame = ctk.CTkFrame(self.display_area, fg_color="#222", corner_radius=10)
        frame.pack(pady=10, padx=20)
        ctk.CTkLabel(frame, text="Card Number:", text_color="white").grid(row=0, column=0, padx=6, pady=6)
        ctk.CTkEntry(frame, width=220).grid(row=0, column=1, padx=6, pady=6)
        ctk.CTkLabel(frame, text="Name on Card:", text_color="white").grid(row=1, column=0, padx=6, pady=6)
        ctk.CTkEntry(frame, width=220).grid(row=1, column=1, padx=6, pady=6)
        ctk.CTkLabel(frame, text="Expiry / CVV:", text_color="white").grid(row=2, column=0, padx=6, pady=6)
        ctk.CTkEntry(frame, width=100).grid(row=2, column=1, padx=6, pady=6)
        
        ctk.CTkLabel(self.display_area, text="*After submitting details, upload slip and confirm.", font=("Segoe UI", 12)).pack(pady=10)

    def complete_payment(self):
        if not self.upload_slip_path:
            messagebox.showwarning("Warning", "กรุณาแนบสลิปการชำระเงินก่อนยืนยัน")
            return
            
        c = conn.cursor()
        
        try:
            # 💡 อัปเดตสถานะเป็น 'paid' สำหรับรายการตัวแทนและบันทึก slip_path
            c.execute("UPDATE rentals SET status='paid', slip_path=?, return_status='pending' WHERE id=?", (self.upload_slip_path, self.rental_id))
            
            # 💡 อัปเดตรายการอื่น ๆ ในตะกร้า
            other_ids = [rid for rid in self.all_cart_ids if rid != self.rental_id]
            if other_ids:
                # 💡 อัปเดตสถานะ 'paid' และ return_status เป็น 'pending' สำหรับรายการที่เหลือ
                c.execute(f"UPDATE rentals SET status='paid', return_status='pending' WHERE id IN ({','.join('?' * len(other_ids))})", other_ids)
                
            conn.commit()

            messagebox.showinfo("Success", "Payment successful! Your cars are booked and slip attached.")
            self.app.show_history_page()
            
        except Exception as e:
            # 🛡️ [Transaction Management] Rollback หากมีข้อผิดพลาด
            conn.rollback()
            messagebox.showerror("Error", f"Could not finalize payment: {e}")

    def download_receipt(self, rid, price, vat, total_with_vat, total_delivery_fee, item_list_str, start_date, end_date):
        
        # 1. เปิด File Save Dialog เพื่อเลือกตำแหน่งบันทึกไฟล์ PDF
        file_path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            initialfile=f"receipt_rental_{rid}_{datetime.now().strftime('%Y%m%d')}.pdf",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
            title="Save Rental Receipt as PDF"
        )

        if not file_path:
            return

        try:
            # 2. เริ่มต้น Canvas (พื้นที่วาด) ของ PDF
            c = canvas.Canvas(file_path, pagesize=A4)
            width, height = A4

            # 💡 [START - CODE CHANGE]
            
            # --- 1.1 ดึงข้อมูลผู้เช่าเพิ่มเติม: ชื่อจริง, นามสกุล, ที่อยู่ ---
            cursor = conn.cursor()
            # 🚨 [สำคัญ] ดึง first_name, last_name, address
            cursor.execute("SELECT first_name, last_name, address FROM users WHERE username=?", (self.app.current_user,))
            user_info = cursor.fetchone()
            
            # กำหนดค่าเริ่มต้นเพื่อป้องกัน None
            first_name, last_name, user_address = user_info if user_info else ("", "", "")
            full_name = f"{first_name} {last_name}".strip() if first_name or last_name else self.app.current_user
            
            # 💡 [END - CODE CHANGE]
            
            # ----------------------------------------------------
            # 1. HEADER & INFO BLOCK (ตำแหน่ง Y ถูกกำหนดอย่างถูกต้องแล้ว)
            # ----------------------------------------------------
            current_y = height - 50
            
            # --- Company Title ---
            c.setFont("Helvetica-Bold", 24)
            c.setFillColor(COLOR_PRIMARY)
            c.drawString(50, current_y, "DELUX CAR RENTAL")
            current_y -= 25
            
            c.setFont("Helvetica", 14)
            c.setFillColor(colors.black)
            c.drawString(50, current_y, "Premium Rental Service Receipt")
            current_y -= 15
            
            # --- Tax ID & Address ---
            c.setFont("Helvetica", 10)
            c.drawString(50, current_y, f"Tax ID: {COMPANY_TAX_ID}") 
            c.drawString(width - 250, current_y, f"Date Issued: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            current_y -= 13
            c.drawString(50, current_y, f"Address: {COMPANY_ADDRESS}")
            current_y -= 15 # เว้นบรรทัด
            
            # --- Order/Renter Info ---
            c.setFont("Helvetica", 12)
            c.drawString(50, current_y, f"Order ID (Representative): {rid}")
            current_y -= 15
            
            # 💡 [START - CODE CHANGE]
            # 🚨 [สำคัญ] ใช้ฟังก์ชัน draw_thai_string ที่อยู่ใน Global Scope
            
            # แสดง ชื่อ-นามสกุล (ใช้ฟังก์ชันวาดภาษาไทย)
            draw_thai_string(c, 50, current_y, f"Renter: {full_name}") 
            current_y -= 18
            
            # แสดง ที่อยู่ (ใช้ฟังก์ชันวาดภาษาไทย)
            draw_thai_string(c, 50, current_y, f"Renter Address: {user_address}")
            current_y -= 18
            c.setStrokeColor(COLOR_PRIMARY)
            c.line(50, current_y, width - 50, current_y)
            current_y -= 20
            
            # ----------------------------------------------------
            # 2. RENTAL DETAILS TABLE (ใช้ Table Style และการกำหนดตำแหน่งใหม่)
            # ----------------------------------------------------
            
            # ... (โค้ดดึงข้อมูลรถเดิม - ไม่ได้ถูกแก้ไข) ...
            cursor = conn.cursor()
            placeholders = ','.join('?' * len(self.all_cart_ids))
            cursor.execute(f"""
                SELECT c.brand, c.model, r.days, r.start_date, r.end_date, c.price_1day, c.price_7day, c.price_15day, c.price_30day
                FROM rentals r JOIN cars c ON r.car_id = c.id WHERE r.id IN ({placeholders})
            """, self.all_cart_ids)
            
            data = [
                ['Item (Car Model)', 'Days', 'Rate / Day (THB)', 'Subtotal (THB)'],
            ]
            
            total_items_price = 0
            
            for brand, model, days, s_date, e_date, p1, p7, p15, p30 in cursor.fetchall():
                item_price, rate_per_day = get_price_info(days, p1, p7, p15, p30)
                item_subtotal = item_price 
                total_items_price += item_subtotal
                
                data.append([
                    f"{brand} {model} ({s_date} - {e_date})", 
                    days, 
                    pretty_currency(rate_per_day), 
                    pretty_currency(item_subtotal)
                ])
            
            # 🚨 [สำคัญ] เรียกใช้ create_thai_table ที่อยู่ใน Global Scope
            table = create_thai_table(data, colWidths=[300, 50, 100, 100])
            
            table_w, table_h = table.wrapOn(c, width, height)
        
            # วาด Table
            table_x = 20
            table_y = current_y - table_h 
            table.drawOn(c, table_x, table_y)
            
            # ----------------------------------------------------
            # 3. PRICE SUMMARY (แก้ไขการจัดวางใหม่ให้สมดุลและสัมพันธ์กับตาราง)
            # ----------------------------------------------------
            
            # 💡 [สำคัญ] กำหนดตำแหน่ง Y ให้ Summary Block เริ่มต้นใต้ตารางทันที
            current_y = table_y - 30 
        
            SUMMARY_BLOCK_WIDTH = 280 
            summary_start_x = width - SUMMARY_BLOCK_WIDTH - 30 
            # 💡 [แก้ไข] ปรับตำแหน่งวาดตัวเลขให้ห่างจากขอบขวาเข้ามา 20pt (เพื่อความสมมาตร)
            value_x = width - 50 
            
            # วาด Summary:
            c.setFont("Helvetica-Bold", 14) 
            c.setFillColor(colors.black)
            c.drawString(summary_start_x, current_y, "Summary:")
            current_y -= 25 
            
            c.setFont("Helvetica", 12) 
            
            # Price (Before VAT)
            c.drawString(summary_start_x, current_y, f"Price (Before VAT):")
            c.drawRightString(value_x, current_y, f"{pretty_currency(price)}") 
            current_y -= 18 
            
            # --- Delivery Fee ---
            c.setFillColor(colors.blue) 
            c.drawString(summary_start_x, current_y, f"Delivery Fee:")             
            c.drawRightString(value_x, current_y, f"{pretty_currency(total_delivery_fee)}") 
            c.setFillColor(colors.black) 
            current_y -= 18 
            
            # VAT
            c.drawString(summary_start_x, current_y, f"VAT (3%):")
            c.drawRightString(value_x, current_y, f"{pretty_currency(vat)}") 
            current_y -= 15
            
            # --- TOTAL ---
            c.setStrokeColor(colors.black) 
            # 💡 [แก้ไข] วาดเส้นแบ่งให้กว้างเต็ม Summary Block
            c.line(summary_start_x, current_y, value_x, current_y) 
            current_y -= 20 

            c.setFont("Helvetica-Bold", 14) 
            c.setFillColor(colors.red) 
            c.drawString(summary_start_x, current_y, "TOTAL PAID ")
            c.drawRightString(value_x, current_y, f"{pretty_currency(total_with_vat)} THB") 
            c.setFillColor(colors.black)
            
            # ----------------------------------------------------
            # 4. FOOTER (ถูกวาดที่ตำแหน่งตายตัว 50, 80 / 50, 65 / 50, 50)
            # ----------------------------------------------------
            
            c.setFont("Helvetica", 10)
            c.drawString(50, 80, f"Payment Method: Paid via Delux's System")
            c.drawString(50, 65, "Signature: _________________________")
            c.setFont("Helvetica-Oblique", 10)
            c.drawString(50, 50, "This is a computer generated receipt. Thank you for your business.") 
            
            # 3. สั่งบันทึกไฟล์และปิด Canvas
            c.showPage()
            c.save()
            
            messagebox.showinfo("Success", f"PDF Receipt saved successfully to:\n{file_path}")

        except ImportError:
             messagebox.showerror("Error", "The 'reportlab' library is not installed. Please install it using: pip install reportlab")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save PDF receipt: {e}")


class HistoryFrame(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=COLOR_BG)
        self.app = app
        self.tv = None 
        
        ctk.CTkLabel(self, text="Rental History", font=("Segoe UI Black", 30), text_color=COLOR_PRIMARY).pack(pady=(20, 5)) 
        
        frame = ctk.CTkFrame(self, fg_color=COLOR_SIDEBAR, corner_radius=15)
        frame.pack(padx=20, pady=15, fill="both", expand=True)

        tk_frame = tk.Frame(frame, bg=COLOR_SIDEBAR)
        tk_frame.pack(fill="both", expand=True, padx=15, pady=15)

        style = ttk.Style()
        try: style.theme_use("clam")
        except: pass
            
        style.configure("Treeview", background="#334155", foreground=TEXT_COLOR, fieldbackground="#334155", borderwidth=0, rowheight=30)
        style.configure("Treeview.Heading", background=COLOR_BG, foreground=COLOR_PRIMARY, font=("Arial", 11, "bold"))
        style.map('Treeview', background=[('selected', COLOR_ACCENT)])
        
        # 📄 [แก้ไข] เพิ่ม start_date และ end_date
        cols = ("rid", "Car", "Start Date", "End Date", "Total (THB)", "Status", "Return Status") 
        self.tv = ttk.Treeview(tk_frame, columns=cols, show="headings", height=15)
        
        headings_text = ("No.", "Car", "Start Date", "End Date", "Total (THB)", "Status", "Return Status")
        for col, heading in zip(cols, headings_text):
            self.tv.heading(col, text=heading)   

        self.tv.column("rid", width=50, anchor="center")
        self.tv.column("Car", width=200)
        self.tv.column("Start Date", width=120, anchor="center")
        self.tv.column("End Date", width=120, anchor="center")
        self.tv.column("Total (THB)", width=120, anchor="e")
        self.tv.column("Status", width=100, anchor="center")
        self.tv.column("Return Status", width=100, anchor="center") 

        self.tv.pack(fill="both", expand=True)

        def show_summary(event):
            selected = self.tv.selection() 
            if selected:
                # 💡 [แก้ไข] ใช้ item ID ซึ่งถูกกำหนดให้เป็น rental ID ใน load_history
                rental_id_str = self.tv.focus() 
                try:
                    rental_id = int(rental_id_str)
                    # 💡 [แก้ไข] ส่ง ID รายการเช่าตัวแทน (rental_id)
                    self.app.show_summary_page(rental_id)
                except ValueError:
                    # 💡 [ปรับปรุง] ถ้า ID ไม่เป็นตัวเลข (เช่น ID 1, 2 ที่ถูกสร้างเป็น string)
                    messagebox.showerror("Error", "Internal ID not found or invalid.") 
        
        self.tv.bind("<Double-1>", show_summary)
        
        self.load_history()

        bottom_btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        bottom_btn_frame.pack(pady=15) 

        # 1. จัดวางปุ่ม "Back to Home" ก่อน (จะอยู่ทางซ้าย)
        ctk.CTkButton(bottom_btn_frame, 
                      text="← Back to Home", 
                      fg_color="#334155", 
                      hover_color="#475569", 
                      width=250, 
                      command=lambda: app.show_home_page()).pack(side="left", padx=10) 

        # 2. จัดวางปุ่ม "คืนรถที่เลือก" ตามมา (จะอยู่ทางขวา)
        self.return_btn = ctk.CTkButton(
            bottom_btn_frame, 
            text="🚗 คืนรถที่เลือก",
            fg_color="#28a745",
            hover_color="#1e7e34",
            width=250,
            command=self.return_car
        )
        self.return_btn.pack(side="left", padx=10) # จัดวางด้านซ้ายถัดไป

    # ฟังก์ชันคืนรถ (เพิ่ม Penalty Logic)
    def return_car(self):
        selected = self.tv.selection()
        if not selected:
            messagebox.showwarning("Select", "กรุณาเลือกรายการที่จะคืนรถ")
            return

        rid_str = self.tv.focus() 
        try:
            rid = int(rid_str)
        except ValueError:
             messagebox.showerror("Error", "Invalid rental ID.")
             return
             
        item = self.tv.item(selected[0], "values")
        current_return_status_display = item[6]

        if 'คืนแล้ว' in current_return_status_display:
             messagebox.showinfo("Returned", "รถคันนี้ถูกคืนไปแล้ว")
             return
        
        c = conn.cursor()
        c.execute("SELECT status, end_date, car_id FROM rentals WHERE id=?", (rid,))
        r = c.fetchone()
        
        if not r: return
        
        status, end_date_str, car_id = r
        
        if status != 'paid':
            messagebox.showerror("Error", "ไม่สามารถคืนรถที่ยังไม่ได้ชำระเงินได้")
            return

        # 📄 [Penalty Logic] ตรวจสอบการคืนล่าช้า
        return_date = datetime.now().date()
        expected_end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        
        late_days = max(0, (return_date - expected_end_date).days)
        penalty = 0
        penalty_msg = ""
        
        if late_days > 0:
            # 💡 สมมติค่าปรับ: 2 เท่าของราคารายวันของ Tier 1 (ราคา 1 วัน)
            c.execute("""
                SELECT price_1day FROM cars WHERE id=?
            """, (car_id,))
            price_1day_result = c.fetchone()
            if price_1day_result:
                price_1day = price_1day_result[0]
                
                penalty_per_day = price_1day * 2
                penalty = late_days * penalty_per_day
                
                penalty_msg = f"\n⚠️ คืนล่าช้า {late_days} วัน. ค่าปรับ: {pretty_currency(penalty_per_day)} x {late_days} = {pretty_currency(penalty)} THB."
            else:
                penalty_msg = "\n⚠️ คืนล่าช้า. ไม่สามารถคำนวณค่าปรับได้ (Car data missing)."
        
        # 2. ยืนยันการคืนรถ
        if not messagebox.askyesno("Confirm Return", f"ยืนยันการคืนรถ ID {rid} ณ วันที่ {return_date.strftime('%Y-%m-%d')}?{penalty_msg}"):
             return

        # 3. อัปเดตสถานะและจัดการค่าปรับ (ถ้ามี)
        
        c.execute(
            "UPDATE rentals SET return_status='returned' WHERE id=?", 
            (rid,)
        )
        conn.commit()

        messagebox.showinfo("Returned", f"ทำการคืนรถเรียบร้อยแล้ว!{penalty_msg}")
        self.load_history()

    def load_history(self):
        # ล้างข้อมูลเดิม
        for i in self.tv.get_children():
            self.tv.delete(i)
        
        c = conn.cursor()
        # 📄 [แก้ไข] เพิ่ม start_date และ end_date ในการ Query
        c.execute('''SELECT rentals.id, cars.brand, cars.model, rentals.start_date, rentals.end_date, rentals.total_with_vat, rentals.status, rentals.return_status
                            FROM rentals JOIN cars ON rentals.car_id = cars.id
                            WHERE rentals.username=? AND rentals.status IN ('paid', 'cancelled', 'unpaid')
                            ORDER BY rentals.id DESC''', (self.app.current_user,)) # 💡 เรียงตาม ID DESC และรวม 'unpaid'

        self.tv.tag_configure('paid', foreground='#28a745')
        self.tv.tag_configure('unpaid', foreground=COLOR_PRIMARY)
        self.tv.tag_configure('cancelled', foreground='#dc3545')
        self.tv.tag_configure('returned', foreground='#17a2b8', font=('Arial', 10, 'bold')) 
        self.tv.tag_configure('pending', foreground='#ffc107', font=('Arial', 10, 'bold')) 

        row_index = 1 
        
        for row in c.fetchall():
            rid, brand, model, start_date, end_date, total_with_vat, status, return_status = row
            carname = f"{brand} {model}" 
            
            if status == 'paid':
                display_status = "ชำระแล้ว"
            elif status == 'cancelled':
                display_status = "ยกเลิก"
            elif status == 'unpaid':
                 display_status = "รอชำระเงิน"
            else:
                display_status = status.capitalize()
            
            if status == 'paid':
                display_return_status = "✅ คืนแล้ว" if return_status == 'returned' else "🟡 ยังไม่คืน"
            elif status == 'unpaid':
                 display_return_status = "N/A (รอชำระ)"
            else:
                display_return_status = "N/A"

            tags = (status, return_status) 
            
            self.tv.insert("", "end", 
                        values=(row_index, carname, start_date, end_date, pretty_currency(total_with_vat), display_status, display_return_status), 
                        tags=tags,
                        iid=rid) 
            
            row_index += 1


class ProfileFrame(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=COLOR_BG)
        self.app = app
        ctk.CTkLabel(self, text="👤 Profile", font=("Segoe UI Black", 30), text_color=COLOR_PRIMARY).pack(pady=(20, 15))
        
        frame = ctk.CTkFrame(self, fg_color=COLOR_SIDEBAR, corner_radius=15, border_color="#334155", border_width=1)
        frame.pack(padx=20, pady=12)

        local_c = conn.cursor()
        # 💡 [แก้ไข/ยืนยัน] ดึงคอลัมน์ใหม่: first_name, last_name, id_card_num, address 
        # (แม้ Admin จะไม่ใช้ แต่ก็ต้องดึงมาเพื่อไม่ให้เกิด Error ในส่วนของ User)
        local_c.execute("SELECT email, tel, profile_pic, first_name, last_name, id_card_num, address, role FROM users WHERE username=?", (app.current_user,))
        # 🚨 [แก้ไข] ต้องรับค่า role ที่ดึงมาเพิ่ม 1 คอลัมน์
        r = local_c.fetchone() or ("", "", None, "", "", "", "", "user")
        email, tel, pic, first_name, last_name, id_card_num, address, role = r 

        self.pic_label = ctk.CTkLabel(frame, text="No Image", width=180, height=180, fg_color="#334155")
        # 🚨 [แก้ไข] ปรับ rowspan ให้ครอบคลุมทุกช่องข้อมูล (7 แถวข้อมูล + 1 ปุ่ม = 8 แถว)
        self.pic_label.grid(row=0, column=0, rowspan=9, padx=20, pady=20) 
        self.load_profile_image(pic)

        # 💡 [แก้ไข] เปลี่ยนเป็น CTkEntry เพื่อให้แก้ไข Username ได้
        ctk.CTkLabel(frame, text="Username:", anchor="w", font=("Segoe UI Bold", 14), text_color=COLOR_ACCENT).grid(row=0, column=1, sticky="w", padx=6, pady=5)
        self.ent_username = ctk.CTkEntry(frame, width=320, fg_color="#334155", border_width=0)
        self.ent_username.grid(row=0, column=2, padx=10, pady=5, sticky="w")
        self.ent_username.insert(0, app.current_user)
        
        # 💡 [ใหม่] เก็บชื่อผู้ใช้เดิมไว้สำหรับใช้ใน WHERE clause
        self.original_username = app.current_user 

        ctk.CTkLabel(frame, text="Email:", anchor="w", font=("Segoe UI Bold", 14)).grid(row=1, column=1, sticky="w", padx=6)
        self.ent_email = ctk.CTkEntry(frame, width=320, fg_color="#334155", border_width=0)
        self.ent_email.grid(row=1, column=2, padx=10, pady=8)
        self.ent_email.insert(0, email)

        ctk.CTkLabel(frame, text="Tel:", anchor="w", font=("Segoe UI Bold", 14)).grid(row=2, column=1, sticky="w", padx=6)
        self.ent_tel = ctk.CTkEntry(frame, width=320, fg_color="#334155", border_width=0)
        self.ent_tel.grid(row=2, column=2, padx=10, pady=8)
        self.ent_tel.insert(0, tel)
        
        # --- 💡 [ใหม่] แยกส่วนของ User Data เท่านั้น (ถ้าเป็น Admin จะข้ามส่วนนี้ไป) ---
        if role == "user":
            row_offset = 3 
            
            # First Name (row 3)
            ctk.CTkLabel(frame, text="First Name:", anchor="w", font=("Segoe UI Bold", 14)).grid(row=row_offset, column=1, sticky="w", padx=6)
            self.ent_fname = ctk.CTkEntry(frame, width=320, fg_color="#334155", border_width=0)
            self.ent_fname.grid(row=row_offset, column=2, padx=10, pady=8)
            self.ent_fname.insert(0, first_name)

            # Last Name (row 4)
            ctk.CTkLabel(frame, text="Last Name:", anchor="w", font=("Segoe UI Bold", 14)).grid(row=row_offset + 1, column=1, sticky="w", padx=6)
            self.ent_lname = ctk.CTkEntry(frame, width=320, fg_color="#334155", border_width=0)
            self.ent_lname.grid(row=row_offset + 1, column=2, padx=10, pady=8)
            self.ent_lname.insert(0, last_name)
            
            # ID Card No. (row 5)
            ctk.CTkLabel(frame, text="ID Card No.:", anchor="w", font=("Segoe UI Bold", 14)).grid(row=row_offset + 2, column=1, sticky="w", padx=6)
            self.ent_id_card = ctk.CTkEntry(frame, width=320, fg_color="#334155", border_width=0)
            self.ent_id_card.grid(row=row_offset + 2, column=2, padx=10, pady=8)
            self.ent_id_card.insert(0, id_card_num)
            
            # Address (row 6)
            ctk.CTkLabel(frame, text="Address:", anchor="w", font=("Segoe UI Bold", 14)).grid(row=row_offset + 3, column=1, sticky="w", padx=6)
            self.ent_addr = ctk.CTkEntry(frame, width=320, fg_color="#334155", border_width=0)
            self.ent_addr.grid(row=row_offset + 3, column=2, padx=10, pady=8)
            self.ent_addr.insert(0, address)
            
            # 💡 [ใหม่] Placeholder เพื่อเก็บ Reference ของ Entry สำหรับ User
            self.ent_fname_ref = self.ent_fname
            self.ent_lname_ref = self.ent_lname
            self.ent_id_card_ref = self.ent_id_card
            self.ent_addr_ref = self.ent_addr
            
            # ตำแหน่งปุ่ม Change Password สำหรับ User
            pass_btn_row = row_offset + 4
            
        else: # Admin (role == "admin")
            # 💡 [ใหม่] Placeholder สำหรับ Admin (เพื่อให้ save_profile ไม่เกิด AttributeError)
            self.ent_fname_ref = self.ent_lname_ref = self.ent_id_card_ref = self.ent_addr_ref = None
            # ตำแหน่งปุ่ม Change Password สำหรับ Admin
            pass_btn_row = 3
        
        # Change Password Button
        ctk.CTkButton(frame, text="Change Password", fg_color="#dc3545", hover_color="#c82333", corner_radius=10, command=self.change_password).grid(row=pass_btn_row, column=1, columnspan=2, padx=10, pady=(10, 20), sticky="ew")

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=12)
        ctk.CTkButton(btn_frame, text="Upload Picture", fg_color=COLOR_ACCENT, hover_color="#3b82f6",
                      corner_radius=12, command=self.upload_picture).pack(side="left", padx=6)
        ctk.CTkButton(btn_frame, text="Save Profile", fg_color=COLOR_PRIMARY, hover_color=COLOR_HOVER,
                      corner_radius=12, command=self.save_profile).pack(side="left", padx=6)
        

    def change_password(self):
        def save_new_pass():
            old = ent_old.get().strip()
            new = ent_new.get().strip()
            self._save_new_password(old, new, top) 

        top = ctk.CTkToplevel(self.app)
        top.title("Change Password")
        top.geometry("400x250")
        top.grab_set() 
        top.resizable(False, False)
        top.configure(fg_color="#0f172a")

        ctk.CTkLabel(top, text="Change Password", font=("Segoe UI Black", 18), text_color=COLOR_PRIMARY).pack(pady=10)
        frame = ctk.CTkFrame(top, fg_color="#1e293b")
        frame.pack(padx=10, pady=8, fill="x")
        
        ctk.CTkLabel(frame, text="Old Password:").grid(row=0, column=0, padx=10, pady=5, sticky="w")
        ent_old = ctk.CTkEntry(frame, width=240, show="*")
        ent_old.grid(row=0, column=1, padx=6, pady=5)
        
        ctk.CTkLabel(frame, text="New Password:").grid(row=1, column=0, padx=10, pady=5, sticky="w")
        ent_new = ctk.CTkEntry(frame, width=240, show="*")
        ent_new.grid(row=1, column=1, padx=6, pady=5)
        
        ctk.CTkButton(top, text="Save New Password", fg_color=COLOR_PRIMARY, hover_color=COLOR_HOVER, command=save_new_pass).pack(pady=10)

    # 💡 [โค้ดใหม่] เมธอดส่วนตัวสำหรับจัดการการบันทึกรหัสผ่าน
    def _save_new_password(self, old, new, toplevel_window):
        c.execute("SELECT password FROM users WHERE username=?", (self.app.current_user,))
        r = c.fetchone()
        if not r:
            messagebox.showerror("Error", "User not found.")
            return

        hashed_pass = r[0]
        
        if not check_password(old, hashed_pass): 
            messagebox.showerror("Error", "Incorrect old password.")
            return
        
        is_strong, reason = is_strong_password(new)
        if not is_strong:
            messagebox.showerror("Error", reason)
            return
        
        new_hashed_pass = hash_password(new)
        c.execute("UPDATE users SET password=? WHERE username=?", (new_hashed_pass, self.app.current_user))
        conn.commit()
        messagebox.showinfo("Success", "Password changed successfully!")
        toplevel_window.destroy()

    def load_profile_image(self, path):
        if path and os.path.exists(path):
            try:
                img = Image.open(path).convert("RGBA")
                # 💡 [แก้ไข] ปรับเป็น Image.Resampling.LANCZOS แทน Image.LANCZOS
                img = img.resize((140,140), Image.Resampling.LANCZOS)
                ctk_img = ctk.CTkImage(light_image=img, size=(140,140))
                self.pic_label.configure(image=ctk_img, text="")
                self.pic_label.image = ctk_img
            except Exception:
                self.pic_label.configure(text="(bad image)", image=None)
        else:
            self.pic_label.configure(text="No Image", image=None)

    def upload_picture(self):
        p = filedialog.askopenfilename(title="Choose profile picture", filetypes=[("Images",".png;.jpg;*.jpeg")])
        if not p: return
        dest = copy_profile_picture(p, self.app.current_user)
        if dest:
            c.execute("UPDATE users SET profile_pic=? WHERE username=?", (dest, self.app.current_user))
            conn.commit()
            messagebox.showinfo("Success", "Profile picture updated!")
            self.load_profile_image(dest)
        else:
            messagebox.showerror("Error", "Failed to copy the picture file")

    def save_profile(self):
        # ... (โค้ดดึงค่าใหม่ของ Username, Email, Tel เดิม) ...
        new_username = self.ent_username.get().strip()
        new_email = self.ent_email.get().strip()
        new_tel = self.ent_tel.get().strip()
        
        # 💡 [ใหม่] ดึงค่าใหม่ของข้อมูลส่วนตัว (สำหรับ User เท่านั้น)
        if self.app.current_role == "user":
            new_fname = self.ent_fname_ref.get().strip() if self.ent_fname_ref else ""
            new_lname = self.ent_lname_ref.get().strip() if self.ent_lname_ref else ""
            new_id_card = self.ent_id_card_ref.get().strip() if self.ent_id_card_ref else ""
            new_addr = self.ent_addr_ref.get().strip() if self.ent_addr_ref else ""
        else:
             # Admin ไม่ต้องมีค่าเหล่านี้
            new_fname = new_lname = new_id_card = new_addr = ""

        # 1.1 ตรวจสอบความถูกต้องของข้อมูล (เฉพาะที่ใช้ร่วมกัน)
        if not new_username:
            messagebox.showwarning("Warning", "Username cannot be empty.")
            return
            
        if new_email and not is_valid_email(new_email):
            messagebox.showerror("Error", "Invalid email format.")
            return
        
        if new_tel and not is_valid_phone(new_tel):
            messagebox.showerror("Error", "Invalid phone number format.")
            return
            
        # 1.2 ตรวจสอบเฉพาะส่วนของ User
        if self.app.current_role == "user":
            # 🚨 [ใหม่] ตรวจสอบว่า User กรอกข้อมูลส่วนตัวครบถ้วนหรือไม่
            if not all([new_fname, new_lname, new_id_card, new_addr]):
                messagebox.showwarning("Warning", "กรุณากรอกข้อมูลส่วนตัว (ชื่อจริง, นามสกุล, เลขบัตรประชาชน, ที่อยู่) ให้ครบถ้วน")
                return
            
            if new_id_card and (not new_id_card.isdigit() or len(new_id_card) != 13):
                 messagebox.showerror("Error", "เลขบัตรประชาชนต้องเป็นตัวเลข 13 หลักเท่านั้น")
                 return
                 
        # 2. ตรวจสอบและจัดการการเปลี่ยนชื่อผู้ใช้
        if new_username != self.original_username:
            # ... (โค้ดตรวจสอบและจัดการการเปลี่ยน Username เหมือนเดิม) ...
            c.execute("SELECT id FROM users WHERE username=? AND username!=?", (new_username, self.original_username))
            if c.fetchone():
                messagebox.showerror("Error", "Username already exists. Please choose another one.")
                return
                
            if not messagebox.askyesno("Confirm Username Change", f"Confirm change username from '{self.original_username}' to '{new_username}'? This change will be applied to all your rental history."):
                return
            
            try:
                # 🚨 [แก้ไข] อัปเดตทุกคอลัมน์รวมทั้งข้อมูลส่วนตัว (โดยที่ Admin จะส่งค่าเป็น "")
                c.execute("""
                    UPDATE users 
                    SET username=?, email=?, tel=?, 
                        first_name=?, last_name=?, id_card_num=?, address=?
                    WHERE username=?
                """, (new_username, new_email, new_tel, 
                      new_fname, new_lname, new_id_card, new_addr, 
                      self.original_username))
                
                conn.commit()
                
                self.app.current_user = new_username
                self.original_username = new_username
                save_session(new_username, self.app.current_role)
                
                messagebox.showinfo("Updated", "Profile and Username updated successfully! The system will reload.")
                self.app.refresh_sidebar()
                self.app.show_profile_page()
                return

            except Exception as e:
                messagebox.showerror("Error", f"Failed to update profile: {e}")
                conn.rollback()
                return

        # 3. กรณีที่เปลี่ยนแค่ Email/Tel และ/หรือ ข้อมูลส่วนตัว (ชื่อผู้ใช้เดิม)
        try:
            # 🚨 [แก้ไข] อัปเดตเฉพาะคอลัมน์ที่เปลี่ยน (รวมทั้งข้อมูลส่วนตัว)
            c.execute("""
                UPDATE users 
                SET email=?, tel=?, 
                    first_name=?, last_name=?, id_card_num=?, address=?
                WHERE username=?
            """, (new_email, new_tel, 
                new_fname, new_lname, new_id_card, new_addr, 
                self.original_username))
            conn.commit()
            messagebox.showinfo("Updated", "Profile updated successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to update profile: {e}")
            conn.rollback()
            return

        # 2. กรณีที่เปลี่ยนแค่ Email/Tel (ชื่อผู้ใช้เดิม)
        # 💡 [ใหม่] ตรวจสอบ Email และ Tel Format ก่อนบันทึก
        if new_email and not is_valid_email(new_email):
            messagebox.showerror("Error", "Invalid email format.")
            return
        
        if new_tel and not is_valid_phone(new_tel):
            messagebox.showerror("Error", "Invalid phone number format.")
            return
            
        try:
            c.execute("""
                UPDATE users 
                SET email=?, tel=?, 
                    first_name=?, last_name=?, id_card_num=?, address=?
                WHERE username=?
            """, (new_email, new_tel, 
                new_fname, new_lname, new_id_card, new_addr, 
                self.original_username))
            conn.commit()
            messagebox.showinfo("Updated", "Profile updated successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to update profile: {e}")
            conn.rollback()


# ----------------- APP MAIN CLASS (ถูกย้ายลงมาด้านล่าง) -----------------
class DeluxCarApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("🚗 Delux Car Rental System - PREMIUM DARK UI")
        self.geometry("1280x800")
        self.configure(fg_color=COLOR_BG)
        
        # 💡 [โค้ดที่เพิ่ม] ตั้งค่าไอคอนหน้าต่างหลัก (หน่วงเวลา 100ms)
        self.icon_ref = None # ต้องเก็บ reference ไว้
        self.after(100, self.set_window_icon) 
        
        self.current_user = None
        self.current_role = "user"
        self.content_frame = None
        self.admin_window = None # <-- แก้ไข: เพิ่มตัวแปรสำหรับเก็บ Reference ของ Admin Window
        
        # Main Grid setup for Sidebar + Content
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        
        # 1. Sidebar (Navigation Bar)
        self.sidebar_frame = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color=COLOR_SIDEBAR)
        self.sidebar_frame.grid(row=0, column=0, sticky="nswe")
        self.sidebar_frame.grid_rowconfigure(5, weight=1)
        self.menu_buttons = {}
        
        self.sidebar_logo_ref = None 
        self.build_sidebar()

        # 2. Main Content Container
        self.main_container = ctk.CTkFrame(self, fg_color=COLOR_BG)
        self.main_container.grid(row=0, column=1, sticky="nswe", padx=18, pady=18)
       
        # 3. Load Session
        ses = load_session()
        if ses:
            self.current_user = ses["username"]
            self.current_role = ses["role"]
            self.refresh_sidebar()
            self.show_home_page()
        else:
            self.show_login_page()
            
        # 💡 [ปรับปรุง] การจัดการการปิดแอปพลิเคชันเพื่อปิด DB Connection
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

    # 💡 [ปรับปรุง] ฟังก์ชันสำหรับปิดแอปพลิเคชันอย่างปลอดภัย
    def on_closing(self):
        if 'conn' in globals() and conn:
            conn.close()
        self.destroy()

    def set_window_icon(self):
        try:
            from PIL import Image, ImageTk
            ICON_FILE_PNG = "delux_car_icon.png" 
            icon_path = os.path.join(ASSETS_DIR, ICON_FILE_PNG)
            
            if os.path.exists(icon_path):
                # 1. โหลดและปรับขนาดรูปภาพ
                pil_img = Image.open(icon_path)
                # 💡 [แก้ไข] ปรับเป็น Image.Resampling.LANCZOS แทน Image.LANCZOS
                pil_img = pil_img.resize((64, 64), Image.Resampling.LANCZOS)
                self.icon_ref = ImageTk.PhotoImage(pil_img) 
                self.iconphoto(False, self.icon_ref)
                
        except Exception as e:
            print(f"Error setting main window icon: {e}") 
            pass
            
    # ---------- Navigation Control (FIXED) ----------
    
    # 💡 Full-Screen Navigation (for Login/Signup)
    def switch_full_content(self, new_frame_class, *args, **kwargs):
        self.sidebar_frame.grid_forget()
        self.main_container.grid_forget()
        
        if self.content_frame:
            self.content_frame.destroy()
            
        self.content_frame = new_frame_class(self, self, *args, **kwargs)
        self.content_frame.pack(fill="both", expand=True) # 💡 [แก้ไข] ต้องเรียก pack/grid ใน switch_full_content

    # 💡 Grid Content Navigation (for Home, Rent, Profile)
    def switch_grid_content(self, new_frame_class, *args, **kwargs):
        self.sidebar_frame.grid(row=0, column=0, sticky="nswe")
        self.main_container.grid(row=0, column=1, sticky="nswe", padx=18, pady=18)
        
        if self.content_frame:
            self.content_frame.destroy()
            
        self.content_frame = new_frame_class(self.main_container, self, *args, **kwargs)
        self.content_frame.pack(fill="both", expand=True)
        
    # ---------- Sidebar ----------
    def build_sidebar(self):
        # ลบวิดเจ็ตเก่าที่ไม่ใช่ Logo
        for w in self.sidebar_frame.winfo_children():
            # ใช้การตรวจสอบตำแหน่ง (row) เพื่อแยก Logo/Header ออกจากเมนู
            # 💡 [แก้ไข] ตรวจสอบว่ามี grid_info ก่อนเรียก get
            if w.grid_info() and w.grid_info().get('row', 100) > 1: 
                 w.destroy()
            
        try:
            LOGO_IMAGE_FILE = "delux_car_icon.png" # ตรวจสอบชื่อไฟล์ให้ถูกต้อง (.png)
            logo_path = os.path.join(ASSETS_DIR, LOGO_IMAGE_FILE)
            
            if os.path.exists(logo_path):
                # 1. โหลดและปรับขนาดรูปภาพ
                pil_logo_img = Image.open(logo_path)
                logo_width = 150
                logo_height = int(logo_width * pil_logo_img.height / pil_logo_img.width)
                # 💡 [แก้ไข] ปรับเป็น Image.Resampling.LANCZOS แทน Image.LANCZOS
                pil_logo_img = pil_logo_img.resize((logo_width, logo_height), Image.Resampling.LANCZOS)
                
                # 2. สร้าง CTkImage และเก็บ Reference ไว้ใน self.sidebar_logo_ref
                self.sidebar_logo_ref = ctk.CTkImage(light_image=pil_logo_img, 
                                                     dark_image=pil_logo_img, 
                                                     size=(logo_width, logo_height))
                
                # 3. แสดงรูปภาพ (ใช้แถว 0)
                ctk.CTkLabel(self.sidebar_frame, text="", image=self.sidebar_logo_ref).grid(
                    row=0, column=0, padx=10, pady=(20, 20) 
                )
            else:
                # Fallback: ใช้ข้อความหากไม่พบไฟล์รูปภาพ
                self.sidebar_logo_ref = None # ตั้งค่าให้เป็น None เมื่อใช้ Fallback
                ctk.CTkLabel(self.sidebar_frame, text="DELUX CAR", font=("Segoe UI Black", 24), 
                             text_color=COLOR_PRIMARY).grid(row=0, column=0, padx=20, pady=(20, 10), sticky="w")
                ctk.CTkLabel(self.sidebar_frame, text="PREMIUM RENTAL", font=("Segoe UI", 12), 
                             text_color="gray").grid(row=1, column=0, padx=20, pady=(0, 20), sticky="w")
                print(f"Warning: Sidebar logo image not found at {logo_path}. Using text fallback.")
        except Exception as e:
            self.sidebar_logo_ref = None
            print(f"Error loading sidebar logo image: {e}. Using text fallback.")
            ctk.CTkLabel(self.sidebar_frame, text="DELUX CAR", font=("Segoe UI Black", 24), 
                         text_color=COLOR_PRIMARY).grid(row=0, column=0, padx=20, pady=(20, 10), sticky="w")
            ctk.CTkLabel(self.sidebar_frame, text="PREMIUM RENTAL", font=("Segoe UI", 12), 
                         text_color="gray").grid(row=1, column=0, padx=20, pady=(0, 20), sticky="w")
            
        self.refresh_sidebar()

    def refresh_sidebar(self):
        # ล้างปุ่มเมนูเก่า (ที่อยู่แถว 1 หรือสูงกว่า)
        for name, button in list(self.menu_buttons.items()):
            button.destroy()
            del self.menu_buttons[name]

        # กำหนด Row ที่ปุ่มเมนูจะเริ่ม: 1 หากใช้รูปภาพ (1 แถว) หรือ 2 หากใช้ข้อความ (2 แถว)
        start_row = 1 if self.sidebar_logo_ref else 2 
        
        if not self.current_user:
            self.menu_buttons["Sign in"] = ctk.CTkButton(self.sidebar_frame, text="Sign in", fg_color=COLOR_PRIMARY, hover_color=COLOR_HOVER,
                                                         command=self.show_login_page)
            self.menu_buttons["Sign in"].grid(row=start_row, column=0, padx=20, pady=(40, 10)) 
            self.menu_buttons["Sign up"] = ctk.CTkButton(self.sidebar_frame, text="Sign up", fg_color="#334155", hover_color="#475569",
                                                         command=self.show_signup_page)
            self.menu_buttons["Sign up"].grid(row=start_row + 1, column=0, padx=20, pady=10)
            return

        menu_items = [
            ("Home", "home", self.show_home_page),
            ("Rent Cars", "rent", self.show_car_page),
            ("Cart", "cart", self.show_cart_page),        # 💡 เพิ่มเมนู Cart
            ("History", "history", self.show_history_page),
            ("Profile", "profile", self.show_profile_page),
        ]
        
        if self.current_role == "admin":
            menu_items.append(("Admin Panel", "admin", self.show_admin_page))

        for i, (name, icon_name, cmd) in enumerate(menu_items):
            icon = load_icon(icon_name) # 💡 load_icon ถูกแก้ไขให้คืนค่า None อย่างปลอดภัย
            
            # 💡 [แก้ไข/ยืนยัน] ใช้ image=icon (จะเป็น None ถ้าโหลดไม่ได้)
            b = ctk.CTkButton(self.sidebar_frame, text=name, image=icon, compound="left", 
                              fg_color="transparent", hover_color=COLOR_HOVER, anchor="w",
                              command=cmd, corner_radius=10, font=("Segoe UI Bold", 14), 
                              text_color=TEXT_COLOR)
            b.grid(row=start_row + i, column=0, sticky="ew", padx=10, pady=5) 
            self.menu_buttons[name] = b
            
        logout_icon = load_icon("logout")
        self.menu_buttons["Log out"] = ctk.CTkButton(self.sidebar_frame, text=f"Log out ({self.current_user})", image=logout_icon, 
                                                     compound="left", fg_color="#dc3545", hover_color="#c82333",
                                                     command=self.logout, corner_radius=10, font=("Segoe UI Bold", 14))
        self.menu_buttons["Log out"].grid(row=start_row + len(menu_items) + 1, column=0, sticky="ew", padx=20, pady=(20, 20))
        self.sidebar_frame.grid_rowconfigure(start_row + len(menu_items) + 2, weight=1)

    def highlight_active_menu(self, current_page_name):
        for name, button in self.menu_buttons.items():
            if name in ["Sign in", "Sign up", "Log out", "Admin Panel"]:
                continue
            if name == current_page_name:
                button.configure(fg_color=COLOR_HOVER, text_color=COLOR_PRIMARY)
            else:
                button.configure(fg_color="transparent", text_color=TEXT_COLOR)
    # ---------- AUTH ENTRY POINTS ----------
    def show_login_page(self):
        self.switch_full_content(LoginFrame)

    def show_signup_page(self):
        self.switch_full_content(SignupFrame)

    def logout(self):
        clear_session()
        self.current_user = None
        self.current_role = "user"
        
        # 💡 [แก้ไข] ต้องเรียก destroy เมื่อ switch_full_content ไม่ถูกเรียก
        if self.content_frame: self.content_frame.destroy() 
        
        self.refresh_sidebar()
        messagebox.showinfo("Logged out", "You have been logged out.")
        self.show_login_page()


    # ---------- MAIN CONTENT ENTRY POINTS ----------
    # 💡 [แก้ไข] HomeFrame ถูกย้ายขึ้นไปด้านบนแล้ว จึงเรียกใช้ได้
    def show_home_page(self):
        self.refresh_sidebar()
        self.highlight_active_menu("Home")
        self.switch_grid_content(HomeFrame) 

    # 💡 [ปรับปรุง] เปลี่ยนให้เรียก RentCarsFrame
    def show_car_page(self):
        self.refresh_sidebar()
        self.highlight_active_menu("Rent Cars")
        self.switch_grid_content(RentCarsFrame)
        
    def show_rent_detail_page(self, car_id):
        self.refresh_sidebar()
        self.highlight_active_menu("Rent Cars")
        self.switch_grid_content(RentDetailFrame, car_id)
        
    # 💡 [โค้ดใหม่] สำหรับนำทางไปหน้า Cart
    def show_cart_page(self):
        self.refresh_sidebar()
        self.highlight_active_menu("Cart")
        self.switch_grid_content(CartFrame)

    # 💡 ปรับปรุง show_summary_page ให้รองรับการเรียกจาก CartFrame
    def show_summary_page(self, representative_rental_id, all_cart_ids=None):
        self.refresh_sidebar()
        self.highlight_active_menu("History")
        # 💡 ส่ง representative_rental_id (ID แรกที่ถูกเลือก) และรายการทั้งหมด (ถ้ามาจากตะกร้า) ไปยัง SummaryPaymentFrame
        self.switch_grid_content(SummaryPaymentFrame, representative_rental_id, all_cart_ids=all_cart_ids)

    def show_history_page(self):
        self.refresh_sidebar()
        self.highlight_active_menu("History")
        self.switch_grid_content(HistoryFrame)

    def show_profile_page(self):
        self.refresh_sidebar()
        self.highlight_active_menu("Profile")
        self.switch_grid_content(ProfileFrame)

    def show_admin_page(self):
        if self.current_role != "admin":
            messagebox.showerror("Forbidden", "You must be an admin to access this page.")
            return
            
        # 💡 [แก้ไข] ป้องกันการเปิดหน้าต่าง Admin ซ้ำ
        if self.admin_window and self.admin_window.master.winfo_exists():
            self.admin_window.master.lift() 
            return

        self.highlight_active_menu("Admin Panel")
        new_win = ctk.CTkToplevel(self)
        # 💡 [แก้ไข] เก็บ Reference ของ AdminPage instance
        self.admin_window = AdminPage(new_win, conn) 
        # 💡 [ใหม่] กำหนด Protocol สำหรับการปิดหน้าต่างเพื่อล้าง Reference
        new_win.protocol("WM_DELETE_WINDOW", self._on_admin_close)

    def _on_admin_close(self): # 💡 [ใหม่] ฟังก์ชันสำหรับจัดการการปิด Admin Window
        """จัดการเมื่อ Admin Window ถูกปิดโดยผู้ใช้"""
        if self.admin_window and self.admin_window.master.winfo_exists():
            self.admin_window.master.destroy()
            self.admin_window = None

class LoginFrame(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=COLOR_BG)
        self.app = app
        self.pack(fill="both", expand=True)

        # Background Image (handling size/place)
        try:
            bg_image_path = os.path.join(ASSETS_DIR, "home.png")
            bg_image = Image.open(bg_image_path)
            w = self.app.winfo_width() if self.app.winfo_width() > 1 else 1280
            h = self.app.winfo_height() if self.app.winfo_height() > 1 else 800
            bg_image = bg_image.resize((w, h), Image.Resampling.LANCZOS)
            self.bg_image = ctk.CTkImage(light_image=bg_image, size=(bg_image.width, bg_image.height))
            self.bg_label = ctk.CTkLabel(self, image=self.bg_image, text="")
            self.bg_label.place(relx=0.5, rely=0.5, anchor="center")
        except Exception:
            self.bg_label = ctk.CTkLabel(self, text="", fg_color="#0f172a")
            self.bg_label.place(relx=0.5, rely=0.5, anchor="center", relwidth=1, relheight=1)

        # Login Box
        frame = ctk.CTkFrame(self, fg_color="#1e293b", corner_radius=15, border_color=COLOR_PRIMARY, border_width=2)
        frame.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(frame, text="SIGN IN", font=("Segoe UI Black", 32), text_color=COLOR_PRIMARY).pack(pady=(30, 20))
        
        ctk.CTkLabel(frame, text="Username / Email / Phone No.", font=("Segoe UI Bold", 16), text_color=TEXT_COLOR).pack(pady=(10, 0))
        self.username_entry = ctk.CTkEntry(frame, width=300, height=40, placeholder_text="Enter username", fg_color="#334155", text_color=TEXT_COLOR, border_width=0)
        self.username_entry.pack(pady=6, padx=30)

        ctk.CTkLabel(frame, text="Password", font=("Segoe UI Bold", 16), text_color=TEXT_COLOR).pack(pady=(10, 0))
        self.password_entry = ctk.CTkEntry(frame, width=300, height=40, show="*", placeholder_text="Enter password", fg_color="#334155", text_color=TEXT_COLOR, border_width=0)
        self.password_entry.pack(pady=6, padx=30)

        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.pack(pady=(25, 10))

        self.login_button = ctk.CTkButton(btn_frame, text="Log in", width=140, height=40, fg_color=COLOR_PRIMARY, hover_color=COLOR_HOVER, 
                      font=("Segoe UI Bold", 16), command=self.login)
        self.login_button.pack(side="left", padx=10)

        # 🚨 บรรทัดที่เรียก forgot_password (ต้นตอของ Error ล่าสุด)
        ctk.CTkButton(btn_frame, text="Forgot Password", width=140, height=40, fg_color="#334155", hover_color="#475569",
                      font=("Segoe UI", 14), command=self.forgot_password).pack(side="left", padx=10)

        ctk.CTkButton(frame, text="Create an Account", width=300, height=30, fg_color="transparent", 
                      hover_color="#475569", command=self.app.show_signup_page, font=("Segoe UI", 14)).pack(pady=(20, 30))

        self.bind("<Configure>", self._resize_bg)

        self.username_entry.bind("<Return>", self.login_via_event)
        self.password_entry.bind("<Return>", self.login_via_event)
        self.bind("<Return>", self.login_via_event) 
        self.username_entry.focus_set()
    
    def login_via_event(self, event):
        if event.widget == self.username_entry:
            self.password_entry.focus_set()
        else:
            self.login()
        return "break"

    def _resize_bg(self, event):
        bg_image_path = os.path.join(ASSETS_DIR, "home.png")
        if not os.path.exists(bg_image_path): return
        w, h = event.width, event.height
        try:
            resized = Image.open(bg_image_path).resize((w, h), Image.Resampling.LANCZOS)
            self.bg_image = ctk.CTkImage(light_image=resized, size=(w, h))
            self.bg_label.configure(image=self.bg_image)
        except Exception: pass

    def login(self): 
        u_input = self.username_entry.get().strip()
        p = self.password_entry.get().strip()

        if not u_input or not p:
            messagebox.showwarning("Warning", "Please fill username, email, or phone number, and password.")
            return
        
        # 🔑 1. ค้นหาผู้ใช้ด้วย Username, Email, หรือ Phone Number (Flexible Login)
        c.execute("""
            SELECT password, role, username, email, tel 
            FROM users 
            WHERE username=? OR email=? OR tel=?
        """, (u_input, u_input, u_input))
        
        r = c.fetchone()

        if r:
            hashed_pass, role, username, email, tel = r
            
            is_phone_login = (u_input == tel)
            
            if is_phone_login:
                # 🔑 2. (ใหม่) หาก Login ด้วยเบอร์โทรศัพท์ => ข้ามรหัสผ่าน, ส่ง OTP
                otp_code = generate_otp()
                send_otp_simulation(tel, otp_code) 
                OTP_STORAGE[username] = otp_code 
                self._show_otp_popup(username, role, tel) 
                
            elif check_password(p, hashed_pass): 
                # 🔑 3. หาก Login ด้วย Username/Email + Password => เข้าสู่ระบบ
                self.app.current_user = username
                self.app.current_role = role
                save_session(username, role)
                messagebox.showinfo("Welcome", f"Hello, {username}!", master=self.app)
                
                self.destroy() 
                self.app.show_home_page()
                
            else:
                 # 🔑 4. รหัสผ่านไม่ถูกต้องสำหรับ Username/Email
                messagebox.showerror("Error", "Invalid login credentials.", master=self.app)
                
        else:
            messagebox.showerror("Error", "Invalid login credentials.", master=self.app)


    def _show_otp_popup(self, username, role, tel):
        
        def verify_otp():
            entered_otp = ent_otp.get().strip()
            stored_otp = OTP_STORAGE.get(username)
            
            if entered_otp == stored_otp:
                if username in OTP_STORAGE: del OTP_STORAGE[username]
                self.app.current_user = username
                self.app.current_role = role
                save_session(username, role)
                messagebox.showinfo("Welcome", f"Hello, {username}!", master=self.app)
                top.destroy()
                self.destroy()
                self.app.show_home_page()
            else:
                messagebox.showerror("Error", "Invalid OTP code.")
        
        def resend_otp():
            new_otp = generate_otp()
            send_otp_simulation(tel, new_otp)
            OTP_STORAGE[username] = new_otp
            messagebox.showinfo("Resend", "New OTP simulated and sent.")

        top = ctk.CTkToplevel(self.app)
        top.title("OTP Verification")
        top.geometry("400x250")
        top.grab_set() 
        top.resizable(False, False)
        top.configure(fg_color="#0f172a")

        ctk.CTkLabel(top, text="Enter OTP Code", font=("Segoe UI Black", 20), text_color=COLOR_PRIMARY).pack(pady=10)
        ctk.CTkLabel(top, text=f"OTP sent to {tel}. (Simulated)", text_color=TEXT_COLOR).pack(pady=5)
        
        frame = ctk.CTkFrame(top, fg_color="#1e293b")
        frame.pack(padx=10, pady=8, fill="x")
        
        ent_otp = ctk.CTkEntry(frame, width=200, placeholder_text="Enter 6-digit OTP", justify="center")
        ent_otp.pack(pady=10, padx=20)
        
        ctk.CTkButton(top, text="Verify", fg_color=COLOR_PRIMARY, hover_color=COLOR_HOVER, command=verify_otp).pack(pady=(10, 5))
        ctk.CTkButton(top, text="Resend OTP", fg_color="#334155", hover_color="#475569", command=resend_otp, font=("Segoe UI", 12)).pack(pady=5)

    def forgot_password(self):
        def send_otp_for_reset():
            u_input = ent_user.get().strip()
            if not u_input:
                messagebox.showwarning("Warning", "Please enter your username, email, or phone number.")
                return

            # 1. ค้นหาผู้ใช้ด้วย Username, Email, หรือ Phone No.
            c.execute("SELECT username, email, tel FROM users WHERE username=? OR email=? OR tel=?", (u_input, u_input, u_input))
            r = c.fetchone()
            
            if r:
                username, email, tel = r
                
                # 2. กำหนดช่องทางการส่ง (ใช้ email ถ้ามี, ไม่เช่นนั้นใช้ tel)
                destination = email if email else tel
                
                # 3. สร้างและจำลองการส่ง OTP
                otp_code = generate_otp()
                send_otp_simulation(destination, otp_code)
                OTP_STORAGE[username] = otp_code # เก็บ OTP ในหน่วยความจำชั่วคราว
                
                messagebox.showinfo("Success", f"OTP has been sent to the registered email/phone for user: {username}. Please check the **console**.", master=top)
                
                top.destroy()
                # 4. เปิดหน้าต่างยืนยัน OTP
                self._show_otp_reset_popup(username, destination)
            else:
                messagebox.showerror("Error", "User not found with this username, email, or phone number.")
        
        # --- Create Pop-up Window (Step 1: Get User Info) ---
        top = ctk.CTkToplevel(self.app)
        top.title("Forgot Password")
        top.geometry("450x250")
        top.grab_set() 
        top.resizable(False, False)
        top.configure(fg_color="#0f172a")

        ctk.CTkLabel(top, text="Forgot Password", font=("Segoe UI Black", 20), text_color=COLOR_PRIMARY).pack(pady=10)
        ctk.CTkLabel(top, text="Enter your Username, Email, or Phone Number to receive OTP.", wraplength=400).pack(pady=5)
        
        frame = ctk.CTkFrame(top, fg_color="#1e293b")
        frame.pack(padx=10, pady=8, fill="x")
        
        ent_user = ctk.CTkEntry(frame, width=300, placeholder_text="Username / Email / Phone Number", justify="center")
        ent_user.pack(pady=10, padx=20)
        
        ctk.CTkButton(top, text="Send OTP", fg_color=COLOR_ACCENT, hover_color="#3b82f6", command=send_otp_for_reset).pack(pady=10)

    # 🚨 [โค้ดใหม่] Step 2: ยืนยัน OTP
    def _show_otp_reset_popup(self, username, destination):
        
        def verify_otp():
            entered_otp = ent_otp.get().strip()
            stored_otp = OTP_STORAGE.get(username)
            
            if entered_otp == stored_otp:
                # 💡 OTP ถูกต้อง - ไปยังหน้าตั้งรหัสผ่านใหม่
                top.destroy()
                self._show_new_password_popup(username)
            else:
                messagebox.showerror("Error", "Invalid OTP code.")
        
        def resend_otp():
            new_otp = generate_otp()
            send_otp_simulation(destination, new_otp)
            OTP_STORAGE[username] = new_otp
            messagebox.showinfo("Resend", "New OTP simulated and sent. Please check the console.")

        top = ctk.CTkToplevel(self.app)
        top.title("OTP Verification for Reset")
        top.geometry("400x250")
        top.grab_set() 
        top.resizable(False, False)
        top.configure(fg_color="#0f172a")

        ctk.CTkLabel(top, text="Enter OTP Code", font=("Segoe UI Black", 20), text_color=COLOR_PRIMARY).pack(pady=10)
        ctk.CTkLabel(top, text=f"OTP sent to {destination}. (Simulated)", text_color=TEXT_COLOR).pack(pady=5)
        
        frame = ctk.CTkFrame(top, fg_color="#1e293b")
        frame.pack(padx=10, pady=8, fill="x")
        
        ent_otp = ctk.CTkEntry(frame, width=200, placeholder_text="Enter 6-digit OTP", justify="center")
        ent_otp.pack(pady=10, padx=20)
        
        ctk.CTkButton(top, text="Verify OTP", fg_color=COLOR_PRIMARY, hover_color=COLOR_HOVER, command=verify_otp).pack(pady=(10, 5))
        ctk.CTkButton(top, text="Resend OTP", fg_color="#334155", hover_color="#475569", command=resend_otp, font=("Segoe UI", 12)).pack(pady=5)

    # 🚨 [โค้ดใหม่] Step 3: ตั้งรหัสผ่านใหม่
    def _show_new_password_popup(self, username):
        
        def reset_password():
            new_pass = ent_new.get().strip()
            confirm_pass = ent_confirm.get().strip()
            
            if not new_pass or not confirm_pass:
                messagebox.showwarning("Warning", "Please fill both password fields.")
                return

            if new_pass != confirm_pass:
                messagebox.showerror("Error", "Passwords do not match.")
                return
                
            # 1. ตรวจสอบความปลอดภัยของรหัสผ่าน
            is_strong, reason = is_strong_password(new_pass)
            if not is_strong:
                messagebox.showerror("Error", reason)
                return
            
            # 2. เข้ารหัสและอัปเดตลง DB
            hashed_pass = hash_password(new_pass)
            
            try:
                c.execute("UPDATE users SET password=? WHERE username=?", (hashed_pass, username))
                conn.commit()
                # 3. ล้าง OTP ที่เก็บไว้
                if username in OTP_STORAGE: del OTP_STORAGE[username]
                
                messagebox.showinfo("Success", "Password reset successfully! Please log in with your new password.", master=top)
                top.destroy()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to reset password: {e}")

        top = ctk.CTkToplevel(self.app)
        top.title("Set New Password")
        top.geometry("450x300")
        top.grab_set() 
        top.resizable(False, False)
        top.configure(fg_color="#0f172a")

        ctk.CTkLabel(top, text="Set New Password", font=("Segoe UI Black", 20), text_color=COLOR_PRIMARY).pack(pady=10)
        ctk.CTkLabel(top, text=f"Account: {username}", text_color=TEXT_COLOR).pack(pady=(0, 10))
        
        frame = ctk.CTkFrame(top, fg_color="#1e293b")
        frame.pack(padx=10, pady=8, fill="x")
        
        # New Password
        ctk.CTkLabel(frame, text="New Password:").grid(row=0, column=0, padx=10, pady=5, sticky="w")
        ent_new = ctk.CTkEntry(frame, width=240, show="*")
        ent_new.grid(row=0, column=1, padx=6, pady=5)
        
        # Confirm New Password
        ctk.CTkLabel(frame, text="Confirm Password:").grid(row=1, column=0, padx=10, pady=5, sticky="w")
        ent_confirm = ctk.CTkEntry(frame, width=240, show="*")
        ent_confirm.grid(row=1, column=1, padx=6, pady=5)
        
        frame.grid_columnconfigure(1, weight=1)
        
        ctk.CTkButton(top, text="Set Password", fg_color=COLOR_ACCENT, hover_color="#3b82f6", command=reset_password).pack(pady=20)

class ScrollableFrame(ctk.CTkScrollableFrame):
    def __init__(self, master, bg=None, **kwargs): # 1. รับ 'bg' แยกออกมา
        
        # 2. แปลง bg เป็น fg_color หากมี
        if bg is not None:
            kwargs['fg_color'] = bg
            
        super().__init__(master, **kwargs)
        
class SignupFrame(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=COLOR_BG)
        self.app = app
        self.pack(fill="both", expand=True)
        self.id_card_path = None
        self.house_reg_path = None
        self.profile_pic_path = None

        try:
            bg_image_path = os.path.join(ASSETS_DIR, "home.png")
            bg_image = Image.open(bg_image_path)
            w = self.app.winfo_width() if self.app.winfo_width() > 1 else 1280
            h = self.app.winfo_height() if self.app.winfo_height() > 1 else 800
            # 💡 [แก้ไข] ปรับเป็น Image.Resampling.LANCZOS
            bg_image = bg_image.resize((w, h), Image.Resampling.LANCZOS)
            self.bg_image = ctk.CTkImage(light_image=bg_image, size=(bg_image.width, bg_image.height))
            self.bg_label = ctk.CTkLabel(self, image=self.bg_image, text="")
            self.bg_label.place(relx=0.5, rely=0.5, anchor="center")
        except Exception:
            self.bg_label = ctk.CTkLabel(self, text="", fg_color="#0f172a")
            self.bg_label.place(relx=0.5, rely=0.5, anchor="center", relwidth=1, relheight=1)
        # --- End Background Image ---


        # 💡 [แก้ไข] ใช้ Scrollable Frame เพื่อรองรับฟอร์มที่ยาวขึ้น
        scroll_frame = ScrollableFrame(self, fg_color="transparent")
        scroll_frame.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.8, relheight=0.9)
   
        frame = ctk.CTkFrame(scroll_frame, fg_color="#1e293b", corner_radius=15, border_color=COLOR_PRIMARY, border_width=2) 
        frame.pack(padx=20, pady=20, fill="x", expand=True)
        frame.grid_columnconfigure((0, 2), weight=1)

        ctk.CTkLabel(frame, text="CREATE ACCOUNT (ลงทะเบียน)", font=("Segoe UI Black", 30), text_color=COLOR_PRIMARY).grid(row=0, column=0, columnspan=4, pady=20)
        
        # --- [ใหม่] ข้อมูลส่วนตัว (คอลัมน์ 0 & 1) ---
        ctk.CTkLabel(frame, text="Personal Information (ข้อมูลส่วนตัว)", font=("Segoe UI Bold", 18), text_color=COLOR_ACCENT).grid(row=1, column=0, columnspan=2, pady=(10, 5), sticky="sw", padx=20)
        input_col_0 = ctk.CTkFrame(frame, fg_color="transparent")
        input_col_0.grid(row=2, column=0, columnspan=2, padx=10, pady=10, sticky="ew")
        input_col_0.grid_columnconfigure(1, weight=1)

        self._add_label_entry(input_col_0, "First Name (ชื่อจริง):", 0)
        self.ent_fname = self._add_label_entry(input_col_0, "First Name (ชื่อจริง)", 0, entry_only=True)
        self._add_label_entry(input_col_0, "Last Name (นามสกุล):", 1)
        self.ent_lname = self._add_label_entry(input_col_0, "Last Name (นามสกุล)", 1, entry_only=True)
        self._add_label_entry(input_col_0, "ID Card No. (เลขบัตรประชาชน 13 หลัก):", 2)
        self.ent_id_card = self._add_label_entry(input_col_0, "ID Card No. (เลขบัตรประชาชน 13 หลัก)", 2, entry_only=True)
        self._add_label_entry(input_col_0, "Address (ที่อยู่):", 3)
        self.ent_addr = self._add_label_entry(input_col_0, "Address (ที่อยู่)", 3, entry_only=True)


        # --- [แก้ไข] ข้อมูลบัญชี (คอลัมน์ 2 & 3) ---
        ctk.CTkLabel(frame, text="Account Information (ข้อมูลบัญชี)", font=("Segoe UI Bold", 18), text_color=COLOR_ACCENT).grid(row=1, column=2, columnspan=2, pady=(10, 5), sticky="sw", padx=20)
        input_col_1 = ctk.CTkFrame(frame, fg_color="transparent")
        input_col_1.grid(row=2, column=2, columnspan=2, padx=10, pady=10, sticky="ew")
        input_col_1.grid_columnconfigure(1, weight=1)
        
        self._add_label_entry(input_col_1, "Username (ชื่อผู้ใช้):", 0)
        self.ent_user = self._add_label_entry(input_col_1, "Username (สำหรับ Login)", 0, entry_only=True)
        self._add_label_entry(input_col_1, "Password (รหัสผ่าน):", 1)
        self.ent_pass = self._add_label_entry(input_col_1, "Password (ต้องมี 8+ ตัวอักษร)", 1, entry_only=True, show="*")
        self._add_label_entry(input_col_1, "Email (อีเมล):", 2)
        self.ent_email = self._add_label_entry(input_col_1, "Email (สำหรับ Login/ติดต่อ)", 2, entry_only=True)
        self._add_label_entry(input_col_1, "Phone No. (เบอร์โทรศัพท์):", 3)
        self.ent_tel = self._add_label_entry(input_col_1, "Phone No. (สำหรับ Login/OTP)", 3, entry_only=True)


        # --- [ใหม่] อัปโหลดไฟล์ (แถว 3) ---
        ctk.CTkLabel(frame, text="Document Upload (อัปโหลดเอกสารที่เซ็นรับรองสำเนาถูกต้อง)", font=("Segoe UI Bold", 18), text_color=COLOR_ACCENT).grid(row=3, column=0, columnspan=4, pady=(20, 5), sticky="sw", padx=20)
        upload_frame = ctk.CTkFrame(frame, fg_color="transparent")
        upload_frame.grid(row=4, column=0, columnspan=4, pady=20, padx=20, sticky="ew")
        upload_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self._create_upload_widget(upload_frame, "1. Upload Profile Pic", 0, self._upload_profile_pic, "profile")
        self._create_upload_widget(upload_frame, "2. Upload ID Card (เซ็นสำเนาถูกต้องแล้ว)", 1, self._upload_id_card, "id_card")
        self._create_upload_widget(upload_frame, "3. Upload House Reg. (เซ็นสำเนาถูกต้องแล้ว)", 2, self._upload_house_reg, "house_reg")

        # --- ปุ่ม (แถว 5) ---
        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.grid(row=5, column=0, columnspan=4, pady=(15, 20))

        ctk.CTkButton(btn_frame, text="Create Account (สร้างบัญชี)", width=300, height=40,
                      fg_color=COLOR_PRIMARY, hover_color=COLOR_HOVER,
                      corner_radius=12, font=("Segoe UI Bold", 16),
                      command=self.create_account).pack(pady=5, padx=30)

        ctk.CTkButton(btn_frame, text="Back to Login (กลับสู่หน้าเข้าสู่ระบบ)", width=300, height=30,
                      fg_color="#334155", hover_color="#475569",
                      corner_radius=12,
                      command=self.back_to_login).pack(pady=(0, 20), padx=30)

        self.bind("<Configure>", self._resize_bg)
        
    def _resize_bg(self, event):
        bg_image_path = os.path.join(ASSETS_DIR, "home.png")
        if not os.path.exists(bg_image_path): return
        w, h = event.width, event.height
        try:
            # 💡 [แก้ไข] ปรับเป็น Image.Resampling.LANCZOS
            resized = Image.open(bg_image_path).resize((w, h), Image.Resampling.LANCZOS)
            self.bg_image = ctk.CTkImage(light_image=resized, size=(w, h))
            self.bg_label.configure(image=self.bg_image)
        except Exception: pass
        
    def _add_label_entry(self, master, label_text, row, entry_only=False, **kwargs):
        """Helper function to create Label/Entry pairs."""
        if not entry_only:
            # ใช้ column 0 สำหรับ Label
            ctk.CTkLabel(master, text=label_text, anchor="w").grid(row=row, column=0, padx=10, pady=5, sticky="w")
        else:
            # ใช้ column 1 สำหรับ Entry และให้ขยาย
            entry = ctk.CTkEntry(master, width=280, fg_color="#334155", border_width=0, placeholder_text=label_text, **kwargs)
            entry.grid(row=row, column=1, padx=10, pady=5, sticky="ew")
            return entry

    def _create_upload_widget(self, master, button_text, column, command, ref_name):
        """Helper function to create a file upload button and status label."""
        upload_card = ctk.CTkFrame(master, fg_color="#334155", corner_radius=10)
        upload_card.grid(row=0, column=column, padx=10, sticky="nsew")
        
        # Label ที่จะแสดงสถานะการอัปโหลด
        # ใช้ setattr เพื่อสร้างตัวแปรของคลาสแบบไดนามิก
        setattr(self, f"lbl_{ref_name}_status", ctk.CTkLabel(upload_card, text=f"No {ref_name.replace('_', ' ').title()} Selected", text_color="#ffc107"))
        getattr(self, f"lbl_{ref_name}_status").pack(pady=(10, 5), padx=10)
        
        btn = ctk.CTkButton(upload_card, text=button_text, command=command, fg_color=COLOR_ACCENT, hover_color="#3b82f6", corner_radius=8)
        btn.pack(pady=(0, 10), padx=10)

    def _upload_file(self, attr_name, status_label_name):
        """Logic สำหรับเปิด File Dialog และเก็บ Path"""
        p = filedialog.askopenfilename(title=f"Choose Image for {status_label_name.split('_')[1]}", 
                                        filetypes=[("Images",".png;.jpg;*.jpeg")])
        if not p: return
        setattr(self, attr_name, p)
        # แสดงแค่ชื่อไฟล์ที่เลือก
        getattr(self, status_label_name).configure(text=f"File: {os.path.basename(p)} (Ready)", text_color="#28a745")
        
    def _upload_profile_pic(self):
        self._upload_file("profile_pic_path", "lbl_profile_status")
        
    def _upload_id_card(self):
        self._upload_file("id_card_path", "lbl_id_card_status")

    def _upload_house_reg(self):
        self._upload_file("house_reg_path", "lbl_house_reg_status")
        
    def create_account(self):
        # ข้อมูลบัญชี
        u = self.ent_user.get().strip()
        p = self.ent_pass.get().strip()
        e = self.ent_email.get().strip()
        t = self.ent_tel.get().strip()
        
        # ข้อมูลส่วนตัว
        fn = self.ent_fname.get().strip()
        ln = self.ent_lname.get().strip()
        id_num = self.ent_id_card.get().strip()
        addr = self.ent_addr.get().strip()

        # 1. ตรวจสอบข้อมูลที่บังคับกรอกทั้งหมด
        if not all([u, p, e, t, fn, ln, id_num, addr]):
            messagebox.showwarning("Warning", "กรุณากรอกข้อมูลส่วนตัวและข้อมูลบัญชีให้ครบถ้วนทุกช่อง")
            return
            
        # 1.1 ตรวจสอบการอัปโหลดไฟล์
        if not all([self.profile_pic_path, self.id_card_path, self.house_reg_path]):
            messagebox.showwarning("Warning", "กรุณาอัปโหลดเอกสารทั้งหมด 3 รายการ (รูปโปรไฟล์, บัตรประชาชน, ทะเบียนบ้าน)")
            return

        # 1.2 ตรวจสอบความถูกต้องของข้อมูล
        is_strong, reason = is_strong_password(p)
        if not is_strong:
            messagebox.showerror("Error", reason)
            return
        
        if not is_valid_email(e):
            messagebox.showerror("Error", "รูปแบบอีเมลไม่ถูกต้อง")
            return
        
        if not is_valid_phone(t):
            messagebox.showerror("Error", "รูปแบบเบอร์โทรศัพท์ไม่ถูกต้อง (ต้องมี 9-15 หลัก)")
            return
        
        if not id_num.isdigit() or len(id_num) != 13:
             messagebox.showerror("Error", "เลขบัตรประชาชนต้องเป็นตัวเลข 13 หลักเท่านั้น")
             return

        hashed_pass = hash_password(p) 
        
        try:
            # 2. บันทึกรูปภาพและเอกสาร
            # 🚨 [สำคัญ] ต้องมั่นใจว่าฟังก์ชัน copy_user_document ถูกเพิ่มในส่วน UTIL แล้ว
            profile_path = copy_profile_picture(self.profile_pic_path, u)
            id_card_dest = copy_user_document(self.id_card_path, u, "id_card")
            house_reg_dest = copy_user_document(self.house_reg_path, u, "house_reg")

            # 3. บันทึกข้อมูลลง DB (เพิ่มคอลัมน์ใหม่ทั้งหมด)
            c.execute("""
                INSERT INTO users (username, password, email, tel, 
                                   first_name, last_name, id_card_num, 
                                   id_card_pic, house_reg_pic, address, profile_pic) 
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (u, hashed_pass, e, t, 
                  fn, ln, id_num, 
                  id_card_dest, house_reg_dest, addr, profile_path))
            conn.commit()
            
            messagebox.showinfo("Success", "สร้างบัญชีสำเร็จแล้ว! กรุณาเข้าสู่ระบบ")
            self.back_to_login()
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "ชื่อผู้ใช้ (Username) นี้ถูกใช้ไปแล้ว")
        except Exception as err:
             messagebox.showerror("Error", f"Failed to create account: {err}")

    def back_to_login(self):
        self.app.show_login_page()
        self.destroy()

# ===============================================
# A D M I N  C L A S S
# ===============================================
class AdminPage:
    def __init__(self, master, db_conn):
        self.master = master
        self.db_conn = db_conn
        self.cursor = self.db_conn.cursor()
        self.master.title("⚙️ Admin Management")
        self.master.geometry("1000x650")
        self.master.configure(fg_color=COLOR_BG)
        self.master.grab_set()

        self.editing_car_id = None
        self.uploaded_car_image_path = None
        self.car_image_ref = None # ใช้เก็บ reference ของรูปภาพพรีวิว
        self.price_entries = {} 

        self.tabControl = ctk.CTkTabview(master, fg_color=COLOR_SIDEBAR, 
                                         segmented_button_selected_color=COLOR_PRIMARY,
                                         segmented_button_unselected_color="#334155",
                                         command=self.on_tab_change)
        self.tabControl.pack(expand=1, fill="both", padx=12, pady=12)

        self.dashboard_tab = self.tabControl.add('📊 Dashboard')
        self.car_tab = self.tabControl.add('🚗 จัดการรถ')
        self.user_tab = self.tabControl.add('👥 จัดการผู้ใช้')
        self.rental_tab = self.tabControl.add('📋 รายการเช่าทั้งหมด')

        self.setup_treeview_style()
        
        # 💡 [แก้ไข] เรียกสร้าง Tabs ทันที
        self.create_dashboard_tab()
        self.create_car_tab() 
        self.create_user_tab()
        self.create_rental_tab()
        # 💡 [แก้ไข] ต้องเรียก load_cars, load_users, load_rentals ที่นี่เพื่อให้มีข้อมูลใน Treeview ตั้งแต่เริ่มต้น
        self.load_cars() 
        
        # 💡 [ใหม่] สร้างเมนู Pop-up สำหรับคลิกขวาที่นี่เลย
        self.popup_menu = tk.Menu(self.master, tearoff=0, bg="#334155", fg=TEXT_COLOR)
        # 🚨 [แก้ไข] ผูกคำสั่ง "Edit Car Details" เข้ากับฟังก์ชัน open_edit_car_popup
        self.popup_menu.add_command(label="🔄 Edit Car Details", command=self.open_edit_car_popup) 
        self.popup_menu.add_separator()
        self.popup_menu.add_command(label="❌ Delete Car", command=self.delete_car)

    def setup_treeview_style(self):
        style = ttk.Style()
        try: style.theme_use("clam")
        except: pass
            
        style.configure("Treeview", background="#334155", foreground=TEXT_COLOR, fieldbackground="#334155", borderwidth=0, rowheight=30)
        style.configure("Treeview.Heading", background=COLOR_BG, foreground=COLOR_PRIMARY, font=("Arial", 11, "bold"))
        style.map('Treeview', background=[('selected', COLOR_ACCENT)])

    def on_tab_change(self):
        tab = self.tabControl.get()
        if tab == '📊 Dashboard': self.create_dashboard_tab()
        elif tab == '🚗 จัดการรถ': self.load_cars()
        elif tab == '👥 จัดการผู้ใช้': self.load_users()
        elif tab == '📋 รายการเช่าทั้งหมด': self.load_rentals()

    def create_dashboard_tab(self):
        # ... (โค้ด Dashboard เดิม) ...
        for w in self.dashboard_tab.winfo_children(): w.destroy()
        self.dashboard_tab.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(self.dashboard_tab, text="📊 DASHBOARD OVERVIEW", font=("Segoe UI Black", 24), text_color=COLOR_PRIMARY).grid(row=0, column=0, columnspan=2, pady=(15, 10))

        # 1. METRICS FRAME (Left Side)
        metrics_frame = ctk.CTkFrame(self.dashboard_tab, fg_color=COLOR_SIDEBAR, corner_radius=12)
        metrics_frame.grid(row=1, column=0, sticky="nsew", padx=15, pady=15)
        metrics_frame.grid_columnconfigure(1, weight=1)
        
        ctk.CTkLabel(metrics_frame, text="KEY METRICS", font=("Segoe UI Black", 18), text_color=COLOR_PRIMARY).grid(row=0, column=0, columnspan=2, pady=(10, 15), padx=15, sticky="w")
        
        self.cursor.execute("SELECT SUM(total_with_vat) FROM rentals WHERE status='paid'")
        total_income = self.cursor.fetchone()[0] or 0.0
        
        self.cursor.execute("SELECT COUNT(id) FROM users WHERE role='user'")
        total_users = self.cursor.fetchone()[0] or 0
        
        self.cursor.execute("SELECT COUNT(id) FROM rentals WHERE status='paid'")
        total_rentals = self.cursor.fetchone()[0] or 0
        
        self.cursor.execute("SELECT COUNT(id) FROM cars")
        total_cars = self.cursor.fetchone()[0] or 0

        self.cursor.execute("SELECT username, COUNT(id) FROM rentals WHERE status='paid' GROUP BY username ORDER BY 2 DESC LIMIT 1")
        most_active_user = self.cursor.fetchone()
        most_active_user_text = f"{most_active_user[0]} ({most_active_user[1]} rentals)" if most_active_user else "-"
        
        metrics = [
            ("👥 Total Standard Users:", f"{total_users:,} People"),
            ("🚗 Total Car Fleet:", f"{total_cars:,} Cars"),
            ("📋 Total Paid Rentals:", f"{total_rentals:,} Bookings"),
            ("💰 Total Paid Income:", f"{total_income:,.2f} THB"),
            ("🥇 Most Active Renter:", most_active_user_text),
        ]
        
        for i, (label, value) in enumerate(metrics):
            ctk.CTkLabel(metrics_frame, text=label, font=("Segoe UI", 16), text_color="gray").grid(row=i+1, column=0, padx=15, pady=8, sticky="w")
            ctk.CTkLabel(metrics_frame, text=value, font=("Segoe UI Bold", 16), text_color=TEXT_COLOR if i < 3 else COLOR_PRIMARY).grid(row=i+1, column=1, padx=15, pady=8, sticky="e")
        metrics_frame.grid_rowconfigure(len(metrics) + 1, weight=1)

       # 2. GRAPH FRAME (Right Side)
        graph_frame = ctk.CTkFrame(self.dashboard_tab, fg_color=COLOR_SIDEBAR, corner_radius=12)
        graph_frame.grid(row=1, column=1, sticky="nsew", padx=15, pady=15)
        graph_frame.grid_columnconfigure(0, weight=1)
        graph_frame.grid_rowconfigure(2, weight=1) # 💡 [แก้ไข] Row 2 สำหรับกราฟ

        # 2.1 CONTROL FRAME (ใหม่: สำหรับเลือกเดือน/ปี)
        control_frame = ctk.CTkFrame(graph_frame, fg_color="transparent")
        control_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 5))

        # 💡 [ใหม่] ดึงรายการปีทั้งหมด
        self.cursor.execute("SELECT DISTINCT STRFTIME('%Y', created_at) FROM rentals WHERE status='paid' ORDER BY 1 DESC")
        years = ['All Years'] + [str(r[0]) for r in self.cursor.fetchall() if r[0]]
        
        ctk.CTkLabel(control_frame, text="Year:").pack(side="left", padx=(0, 5))
        self.year_select = ctk.CTkComboBox(control_frame, values=years, width=100, command=self._update_dashboard_graph)
        self.year_select.set(years[0])
        self.year_select.pack(side="left", padx=10)
        
        # 💡 [ใหม่] รายการเดือน
        months = ['All Months'] + ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
        
        ctk.CTkLabel(control_frame, text="Month:").pack(side="left", padx=(20, 5))
        self.month_select = ctk.CTkComboBox(control_frame, values=months, width=120, command=self._update_dashboard_graph)
        self.month_select.set(months[0])
        self.month_select.pack(side="left", padx=10)
        
        # 2.2 GRAPH TITLE
        self.graph_title_label = ctk.CTkLabel(graph_frame, text="MOST RENTED CARS BY MONTH", font=("Segoe UI Black", 18), text_color=COLOR_PRIMARY)
        self.graph_title_label.grid(row=1, column=0, pady=(5, 10), padx=15, sticky="w")
        
        # 2.3 GRAPH AREA
        self.graph_label = ctk.CTkLabel(graph_frame, text="", fg_color="transparent")
        self.graph_label.grid(row=2, column=0, padx=10, pady=10, sticky="nsew")
        self.graph_ref = None
        
        self._update_dashboard_graph() # 💡 เรียกโหลดกราฟครั้งแรก

    def _update_dashboard_graph(self, *args):
        # 1. ดึงค่าที่ผู้ใช้เลือก
        selected_year = self.year_select.get()
        selected_month = self.month_select.get()
        
        # 2. ปรับ Title
        if selected_year != 'All Years' and selected_month != 'All Months':
             title = f"MOST RENTED CARS ({selected_month} {selected_year})"
        elif selected_year != 'All Years':
             title = f"MOST RENTED CARS (Year {selected_year})"
        else:
             title = "MOST RENTED CARS BY MONTH (All Time)"
        self.graph_title_label.configure(text=title)
        
        # 3. เรียกฟังก์ชันสร้างกราฟ
        # 💡 [แก้ไข] ส่งค่าที่เลือกเข้าไปในฟังก์ชัน
        graph_path = generate_monthly_rental_graph(selected_month, selected_year) 
        
        # 4. แสดงผลกราฟ
        if graph_path and os.path.exists(graph_path):
            try:
                graph_img = Image.open(graph_path)
                # 💡 [แก้ไข] ปรับขนาดให้กว้างขึ้นเพื่อรองรับ Legend ที่ย้ายไปด้านนอก
                graph_img = graph_img.resize((580, 400), Image.Resampling.LANCZOS)
                graph_tk = ctk.CTkImage(light_image=graph_img, size=(graph_img.width, graph_img.height))
                
                self.graph_label.configure(image=graph_tk, text="")
                self.graph_label.image = graph_tk 
                self.graph_ref = graph_tk 
            
            except Exception as e:
                self.graph_label.configure(text=f"Error displaying graph: {e}", text_color="#dc3545", image=None)
        else:
            self.graph_label.configure(text="No paid rental data available for analysis.", font=("Segoe UI", 16), image=None)

    def show_document(self, file_path):
        if not file_path:
            messagebox.showwarning("Warning", "ไม่พบเส้นทางไฟล์เอกสาร")
            return
            
        if not os.path.exists(file_path):
            messagebox.showerror("Error", f"ไม่พบไฟล์เอกสารที่: {file_path}")
            return
            
        try:
            # ใช้คำสั่งของ OS ในการเปิดไฟล์ (เปิดด้วยโปรแกรมดูรูปภาพของ OS)
            if sys.platform == "win32":
                # สำหรับ Windows
                os.startfile(file_path)
            elif sys.platform == "darwin":
                # สำหรับ macOS
                os.system(f"open {shlex.quote(file_path)}")
            else:
                # สำหรับ Linux (ใช้คำสั่ง xdg-open)
                os.system(f"xdg-open {shlex.quote(file_path)}")
                
        except Exception as e:
            messagebox.showerror("Error", f"ไม่สามารถเปิดไฟล์ได้: {e}")
    
    def create_user_tab(self):
        for w in self.user_tab.winfo_children(): w.destroy()

        frm = ctk.CTkFrame(self.user_tab, fg_color="transparent")
        frm.pack(fill="both", expand=True, padx=10, pady=10)

        # --- 💡 [แก้ไข] Treeview Container ---
        tree_container = ctk.CTkFrame(frm, fg_color=COLOR_SIDEBAR, corner_radius=12)
        tree_container.pack(fill="both", expand=True, padx=10, pady=10)
        
        tree_scroll = ttk.Scrollbar(tree_container)
        tree_scroll.pack(side="right", fill="y")

        # 💡 [แก้ไข] เพิ่มคอลัมน์สำหรับเก็บ Document Paths
        cols = ("id", "username", "role", "email", "tel", "id_card_pic", "house_reg_pic")
        # 💡 [แก้ไข] ซ่อนคอลัมน์สำหรับเก็บ Path
        self.user_tree = ttk.Treeview(tree_container, columns=cols, show="headings", yscrollcommand=tree_scroll.set)
        tree_scroll.config(command=self.user_tree.yview)
        
        for col, heading in zip(cols, ("ID", "ชื่อผู้ใช้", "สิทธิ์", "อีเมล", "เบอร์โทร", "บัตรปชช. Path", "ทะเบียนบ้าน Path")):
            self.user_tree.heading(col, text=heading)
        
        self.user_tree.column("id", width=40, anchor="center")
        self.user_tree.column("username", width=160)
        self.user_tree.column("role", width=80, anchor="center")
        self.user_tree.column("email", width=220)
        self.user_tree.column("tel", width=140)
        self.user_tree.column("id_card_pic", width=0, stretch=tk.NO) # 💡 [ใหม่] ซ่อนคอลัมน์
        self.user_tree.column("house_reg_pic", width=0, stretch=tk.NO) # 💡 [ใหม่] ซ่อนคอลัมน์
        
        self.user_tree.pack(fill="both", expand=True, side="left", padx=15, pady=15)

        # --- 💡 [แก้ไข] เพิ่มปุ่ม View Documents ---
        btn_frame = ctk.CTkFrame(frm, fg_color="transparent")
        btn_frame.pack(pady=10)

        ctk.CTkButton(btn_frame, text="🛡️ Promote to Admin", command=lambda: self.change_role("admin"),
                      fg_color=COLOR_PRIMARY, hover_color=COLOR_HOVER, corner_radius=12).pack(side="left", padx=6)
        ctk.CTkButton(btn_frame, text="👤 Demote to User", command=lambda: self.change_role("user"),
                      fg_color=COLOR_ACCENT, hover_color="#3b82f6", corner_radius=12).pack(side="left", padx=6)
                      
        # ✅ [ใหม่] ปุ่มสำหรับเปิดดูเอกสาร
        self.view_docs_btn = ctk.CTkButton(btn_frame, text="📄 View Documents", command=self.view_user_documents,
                      fg_color="#17a2b8", hover_color="#138496", corner_radius=12)
        self.view_docs_btn.pack(side="left", padx=6) 
        
        # 🚨 [ใหม่] ปุ่มสำหรับลบบัญชีผู้ใช้
        ctk.CTkButton(btn_frame, text="❌ Delete User Account", command=self.delete_user_account, # <--- เพิ่มตรงนี้
                      fg_color="#dc3545", hover_color="#c82333", corner_radius=12).pack(side="left", padx=10)
        
        ctk.CTkButton(btn_frame, text="🔄 Refresh", command=self.load_users,
                      fg_color="#334155", hover_color="#475569", corner_radius=12).pack(side="left", padx=6)

        self.load_users()
        
    def load_users(self):
        if not hasattr(self, 'user_tree'): return
        
        for i in self.user_tree.get_children(): self.user_tree.delete(i)
        
        # 💡 [จุดที่ 1] ดึง id จริงออกมาเป็นตัวแปรแรก
        self.cursor.execute("SELECT id, username, role, email, tel, id_card_pic, house_reg_pic FROM users ORDER BY id")
        
        row_index = 1 # <--- ตัวนับแถว
        
        for row in self.cursor.fetchall(): 
            db_id = row[0] # <--- เก็บ ID จริงของ DB (เช่น 1, 4)
            
            # 💡 [จุดที่ 2] ใช้ row_index เป็นค่าแรกที่แสดงผล
            # row[1:] คือ username, role, email, ...
            display_values = (row_index,) + row[1:]
            
            # 💡 [จุดที่ 3] ใส่ display_values สำหรับแสดงผล และใช้ db_id เป็น iid
            self.user_tree.insert(
                "", 
                tk.END, 
                values=display_values, 
                iid=db_id # <--- [สำคัญมาก] ใช้ ID จริงจาก DB เป็น Internal ID
            )
            
            row_index += 1

# ... (เพิ่มเมธอด view_user_documents)

    def view_user_documents(self):
        selected = self.user_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "กรุณาเลือกผู้ใช้เพื่อดูเอกสาร")
            return

        item = self.user_tree.item(selected[0])
        # ดึงค่าจากคอลัมน์ที่ 5 (id_card_pic) และ 6 (house_reg_pic)
        id_card_pic = item['values'][5]
        house_reg_pic = item['values'][6]
        username = item['values'][1]
        
        # 💡 [ใหม่] สร้าง Pop-up เพื่อให้เลือกเอกสาร
        top = ctk.CTkToplevel(self.master)
        top.title(f"Documents for {username}")
        top.geometry("400x200")
        top.grab_set() 
        top.resizable(False, False)
        top.configure(fg_color="#0f172a")

        ctk.CTkLabel(top, text="Select Document to View", font=("Segoe UI Black", 20), text_color=COLOR_PRIMARY).pack(pady=10)
        
        # ปุ่ม View ID Card
        id_card_status = "✅ Found" if id_card_pic and os.path.exists(id_card_pic) else "❌ Not Found"
        id_card_color = "#28a745" if "✅" in id_card_status else "#dc3545"
        ctk.CTkButton(top, text=f"View ID Card ({id_card_status})", 
                      fg_color="#3b82f6", hover_color="#3b82f6", 
                      command=lambda: self.show_document(id_card_pic),
                      state="normal" if "✅" in id_card_status else "disabled").pack(pady=5, padx=20, fill="x")

        # ปุ่ม View House Registration
        house_reg_status = "✅ Found" if house_reg_pic and os.path.exists(house_reg_pic) else "❌ Not Found"
        house_reg_color = "#28a745" if "✅" in house_reg_status else "#dc3545"
        ctk.CTkButton(top, text=f"View House Reg. ({house_reg_status})", 
                      fg_color="#3b82f6", hover_color="#3b82f6", 
                      command=lambda: self.show_document(house_reg_pic),
                      state="normal" if "✅" in house_reg_status else "disabled").pack(pady=5, padx=20, fill="x")

    # -------------------------------------------------------------
    # 🚗 CAR TAB MODIFICATIONS
    # -------------------------------------------------------------

    def create_car_tab(self):
        for w in self.car_tab.winfo_children(): w.destroy()
        
        self.price_entries = {} 

        frm = ctk.CTkFrame(self.car_tab, fg_color="transparent")
        frm.pack(fill="both", expand=True, padx=10, pady=10)
        
        frm.grid_rowconfigure(2, weight=1)
        frm.grid_columnconfigure(0, weight=1)

        # 1. INPUT FRAME (แถว 0) - ใช้สำหรับ Add New Car เท่านั้น
        input_frame = ctk.CTkFrame(frm, fg_color=COLOR_SIDEBAR, corner_radius=12, border_color="#334155", border_width=1)
        input_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(0, 10))

        ctk.CTkLabel(input_frame, text="ยี่ห้อ (Brand):").grid(row=0, column=0, padx=8, pady=6, sticky="w")
        self.car_brand = ctk.CTkEntry(input_frame, width=200, fg_color="#334155", border_width=0)
        self.car_brand.grid(row=0, column=1, padx=6, pady=6, sticky="ew")

        ctk.CTkLabel(input_frame, text="รุ่น (Model):").grid(row=1, column=0, padx=8, pady=6, sticky="w")
        self.car_model = ctk.CTkEntry(input_frame, width=200, fg_color="#334155", border_width=0)
        self.car_model.grid(row=1, column=1, padx=6, pady=6, sticky="ew")

        price_frame = ctk.CTkFrame(input_frame, fg_color="transparent")
        price_frame.grid(row=0, column=2, rowspan=2, padx=10, pady=5, sticky="nsew")

        tiers = [(1, "p1"), (7, "p7"), (15, "p15"), (30, "p30")]
        # 💡 [แก้ไข] เก็บ Entry widgets ใน dict ที่ถูกสร้างใน __init__
        for i, (days, name) in enumerate(tiers):
            ctk.CTkLabel(price_frame, text=f"ราคา {days} วัน:").grid(row=i, column=0, padx=5, pady=2, sticky="w")
            entry = ctk.CTkEntry(price_frame, width=100, fg_color="#334155", border_width=0)
            entry.grid(row=i, column=1, padx=5, pady=2)
            ctk.CTkLabel(price_frame, text="บาท").grid(row=i, column=2, padx=5, pady=2)
            # 🚨 [สำคัญ] ต้องใช้ dict ที่ถูกสร้างใน __init__ เพื่อเก็บ Entry
            self.price_entries[name] = entry 

        img_frame = ctk.CTkFrame(input_frame, fg_color="transparent")
        img_frame.grid(row=0, column=3, rowspan=2, padx=10, pady=5, sticky="n")

        ctk.CTkLabel(img_frame, text="รูปภาพรถ:", anchor="w").pack(padx=6, pady=(6,2))
        self.car_image_preview = ctk.CTkLabel(img_frame, text="No Image", width=200, height=120, fg_color="#334155")
        self.car_image_preview.pack(padx=6, pady=(2,6))
        ctk.CTkButton(img_frame, text="Upload Image", fg_color=COLOR_ACCENT, hover_color="#3b82f6", command=self.upload_car_image, corner_radius=10).pack(pady=(0,6))
        
        # 💡 [แก้ไข] มีแค่ปุ่ม ADD และ CLEAR
        btn_frame = ctk.CTkFrame(input_frame, fg_color="transparent")
        btn_frame.grid(row=0, column=4, rowspan=2, padx=10, pady=5, sticky="n")

        self.add_btn = ctk.CTkButton(btn_frame, text="➕ ADD NEW CAR", command=self.add_new_car,
                      fg_color="#28a745", hover_color="#1e7e34", corner_radius=12)
        self.add_btn.pack(pady=5)
        
        # 🚨 [ลบ] ปุ่ม UPDATE ถูกลบออก

        ctk.CTkButton(btn_frame, text="🧹 CLEAR FIELDS", command=self.clear_car_fields,
                      fg_color="#334155", hover_color="#475569", corner_radius=12).pack(pady=5)


        input_frame.grid_columnconfigure(1, weight=1)

        # 2. CONTROL BUTTONS (แถว 1: ปุ่มลบ/รีเฟรช)
        control_frame = ctk.CTkFrame(frm, fg_color="transparent")
        control_frame.grid(row=1, column=0, sticky="e", padx=10, pady=(0, 5))
        
        ctk.CTkButton(control_frame, text="ลบรถที่เลือก", command=self.delete_car,
                      fg_color="#dc3545", hover_color="#c82333", corner_radius=12).pack(side="left", padx=6)
        
        ctk.CTkButton(control_frame, text="🔄 รีเฟรชรายการ", command=self.load_cars,
                      fg_color="#334155", hover_color="#475569", corner_radius=12).pack(side="left", padx=6)


        # 3. TREEVIEW FRAME (แถว 2: ตารางรถ)
        tree_frame = ctk.CTkFrame(frm, fg_color=COLOR_SIDEBAR, corner_radius=12)
        tree_frame.grid(row=2, column=0, sticky="nsew", padx=10, pady=(5, 10))
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        
        # ... (โค้ด Treeview เดิม) ...
        tree_scroll = ttk.Scrollbar(tree_frame)
        tree_scroll.grid(row=0, column=1, sticky="ns", padx=(0, 15), pady=15)

        cols = ("id", "brand", "model", "p1", "p7", "p15", "p30")
        self.car_tree = ttk.Treeview(tree_frame, columns=cols, show="headings", yscrollcommand=tree_scroll.set)
        tree_scroll.config(command=self.car_tree.yview)

        for col, heading in zip(cols, ("ID", "ยี่ห้อ", "รุ่น", "1 วัน", "7 วัน", "15 วัน", "30 วัน")):
            self.car_tree.heading(col, text=heading)
        self.car_tree.column("id", width=40, anchor="center")
        self.car_tree.column("brand", width=140)
        self.car_tree.column("model", width=140)
        self.car_tree.column("p1", width=90, anchor="e")
        self.car_tree.column("p7", width=90, anchor="e")
        self.car_tree.column("p15", width=90, anchor="e")
        self.car_tree.column("p30", width=90, anchor="e")
        
        self.car_tree.grid(row=0, column=0, sticky="nsew", padx=(15, 0), pady=15)
        
        # 🚨 [ลบ] ผูก Event Double-1 และ TreeviewSelect กับ on_car_select (เพราะไม่ต้องการโหลดเข้าช่องกรอกหลัก)
        self.car_tree.bind("<Button-3>", self.do_popup) # คงไว้แค่คลิกขวา

    # 💡 [โค้ดใหม่] ฟังก์ชันแสดงเมนูคลิกขวา (Context Menu)
    def do_popup(self, event):
        # 1. ตรวจสอบว่าผู้ใช้คลิกขวาบนรายการใด
        row_id = self.car_tree.identify_row(event.y)
        
        if row_id:
            # 2. ทำการเลือกรายการนั้น (เพื่อให้ self.car_tree.focus() ทำงาน)
            self.car_tree.selection_set(row_id)
            # 3. ให้รายการนั้นเป็น Focus 
            self.car_tree.focus(row_id)
            
            try:
                 # 4. แสดงเมนู Pop-up ที่ตำแหน่งที่คลิก
                 self.popup_menu.tk_popup(event.x_root, event.y_root, 0)
            finally:
                 # 5. ปล่อยการจับ (Release the grab)
                 self.popup_menu.grab_release()
        else:
            # 💡 [ใหม่] ถ้าคลิกขวาบนพื้นที่ว่าง ให้เคลียร์ selection
            self.car_tree.selection_remove(self.car_tree.selection())
            
    # 💡 [โค้ดใหม่] ฟังก์ชันเรียกใช้ on_car_select() จากเมนูคลิกขวา
    def on_car_select_from_popup(self):
        if self.car_tree.selection():
            self.on_car_select(None)

    def do_popup(self, event):
        # 1. ตรวจสอบว่าผู้ใช้คลิกขวาบนรายการใด
        row_id = self.car_tree.identify_row(event.y)
        
        if row_id:
            # 2. ทำการเลือกรายการนั้น (เพื่อให้ self.car_tree.focus() ทำงาน)
            self.car_tree.selection_set(row_id)
            # 3. ให้รายการนั้นเป็น Focus 
            self.car_tree.focus(row_id)
            
            try:
                 # 4. แสดงเมนู Pop-up ที่ตำแหน่งที่คลิก
                 self.popup_menu.tk_popup(event.x_root, event.y_root, 0)
            finally:
                 # 5. ปล่อยการจับ (Release the grab)
                 self.popup_menu.grab_release()
        else:
            # 💡 [ใหม่] ถ้าคลิกขวาบนพื้นที่ว่าง ให้เคลียร์ selection
            self.car_tree.selection_remove(self.car_tree.selection())

    # ❌ [แก้ไข] เมธอด upload_car_image ที่เพิ่มเข้ามา
    def upload_car_image(self):
        """
        เปิด File Dialog ให้ผู้ใช้เลือกรูปภาพรถ และแสดงตัวอย่าง
        """
        p = filedialog.askopenfilename(
            title="Choose Car Image", 
            filetypes=[("Images",".png;.jpg;*.jpeg")]
        )
        if not p: return
        
        # 1. เก็บเส้นทางของไฟล์ที่เลือก
        self.uploaded_car_image_path = p
        
        # 2. แสดงรูปภาพตัวอย่าง
        try:
            thumb = load_image_thumbnail(p, size=(200,120))
            if thumb:
                self.car_image_ref = thumb 
                self.car_image_preview.configure(image=thumb, text="")
            else:
                self.car_image_preview.configure(image=None, text="Image Load Failed")
        except Exception as e:
            messagebox.showerror("Image Error", f"Failed to load image: {e}")
            self.car_image_preview.configure(image=None, text="No Image")


    # 💡 [แก้ไข] ปรับ on_car_select ให้รับ Event ที่เป็น None ได้
    def on_car_select(self, event): 
        selected = self.car_tree.selection()
        
        # 🚨 [แก้ไข] ถ้าไม่มีรายการถูกเลือกหรือมีการคลิกที่ไม่ใช่รายการ ให้หยุด
        if not selected: 
            # 💡 [เพิ่ม] เรียก clear fields เพื่อออกจากโหมดแก้ไขถ้าคลิกนอกรายการ
            self.clear_car_fields() 
            return

        # ดึง ID ของรถจาก iid (ซึ่งถูกตั้งเป็น car_id)
        car_id_str = self.car_tree.focus() 
        
        try:
             self.editing_car_id = int(car_id_str)
        except ValueError:
             # 🚨 [แก้ไข] ป้องกันการเกิด error หาก ID เป็นค่าที่ไม่ถูกต้อง
             self.clear_car_fields()
             messagebox.showerror("Error", "Internal ID error. Please refresh.")
             return
             
        # ใช้รายการที่ถูกเลือก
        item = self.car_tree.item(selected[0], "values")

        # 💡 1. ตั้งค่าปุ่มเพื่อเข้าสู่โหมดแก้ไข
        self.add_btn.configure(state="disabled")
        self.update_btn.configure(state="normal") # <--- ตั้งค่าปุ่ม UPDATE เป็น normal
        
        # 💡 2. [แก้ไข] ล้างช่องกรอกทั้งหมด แต่คงสถานะปุ่ม (สำคัญมาก)
        self.clear_car_fields(clear_state=False) # <--- ส่ง False
        
        # 💡 3. ใส่ข้อมูลกลับ
        # Index 1 = brand, Index 2 = model
        self.car_brand.insert(0, item[1])
        self.car_model.insert(0, item[2])
        
        # 💡 4. [แก้ไข] ลบจุลภาค (,) ออกจากสตริงก่อนใส่กลับเข้าไปใน Entry
        # Index 3 = p1, Index 4 = p7, Index 5 = p15, Index 6 = p30
        self.price_entries['p1'].insert(0, item[3].replace(',', '')) 
        self.price_entries['p7'].insert(0, item[4].replace(',', ''))
        self.price_entries['p15'].insert(0, item[5].replace(',', ''))
        self.price_entries['p30'].insert(0, item[6].replace(',', ''))

        try:
            # ดึง image_path จาก DB โดยตรง (ไม่มีใน Treeview values)
            self.cursor.execute("SELECT image_path FROM cars WHERE id=?", (self.editing_car_id,))
            img = self.cursor.fetchone()
            imgpath = img[0] if img else None
            
            # โหลดรูปภาพปัจจุบันเพื่อแสดงพรีวิว
            thumb = load_image_thumbnail(imgpath, size=(200,120))
            if thumb:
                # 💡 [แก้ไข/ยืนยัน] เก็บ Reference ที่นี่อย่างถูกต้อง
                self.car_image_ref = thumb 
                self.car_image_preview.configure(image=thumb, text="")
            else:
                self.car_image_preview.configure(image=None, text="No Image")
                
            self.uploaded_car_image_path = None # ล้าง path ที่อัปโหลดใหม่
        # 🚨 [แก้ไข] ดักจับ Exception ที่อาจเกิดจากการโหลดภาพใน load_image_thumbnail
        except Exception as e:
             # เมื่อเกิดข้อผิดพลาดนี้ ให้แสดง messagebox และตั้งค่าพรีวิวเป็น No Image
             messagebox.showerror("Image Load Error", f"Failed to load image for car ID {self.editing_car_id}: {e}")
             self.car_image_preview.configure(image=None, text="No Image")


    # 💡 [โค้ดเดิม] สำหรับการเพิ่มรถใหม่เท่านั้น
    def add_new_car(self):
        # 💡 [แก้ไข] เรียกใช้ _validate_and_prepare_car_data
        brand, model, p1, p7, p15, p30, image_final_path = self._validate_and_prepare_car_data()
        if brand is None: return

        try:
            self.cursor.execute("INSERT INTO cars (brand, model, price_1day, price_7day, price_15day, price_30day, image_path) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                (brand, model, p1, p7, p15, p30, image_final_path))
            self.db_conn.commit()
            messagebox.showinfo("Success", "เพิ่มรถใหม่เรียบร้อยแล้ว")
        except Exception as e:
            messagebox.showerror("Error", f"ไม่สามารถเพิ่มรถได้: {e}")

        self.load_cars()
        self.clear_car_fields()

    # 💡 [โค้ดใหม่] สำหรับการอัปเดตรถที่มีอยู่เท่านั้น
    def update_existing_car(self):
        # 💡 [สำคัญ] ตรวจสอบว่า ID ถูกตั้งค่าหรือไม่ (ถ้าเป็น None จะเตือน)
        if not self.editing_car_id:
            messagebox.showwarning("Warning", "กรุณาดับเบิลคลิกที่แถวรถเพื่อเลือกรายการที่จะอัปเดต")
            return
            
        # 💡 [แก้ไข] เรียกใช้ _validate_and_prepare_car_data (is_update=True)
        brand, model, p1, p7, p15, p30, image_final_path = self._validate_and_prepare_car_data(is_update=True)
        if brand is None: return

        try:
            # 2. คำสั่ง UPDATE SQL (ใช้ image_final_path ที่เตรียมไว้)
            self.cursor.execute("""
                UPDATE cars SET brand=?, model=?, price_1day=?, price_7day=?, price_15day=?, price_30day=?, image_path=?
                WHERE id=?
            """, (brand, model, p1, p7, p15, p30, image_final_path, self.editing_car_id))
            self.db_conn.commit()
            messagebox.showinfo("Success", f"อัปเดตรถ ID {self.editing_car_id} เรียบร้อยแล้ว")
        except Exception as e:
            messagebox.showerror("Error", f"ไม่สามารถอัปเดตรถได้: {e}")

        self.load_cars()
        self.clear_car_fields()


    # 💡 [โค้ดใหม่] ฟังก์ชันย่อยสำหรับตรวจสอบและเตรียมข้อมูล (ใช้ร่วมกัน)
    def _validate_and_prepare_car_data(self, is_update=False):
        brand = self.car_brand.get().strip()
        model = self.car_model.get().strip()
        try:
            # 💡 [แก้ไข] ต้องเรียก .replace(',', '') ก่อนแปลงเป็น int
            p1 = int(self.price_entries['p1'].get().replace(',', ''))
            p7 = int(self.price_entries['p7'].get().replace(',', ''))
            p15 = int(self.price_entries['p15'].get().replace(',', ''))
            p30 = int(self.price_entries['p30'].get().replace(',', ''))
        except ValueError:
            messagebox.showwarning("Error", "ราคาทุกช่องต้องเป็นตัวเลขจำนวนเต็มเท่านั้น")
            return None, None, None, None, None, None, None

        if not brand or not model or p1 < 0 or p7 < 0 or p15 < 0 or p30 < 0:
            messagebox.showwarning("Error", "กรุณากรอกข้อมูลให้ครบถ้วนและราคาต้องมากกว่าหรือเท่ากับ 0")
            return None, None, None, None, None, None, None

        image_final_path = None
        if getattr(self, "uploaded_car_image_path", None):
            # 1. หากมีการเลือกรูปใหม่ ให้อัปโหลด
            image_final_path = copy_car_image(self.uploaded_car_image_path, brand, model)
            # 💡 [เพิ่ม] หาก copy_car_image ล้มเหลว ให้ใช้ DEFAULT
            if not image_final_path: image_final_path = DEFAULT_IMAGE_PATH 
            
        elif is_update:
            # 2. หากเป็นการอัปเดตและไม่มีรูปใหม่ ให้ใช้รูปเดิม
            self.cursor.execute("SELECT image_path FROM cars WHERE id=?", (self.editing_car_id,))
            img_result = self.cursor.fetchone()
            image_final_path = img_result[0] if img_result else None
            # 💡 [แก้ไข] หากไม่มีรูปเดิม (NULL) หรือไฟล์ไม่อยู่ ให้ใช้ DEFAULT_IMAGE_PATH
            if not image_final_path or not os.path.exists(image_final_path):
                 image_final_path = DEFAULT_IMAGE_PATH
        else:
             # 3. หากเป็นการ Add New Car และไม่มีการอัปโหลดรูป ให้ใช้ Default
             image_final_path = DEFAULT_IMAGE_PATH

        return brand, model, p1, p7, p15, p30, image_final_path


    # 💡 [แก้ไข] เพิ่ม optional parameter สำหรับการล้างสถานะปุ่ม
    def clear_car_fields(self, clear_state=True):
        try:
            # 1. ล้างช่องกรอกทั้งหมด
            self.car_brand.delete(0, tk.END)
            self.car_model.delete(0, tk.END)
            for entry in self.price_entries.values():
                 entry.delete(0, tk.END)
        except Exception: 
             return
        
        # 💡 [แก้ไขจุดสำคัญ] โหลดรูปภาพ Default และเก็บ Reference ใหม่ทันที
        try:
            # โหลดรูป Default
            default_thumb = load_image_thumbnail(DEFAULT_IMAGE_PATH, size=(200, 120))
            if default_thumb:
                self.car_image_ref = default_thumb # 🚨 เก็บ Reference ของรูป Default
                self.car_image_preview.configure(image=default_thumb, text="")
            else:
                 self.car_image_preview.configure(image=None, text="No Image")
        except Exception:
             self.car_image_preview.configure(image=None, text="No Image")
             
        self.uploaded_car_image_path = None
        self.editing_car_id = None
        
        if clear_state:
            # 2. ตั้งค่าสถานะปุ่มกลับสู่โหมด "เพิ่มรถ"
            self.add_btn.configure(state="normal")

    def load_cars(self):
        # 💡 [แก้ไข] ตรวจสอบว่าวิดเจ็ตได้ถูกสร้างใน car_tab แล้วหรือไม่
        if hasattr(self, 'car_tree'): # ตรวจสอบ Treeview
             self.clear_car_fields()  # [แก้ไข] เรียก clear_car_fields เพื่อรีเซ็ตหน้าจอแก้ไข (จะมีการตั้งค่ารูป Default ที่ปลอดภัย)
        else:
            return

        for i in self.car_tree.get_children(): self.car_tree.delete(i)
        
        self.cursor.execute("SELECT id, brand, model, price_1day, price_7day, price_15day, price_30day FROM cars ORDER BY id DESC")
        for row in self.cursor.fetchall():
            car_id = row[0]
            # 💡 [แก้ไข] ใช้ pretty_currency สำหรับแสดงผล
            formatted_row = (car_id, row[1], row[2], pretty_currency(row[3]), pretty_currency(row[4]), pretty_currency(row[5]), pretty_currency(row[6]))
            self.car_tree.insert("", tk.END, values=formatted_row, iid=car_id) # 💡 ใช้ car_id เป็น iid
    def delete_car(self):
        selected = self.car_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "กรุณาเลือกรถที่ต้องการลบ")
            return

        # ดึง ID ของรถจากรายการที่เลือก (ค่าแรกใน values)
        try:
            # 💡 [แก้ไข] ใช้ self.car_tree.focus() เพื่อให้ทำงานได้เมื่อเลือกจากเมนูคลิกขวา
            car_id_str = self.car_tree.focus() 
            car_id = int(car_id_str) 
        except Exception:
             messagebox.showerror("Error", "ไม่สามารถดึงรหัสรถที่ถูกต้องได้ กรุณาเลือกรถใหม่")
             return

        if messagebox.askyesno("Confirm Delete", f"คุณต้องการลบรถ ID {car_id} นี้หรือไม่? ข้อมูลการเช่าที่เกี่ยวข้องจะถูกลบด้วย"):
            try:
                # 1. ลบไฟล์รูปภาพที่เกี่ยวข้อง (ถ้ามี)
                self.cursor.execute("SELECT image_path FROM cars WHERE id=?", (car_id,))
                r = self.cursor.fetchone()
                if r and r[0] and os.path.exists(r[0]):
                    # 💡 [แก้ไข] ตรวจสอบว่าไม่ใช่รูป default ก่อนลบ (เพื่อไม่ให้ลบไฟล์ default)
                    if r[0] != DEFAULT_IMAGE_PATH: 
                        try: 
                            os.remove(r[0])
                        except Exception as e_img: 
                            print(f"Warning: Could not delete image file: {e_img}") 
                        
                # 2. ลบรายการเช่าที่อ้างอิงถึงรถคันนี้
                self.cursor.execute("DELETE FROM rentals WHERE car_id=?", (car_id,))
                
                # 3. ลบรายการรถ
                self.cursor.execute("DELETE FROM cars WHERE id=?", (car_id,))
                
                self.db_conn.commit()
                
                messagebox.showinfo("Success", f"ลบรถ ID {car_id} และรายการเช่าที่เกี่ยวข้องเรียบร้อยแล้ว")
                
            except Exception as e_db:
                messagebox.showerror("Error", f"เกิดข้อผิดพลาดในการลบข้อมูล: {e_db}")
                self.db_conn.rollback() 
                
            self.load_cars()
            if str(self.editing_car_id) == str(car_id): 
                self.clear_car_fields()

    def create_user_tab(self):
        for w in self.user_tab.winfo_children(): w.destroy()

        frm = ctk.CTkFrame(self.user_tab, fg_color="transparent")
        frm.pack(fill="both", expand=True, padx=10, pady=10)

        # --- 💡 [แก้ไข] Treeview Container ---
        tree_container = ctk.CTkFrame(frm, fg_color=COLOR_SIDEBAR, corner_radius=12)
        tree_container.pack(fill="both", expand=True, padx=10, pady=10)
        
        tree_scroll = ttk.Scrollbar(tree_container)
        tree_scroll.pack(side="right", fill="y")

        # 💡 [แก้ไข] เพิ่มคอลัมน์สำหรับเก็บ Document Paths
        cols = ("id", "username", "role", "email", "tel", "id_card_pic", "house_reg_pic")
        # 💡 [แก้ไข] ซ่อนคอลัมน์สำหรับเก็บ Path
        self.user_tree = ttk.Treeview(tree_container, columns=cols, show="headings", yscrollcommand=tree_scroll.set)
        tree_scroll.config(command=self.user_tree.yview)
        
        for col, heading in zip(cols, ("ID", "ชื่อผู้ใช้", "สิทธิ์", "อีเมล", "เบอร์โทร", "บัตรปชช. Path", "ทะเบียนบ้าน Path")):
            self.user_tree.heading(col, text=heading)
        
        self.user_tree.column("id", width=40, anchor="center")
        self.user_tree.column("username", width=160)
        self.user_tree.column("role", width=80, anchor="center")
        self.user_tree.column("email", width=220)
        self.user_tree.column("tel", width=140)
        self.user_tree.column("id_card_pic", width=0, stretch=tk.NO) # 💡 [ใหม่] ซ่อนคอลัมน์
        self.user_tree.column("house_reg_pic", width=0, stretch=tk.NO) # 💡 [ใหม่] ซ่อนคอลัมน์
        
        self.user_tree.pack(fill="both", expand=True, side="left", padx=15, pady=15)

        # --- 💡 [แก้ไข] เพิ่มปุ่ม View Documents ---
        btn_frame = ctk.CTkFrame(frm, fg_color="transparent")
        btn_frame.pack(pady=10)

        ctk.CTkButton(btn_frame, text="🛡️ Promote to Admin", command=lambda: self.change_role("admin"),
                      fg_color=COLOR_PRIMARY, hover_color=COLOR_HOVER, corner_radius=12).pack(side="left", padx=6)
        ctk.CTkButton(btn_frame, text="👤 Demote to User", command=lambda: self.change_role("user"),
                      fg_color=COLOR_ACCENT, hover_color="#3b82f6", corner_radius=12).pack(side="left", padx=6)
                      
        # ✅ [ใหม่] ปุ่มสำหรับเปิดดูเอกสาร
        self.view_docs_btn = ctk.CTkButton(btn_frame, text="📄 View Documents", command=self.view_user_documents,
                      fg_color="#17a2b8", hover_color="#138496", corner_radius=12)
        self.view_docs_btn.pack(side="left", padx=6) 
        
        # 🚨 [ใหม่] ปุ่มสำหรับลบบัญชีผู้ใช้
        ctk.CTkButton(btn_frame, text="❌ Delete User Account", command=self.delete_user_account, # <--- เพิ่มตรงนี้
                      fg_color="#dc3545", hover_color="#c82333", corner_radius=12).pack(side="left", padx=10)
        
        ctk.CTkButton(btn_frame, text="🔄 Refresh", command=self.load_users,
                      fg_color="#334155", hover_color="#475569", corner_radius=12).pack(side="left", padx=6)

        self.load_users()
        
    def load_users(self):
        if not hasattr(self, 'user_tree'): return
        
        for i in self.user_tree.get_children(): self.user_tree.delete(i)
        # 💡 [แก้ไข] ดึงคอลัมน์ id_card_pic และ house_reg_pic มาเพิ่ม
        self.cursor.execute("SELECT id, username, role, email, tel, id_card_pic, house_reg_pic FROM users ORDER BY id")
        for row in self.cursor.fetchall(): self.user_tree.insert("", tk.END, values=row)

# ... (เพิ่มเมธอด view_user_documents)

    def view_user_documents(self):
        selected = self.user_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "กรุณาเลือกผู้ใช้เพื่อดูเอกสาร")
            return

        item = self.user_tree.item(selected[0])
        # ดึงค่าจากคอลัมน์ที่ 5 (id_card_pic) และ 6 (house_reg_pic)
        id_card_pic = item['values'][5]
        house_reg_pic = item['values'][6]
        username = item['values'][1]
        
        # 💡 [ใหม่] สร้าง Pop-up เพื่อให้เลือกเอกสาร
        top = ctk.CTkToplevel(self.master)
        top.title(f"Documents for {username}")
        top.geometry("400x200")
        top.grab_set() 
        top.resizable(False, False)
        top.configure(fg_color="#0f172a")

        ctk.CTkLabel(top, text="Select Document to View", font=("Segoe UI Black", 20), text_color=COLOR_PRIMARY).pack(pady=10)
        
        # ปุ่ม View ID Card
        id_card_status = "✅ Found" if id_card_pic and os.path.exists(id_card_pic) else "❌ Not Found"
        id_card_color = "#28a745" if "✅" in id_card_status else "#dc3545"
        ctk.CTkButton(top, text=f"View ID Card ({id_card_status})", 
                      fg_color="#3b82f6", hover_color="#3b82f6", 
                      command=lambda: self.show_document(id_card_pic),
                      state="normal" if "✅" in id_card_status else "disabled").pack(pady=5, padx=20, fill="x")

        # ปุ่ม View House Registration
        house_reg_status = "✅ Found" if house_reg_pic and os.path.exists(house_reg_pic) else "❌ Not Found"
        house_reg_color = "#28a745" if "✅" in house_reg_status else "#dc3545"
        ctk.CTkButton(top, text=f"View House Reg. ({house_reg_status})", 
                      fg_color="#3b82f6", hover_color="#3b82f6", 
                      command=lambda: self.show_document(house_reg_pic),
                      state="normal" if "✅" in house_reg_status else "disabled").pack(pady=5, padx=20, fill="x")
        
    def change_role(self, new_role):
        selected = self.user_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "กรุณาเลือกผู้ใช้ที่ต้องการเปลี่ยนสิทธิ์")
            return

        selected_item_id = self.user_tree.focus() # ดึง iid ซึ่งคือ ID จริงของ DB
        if not selected_item_id: return
        
        user_id = int(selected_item_id) # ID จริงที่ซ่อนไว้ใน iid
        
        # ดึง username จาก item's values (คอลัมน์ที่ 2 ของ values ซึ่งเป็น index 1)
        username = self.user_tree.item(selected[0])["values"][1]

        if username == "admin" and new_role == "user":
            messagebox.showerror("Error", "ไม่สามารถเปลี่ยนสิทธิ์ผู้ใช้ 'admin' เป็น 'user' ได้")
            return

        self.cursor.execute("UPDATE users SET role=? WHERE id=?", (new_role, user_id))
        self.db_conn.commit()
        messagebox.showinfo("Success", f"เปลี่ยนสิทธิ์ผู้ใช้ {username} เป็น {new_role} เรียบร้อยแล้ว")
        self.load_users()

    def create_rental_tab(self):
        for w in self.rental_tab.winfo_children(): w.destroy()

        frm = ctk.CTkFrame(self.rental_tab, fg_color="transparent")
        frm.pack(fill="both", expand=True, padx=10, pady=10)

        tree_container = ctk.CTkFrame(frm, fg_color=COLOR_SIDEBAR, corner_radius=12)
        tree_container.pack(fill="both", expand=True, padx=10, pady=10)
        
        tree_scroll = ttk.Scrollbar(tree_container)
        tree_scroll.pack(side="right", fill="y")

        # ⚙️ [แก้ไข] เพิ่ม Start/End Date, Return Status
        cols = ("id", "user", "car", "start_date", "end_date", "days", "total", "status", "return_status")
        self.rental_tree = ttk.Treeview(tree_container, columns=cols, show="headings", yscrollcommand=tree_scroll.set)
        tree_scroll.config(command=self.rental_tree.yview)

        headings = ("ID", "User", "Car Model", "Start Date", "End Date", "Days", "Total (THB)", "Status", "Return Status")
        for col, text in zip(cols, headings): self.rental_tree.heading(col, text=text)

        self.rental_tree.column("id", width=40, anchor="center")
        self.rental_tree.column("user", width=100)
        self.rental_tree.column("car", width=200)
        self.rental_tree.column("start_date", width=90, anchor="center")
        self.rental_tree.column("end_date", width=90, anchor="center")
        self.rental_tree.column("days", width=50, anchor="center")
        self.rental_tree.column("total", width=100, anchor="e")
        self.rental_tree.column("status", width=90, anchor="center")
        self.rental_tree.column("return_status", width=90, anchor="center")

        self.rental_tree.pack(fill="both", expand=True, side="left", padx=15, pady=15)

        ctk.CTkButton(frm, text="🔄 Refresh", command=self.load_rentals,
                      fg_color="#334155", hover_color="#475569", corner_radius=12).pack(pady=10)

        self.load_rentals()

    def load_rentals(self):
        # 💡 [แก้ไข] ต้องตรวจสอบว่า rental_tree ถูกสร้างแล้วหรือไม่
        if not hasattr(self, 'rental_tree'): return
        
        for i in self.rental_tree.get_children(): self.rental_tree.delete(i)
        self.rental_tree.tag_configure('paid', foreground='#28a745')
        self.rental_tree.tag_configure('unpaid', foreground=COLOR_PRIMARY)
        self.rental_tree.tag_configure('pending_cart', foreground='#ffc107')
        self.rental_tree.tag_configure('cancelled', foreground='#dc3545')
        self.rental_tree.tag_configure('returned', background='#17a2b8', foreground='white') # ⚙️ Highlight Returned

        self.cursor.execute("""
            SELECT r.id, r.username, c.brand, c.model, r.start_date, r.end_date, r.days, r.total_with_vat, r.status, r.return_status
            FROM rentals r JOIN cars c ON r.car_id = c.id ORDER BY r.id DESC
        """)

        for row in self.cursor.fetchall():
            rid, username, brand, model, start_date, end_date, days, total, status, return_status = row
            carname = f"{brand} {model}"
            
            # ⚙️ Format Status
            display_status = status.capitalize().replace('_', ' ')
            display_return = return_status.capitalize()
            if status == 'paid' and return_status == 'returned':
                tag = 'returned'
            else:
                tag = status.lower().replace(' ', '_')
            
            # 💡 [แก้ไข] ใช้ pretty_currency สำหรับแสดงผลรวม
            formatted_row = (rid, username, carname, start_date, end_date, days, pretty_currency(total), display_status, display_return)
            self.rental_tree.insert("", tk.END, values=formatted_row, tags=(tag,))

    def open_edit_car_popup(self):
        selected = self.car_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "กรุณาเลือกรายการรถที่ต้องการแก้ไข")
            return
            
        car_id_str = self.car_tree.focus() 
        try:
             car_id = int(car_id_str)
        except ValueError:
             messagebox.showerror("Error", "Internal ID error. Please refresh.")
             return
             
        # ดึงข้อมูลทั้งหมดของรถคันนี้
        self.cursor.execute("SELECT id, brand, model, price_1day, price_7day, price_15day, price_30day, image_path FROM cars WHERE id=?", (car_id,))
        car_data = self.cursor.fetchone()
        
        if not car_data:
             messagebox.showerror("Error", "ไม่พบข้อมูลรถที่จะแก้ไข")
             return

        top = ctk.CTkToplevel(self.master)
        top.title(f"🔄 Edit Car: {car_data[1]} {car_data[2]}")
        top.geometry("650x550")
        top.grab_set() 
        top.resizable(False, False)
        top.configure(fg_color="#0f172a")

        # 1. Input Fields Frame
        input_frame = ctk.CTkFrame(top, fg_color=COLOR_SIDEBAR, corner_radius=12, border_color="#334155", border_width=1)
        input_frame.pack(padx=20, pady=20, fill="x")
        input_frame.grid_columnconfigure(1, weight=1)

        # Labels and Entry Widgets (เหมือนเดิม)
        ctk.CTkLabel(input_frame, text="ยี่ห้อ (Brand):", anchor="w").grid(row=0, column=0, padx=8, pady=6, sticky="w")
        ent_brand = ctk.CTkEntry(input_frame, width=200, fg_color="#334155", border_width=0)
        ent_brand.grid(row=0, column=1, padx=6, pady=6, sticky="ew")
        ent_brand.insert(0, car_data[1])

        ctk.CTkLabel(input_frame, text="รุ่น (Model):", anchor="w").grid(row=1, column=0, padx=8, pady=6, sticky="w")
        ent_model = ctk.CTkEntry(input_frame, width=200, fg_color="#334155", border_width=0)
        ent_model.grid(row=1, column=1, padx=6, pady=6, sticky="ew")
        ent_model.insert(0, car_data[2])
        
        # Price Entries
        price_fields = {} # เก็บ Entry ของราคา
        price_box = ctk.CTkFrame(input_frame, fg_color="transparent")
        price_box.grid(row=2, column=0, columnspan=2, padx=10, pady=5, sticky="ew")
        price_box.grid_columnconfigure((1, 3, 5, 7), weight=1)

        tiers = [(1, "p1", car_data[3]), (7, "p7", car_data[4]), (15, "p15", car_data[5]), (30, "p30", car_data[6])]
        
        current_col = 0
        for days, name, price in tiers:
            ctk.CTkLabel(price_box, text=f"Price {days} Day:", anchor="w").grid(row=0, column=current_col, padx=5, pady=5, sticky="w")
            entry = ctk.CTkEntry(price_box, width=80, fg_color="#334155", border_width=0)
            entry.grid(row=0, column=current_col + 1, padx=(0, 15), pady=5, sticky="ew")
            entry.insert(0, str(price)) # ใส่ราคาเดิม
            price_fields[name] = entry
            current_col += 2

        # 2. Image Preview & Upload (ใช้ Logic เดิม)
        img_frame = ctk.CTkFrame(top, fg_color="#1e293b", corner_radius=12)
        img_frame.pack(padx=20, pady=10, fill="x")
        
        ctk.CTkLabel(img_frame, text="Current Image:", anchor="w").pack(padx=6, pady=(10,5))
        
        # 🚨 [สำคัญ] ต้องใช้ตัวแปรเฉพาะใน Pop-up
        self.popup_img_path = car_data[7] 
        
        def load_popup_image(path):
            img = load_image_thumbnail(path, size=(200,120))
            if img:
                 self.popup_car_image_ref = img 
                 popup_img_label.configure(image=img, text="")
            else:
                 popup_img_label.configure(image=None, text="No Image")
        
        popup_img_label = ctk.CTkLabel(img_frame, text="No Image", width=200, height=120, fg_color="#334155")
        popup_img_label.pack(pady=5)
        load_popup_image(self.popup_img_path)
        
        # 🚨 [สำคัญ] ฟังก์ชันอัปโหลดภาพชั่วคราวสำหรับ Pop-up
        def popup_upload_image():
            p = filedialog.askopenfilename(title="Choose Car Image", filetypes=[("Images",".png;.jpg;*.jpeg")])
            if not p: return
            self.popup_img_path = p # เก็บ path ชั่วคราว
            load_popup_image(p) # แสดงภาพพรีวิว

        ctk.CTkButton(img_frame, text="Upload New Image", fg_color=COLOR_ACCENT, hover_color="#3b82f6", command=popup_upload_image, corner_radius=10).pack(pady=(5,10))
        
        # 3. Action Buttons
        def save_changes():
            # 🚨 เรียกฟังก์ชัน Update พร้อมส่ง Entry Widgets และ Toplevel ไป
            self._update_car_from_popup(top, car_id, ent_brand, ent_model, price_fields, self.popup_img_path)

        ctk.CTkButton(top, text="✅ Save Changes", command=save_changes,
                      fg_color="#28a745", hover_color="#1e7e34", corner_radius=12, height=40).pack(pady=(20, 10), fill="x", padx=20)
        
        ctk.CTkButton(top, text="❌ Cancel", command=top.destroy,
                      fg_color="#334155", hover_color="#475569", corner_radius=12, height=35).pack(pady=(0, 20), fill="x", padx=20)


    # 💡 [โค้ดใหม่] ฟังก์ชันสำหรับบันทึกข้อมูลที่แก้ไขจาก Pop-up
    def _update_car_from_popup(self, top_window, car_id, ent_brand, ent_model, price_fields, new_image_path):
        brand = ent_brand.get().strip()
        model = ent_model.get().strip()
        
        # 1. ตรวจสอบและแปลงราคาทั้งหมด
        try:
            p1 = int(price_fields['p1'].get().replace(',', ''))
            p7 = int(price_fields['p7'].get().replace(',', ''))
            p15 = int(price_fields['p15'].get().replace(',', ''))
            p30 = int(price_fields['p30'].get().replace(',', ''))
        except ValueError:
            messagebox.showwarning("Error", "ราคาทุกช่องต้องเป็นตัวเลขจำนวนเต็มเท่านั้น")
            return
            
        if not brand or not model or p1 < 0 or p7 < 0 or p15 < 0 or p30 < 0:
            messagebox.showwarning("Error", "กรุณากรอกข้อมูลให้ครบถ้วนและราคาต้องมากกว่าหรือเท่ากับ 0")
            return

        image_final_path = None
        
        # 2. จัดการรูปภาพ
        self.cursor.execute("SELECT image_path FROM cars WHERE id=?", (car_id,))
        old_image_path = self.cursor.fetchone()[0]

        if new_image_path and new_image_path != old_image_path:
            # 2.1 หากมีการเลือกรูปใหม่ (path ชั่วคราวไม่เท่ากับ path เดิม)
            if os.path.exists(new_image_path) and new_image_path not in [DEFAULT_IMAGE_PATH, old_image_path]: 
                 image_final_path = copy_car_image(new_image_path, brand, model)
            else:
                 # 2.2 ถ้ามีการเปลี่ยนชื่อ/รุ่น แต่ไม่ได้เปลี่ยนรูป ให้ใช้ path เดิม
                 image_final_path = old_image_path
        else:
             # 2.3 ถ้าไม่มีการเปลี่ยนแปลงรูปภาพ ให้ใช้ path เดิม
             image_final_path = old_image_path
             
        # 3. คำสั่ง UPDATE SQL
        try:
            self.cursor.execute("""
                UPDATE cars SET brand=?, model=?, price_1day=?, price_7day=?, price_15day=?, price_30day=?, image_path=?
                WHERE id=?
            """, (brand, model, p1, p7, p15, p30, image_final_path, car_id))
            self.db_conn.commit()
            
            messagebox.showinfo("Success", f"แก้ไขข้อมูลรถ ID {car_id} เรียบร้อยแล้ว")
            
            # 4. ปิด Pop-up และรีโหลดตาราง
            top_window.destroy()
            self.load_cars()
            
        except Exception as e:
            messagebox.showerror("Error", f"ไม่สามารถแก้ไขข้อมูลรถได้: {e}")

    def delete_user_account(self):
        selected = self.user_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "กรุณาเลือกบัญชีผู้ใช้ที่ต้องการลบ")
            return

        user_info = self.user_tree.item(selected[0])["values"]
        user_id = user_info[0]
        username = user_info[1]

        if username == "admin":
            messagebox.showerror("Error", "ไม่สามารถลบบัญชีผู้ใช้ 'admin' ได้")
            return
            
        # 1. ยืนยันการลบ
        if not messagebox.askyesno("Confirm Delete", f"คุณต้องการลบบัญชีผู้ใช้ '{username}' (ID: {user_id}) หรือไม่? การดำเนินการนี้จะลบ:\n- ข้อมูลผู้ใช้\n- ประวัติการเช่ารถทั้งหมดของเขา"):
            return

        try:
            # 2. ลบไฟล์เอกสารที่เกี่ยวข้อง
            # ดึง path ของไฟล์ทั้งหมดก่อนลบผู้ใช้
            self.cursor.execute("SELECT profile_pic, id_card_pic, house_reg_pic FROM users WHERE id=?", (user_id,))
            files_to_delete = self.cursor.fetchone()
            
            if files_to_delete:
                for file_path in files_to_delete:
                    if file_path and os.path.exists(file_path):
                        try: 
                            os.remove(file_path)
                        except Exception as e_file: 
                            print(f"Warning: Could not delete file {file_path}. Error: {e_file}")
                            
            # 3. ลบรายการเช่าที่เกี่ยวข้องกับผู้ใช้นี้ทั้งหมด
            self.cursor.execute("DELETE FROM rentals WHERE username=?", (username,))
            
            # 4. ลบข้อมูลผู้ใช้
            self.cursor.execute("DELETE FROM users WHERE id=?", (user_id,))
            
            self.db_conn.commit()
            
            messagebox.showinfo("Success", f"ลบบัญชีผู้ใช้ '{username}' และข้อมูลที่เกี่ยวข้องทั้งหมดเรียบร้อยแล้ว")
            
        except Exception as e_db:
            messagebox.showerror("Error", f"เกิดข้อผิดพลาดในการลบข้อมูล: {e_db}")
            self.db_conn.rollback() 
            
        # 5. รีโหลดตาราง
        self.load_users()
        # 🚨 [สำคัญ] ต้องรีโหลดตารางรายการเช่าด้วย หากรายการเช่าถูกลบไป
        self.load_rentals()

# --------- RUN APP ----------
if __name__ == "__main__":
    app = DeluxCarApp()
    app.mainloop()