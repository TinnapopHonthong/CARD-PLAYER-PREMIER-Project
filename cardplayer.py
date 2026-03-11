#cardplayer.py
#importing requred module 
import os
import sqlite3
from pathlib import Path

DB_PATH = os.path.join(os.path.dirname(__file__), "cardplayer.db")


# ----- ฟังก์ชันเปิด/ปิดการเชื่อมต่อ -----
def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn

# ----- สร้างตาราง -----
def init_db():
    with get_connection() as conn:
        cur = conn.cursor()

        # users
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fullname     TEXT NOT NULL,
                username     TEXT NOT NULL UNIQUE,
                password     TEXT NOT NULL,
                email        TEXT NOT NULL,
                role         TEXT NOT NULL CHECK(role IN ('admin','user')),
                phone        TEXT,
                address      TEXT,
                avatar_path  TEXT
            );
        """)

        # products
        cur.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name         TEXT NOT NULL,
                category     TEXT NOT NULL,
                price        REAL NOT NULL,
                promo_price  REAL,
                promo_active INTEGER NOT NULL DEFAULT 0,   -- 0/1
                stock        INTEGER NOT NULL DEFAULT 0,
                cover_image  TEXT,
                description  TEXT,
                created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at   DATETIME DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # product images
        cur.execute("""
            CREATE TABLE IF NOT EXISTS product_images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                image_path TEXT NOT NULL,
                sort_order INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
            );
        """)

        # cart
        cur.execute("""
            CREATE TABLE IF NOT EXISTS cart (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username   TEXT NOT NULL,
                product_id INTEGER NOT NULL,
                qty        INTEGER NOT NULL DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(username, product_id),
                FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
            );
        """)

        conn.commit()

# ====================== LOGIN CHECK ======================
def check_login(username: str, password: str):
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT password, role, fullname FROM users WHERE username = ?",
            (username,)
        )
        row = cur.fetchone()
        conn.close()

        if not row:
            return False, "ไม่พบบัญชีผู้ใช้นี้"

        pw_db, role_db, fullname_db = row

        # ตอนนี้เรายังเก็บ pw แบบ plain ตามโค้ดของคุณ
        if password != pw_db:
            return False, "รหัสผ่านไม่ถูกต้อง"

        # ผ่าน
        return True, f"เข้าสู่ระบบสำเร็จ ✅ | {role_db}"

    except Exception as e:
        return False, f"เกิดข้อผิดพลาดในการตรวจสอบ: {e}"

# ====================== สมัครสมาชิก (register) ======================
import time

def register_user(fullname, username, password, confirm_password, email, role="user"):
    # ตรวจสอบข้อมูลฝั่ง logic ก่อนแตะ DB (เร็ว ไม่ล็อก)
    if password != confirm_password:
        return False, "Password และ Confirm Password ไม่ตรงกัน"
    if not fullname or not username or not password or not email:
        return False, "กรุณากรอกข้อมูลให้ครบทุกช่อง"
    if len(password) < 8:
        return False, "รหัสผ่านต้องมีอย่างน้อย 8 ตัวอักษร"

    # เข้ารหัสรหัสผ่านก่อนบันทึก
    pw = password

    try:
        conn = get_connection()
        cur = conn.cursor()

        # สั่ง insert
        cur.execute(
            """
            INSERT INTO users (fullname, username, password, email, role)
            VALUES (?, ?, ?, ?, ?)
            """,
            (fullname, username, pw, email, role)
        )

        conn.commit()
        conn.close()
        return True, "สมัครสมาชิกสำเร็จ"

    except sqlite3.IntegrityError:
        # username ซ้ำ
        try:
            conn.close()
        except:
            pass
        return False, "Username นี้ถูกใช้แล้ว"

    except sqlite3.OperationalError as e:
        # ถ้า DB โดนล็อกอยู่จาก process อื่นจริง ๆ
        if "locked" in str(e).lower():
            try:
                conn.close()
            except:
                pass
            return False, "ฐานข้อมูลกำลังถูกใช้งานอยู่ (database is locked)\nปิดหน้าสมัครที่ซ้ำ/DB Browser ก่อนแล้วลองใหม่"
        else:
            try:
                conn.close()
            except:
                pass
            return False, f"เกิดข้อผิดพลาดในระบบ (OperationalError): {e}"

    except Exception as e:
        try:
            conn.close()
        except:
            pass
        return False, f"เกิดข้อผิดพลาดในระบบ: {e}"

# ====================== OTP Email ======================
import random
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# ----- เก็บสถานะผู้ใช้ที่ยังไม่ยืนยัน OTP -----
# key = email, value = dict(fullname, username, pw_hashed, role, otp)
PENDING_USERS = {}

SMTP_SERVER   = "smtp.gmail.com"
SMTP_PORT     = 587
SMTP_SENDER   = "Tintintinnapop2548@gmail.com"
SMTP_PASSWORD = "efgn baxj ybjx dcbr"

# ----- สร้างเลข OTP ความยาว 6 หลัก เป็น string -----
def generate_otp(length: int = 6) -> str:
    return "".join(random.choice("0123456789") for _ in range(length))

def send_otp_email(to_email: str, otp_code: str) -> tuple[bool, str]:

    subject = "CARD PLAYER PREMIER | OTP ยืนยันการสมัครสมาชิก"

    body = f"""
╔═══════════════════════╗
║  CARD PLAYER PREMIER  ║
╚═══════════════════════╝

สวัสดีค่ะ/ครับ 👋

นี่คือรหัสยืนยัน (OTP) สำหรับเปิดใช้งานบัญชีของคุณ:

    ▸ OTP ของคุณ: {otp_code}

กรุณากรอกโค้ดนี้ในหน้า Verify ภายใน 5 นาที
เพื่อยืนยันอีเมลและเปิดใช้งานบัญชีของคุณ

ข้อควรระวัง:
- ห้ามส่งต่อรหัสนี้ให้ใครทั้งสิ้น
- ทีมงานจะไม่มีวันถามหาหรือขอรหัส OTP จากคุณ

ขอบคุณที่สมัครสมาชิกกับ CARD PLAYER PREMIER ♥
เราดีใจที่คุณเข้าร่วมเป็นสมาชิกกับเรา

----------------------------------------
CARD PLAYER PREMIER
บริการลูกค้า: tintintinnapop2548@gmail.com
© CARD PLAYER PREMIER | Deverlop By TINTIN
"""

    # สร้างอีเมลแบบ multipart/alternative รองรับ UTF-8
    msg = MIMEMultipart("alternative")
    msg["From"] = SMTP_SENDER
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_charset("utf-8")

    text_part = MIMEText(body, "plain", "utf-8")
    text_part.replace_header("Content-Transfer-Encoding", "base64")
    msg.attach(text_part)

    try:
        print("[DEBUG] connecting SMTP server...")

        server = smtplib.SMTP(
            SMTP_SERVER,
            SMTP_PORT,
            local_hostname="localhost"  # บังคับไม่ใช้ชื่อเครื่องภาษาไทย
        )

        server.starttls()
        print("[DEBUG] logging in as", SMTP_SENDER)
        server.login(SMTP_SENDER, SMTP_PASSWORD)

        print("[DEBUG] sending mail to", to_email)
        server.sendmail(SMTP_SENDER, to_email, msg.as_bytes())

        server.quit()
        print("[DEBUG] mail sent OK")
        return True, "OTP sent"

    except Exception as e:
        print("[ERROR] send_otp_email failed:", repr(e))
        return False, f"ส่งอีเมลล้มเหลว: {e}"
    
def stage_registration(fullname, username, password, confirm_password, email, role="user"):

    # ----- reuse logic เดิมบางส่วน -----
    if password != confirm_password:
        return False, "Password และ Confirm Password ไม่ตรงกัน"
    if not fullname or not username or not password or not email:
        return False, "กรุณากรอกข้อมูลให้ครบทุกช่อง"
    if len(password) < 8:
        return False, "รหัสผ่านต้องมีอย่างน้อย 8 ตัวอักษร"

    # ----- ตรวจ username ซ้ำก่อน (กันเคส OTP ผ่านแต่ insert ไม่ได้) -----
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT id FROM users WHERE username = ?", (username,))
        row = cur.fetchone()
        conn.close()
        if row:
            return False, "Username นี้ถูกใช้แล้ว"
    except Exception as e:
        return False, f"ตรวจสอบชื่อผู้ใช้ล้มเหลว: {e}"

    pw = password

    # ----- สร้าง OTP -----
    otp_code = generate_otp()

    # ----- ส่งอีเมล -----
    ok_mail, mail_msg = send_otp_email(email, otp_code)
    if not ok_mail:
        return False, mail_msg

    # ----- เก็บข้อมูลไว้ในหน่วยความจำ -----
    PENDING_USERS[email] = {
        "fullname": fullname,
        "username": username,
        "pw_hashed": pw,
        "role": role,
        "otp": otp_code,
    }

    return True, "ส่ง OTP ไปที่อีเมลแล้ว"

def confirm_registration(email: str, otp_input: str):

    if email not in PENDING_USERS:
        return False, "ไม่พบคำขอลงทะเบียนของอีเมลนี้ หรืออาจหมดอายุ"

    pending = PENDING_USERS[email]
    real_otp = pending["otp"]

    if otp_input.strip() != real_otp:
        return False, "OTP ไม่ถูกต้อง"

    # OTP ถูกต้อง → insert DB
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO users (fullname, username, password, email, role)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                pending["fullname"],
                pending["username"],
                pending["pw_hashed"],
                email,
                pending["role"],
            )
        )
        conn.commit()
        conn.close()

        # เคลียร์ state
        del PENDING_USERS[email]

        return True, "สมัครสมาชิกสำเร็จ"
    except sqlite3.IntegrityError:
        # username/email ดันซ้ำ (race cond)
        try:
            conn.close()
        except:
            pass
        return False, "ไม่สามารถสมัครได้: username หรือ email ถูกใช้แล้ว"
    except Exception as e:
        try:
            conn.close()
        except:
            pass
        return False, f"เกิดข้อผิดพลาดระหว่างบันทึกข้อมูลจริง: {e}"

# ====================== ลืมรหัสผ่าน ======================

# ----- รับ username หรือ email คืน -----
def get_user_by_username_or_email(identifier: str):

    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT id, username, email, fullname, role FROM users WHERE username = ? OR email = ?",
            (identifier, identifier)
        )
        row = cur.fetchone()
        conn.close()

        if not row:
            return None

        return {
            "id": row[0],
            "username": row[1],
            "email": row[2],
            "fullname": row[3],
            "role": row[4],
        }
    except Exception as e:
        print("get_user_by_username_or_email ERROR:", e)
        return None

def update_profile_fields(username: str, phone: str | None = None, address: str | None = None, avatar_path: str | None = None):
    """อัปเดตเบอร์/ที่อยู่/พาธรูป สำหรับผู้ใช้ 1 คน (ระบุเฉพาะฟิลด์ที่อยากอัปเดต)"""
    if not username:
        return False, "username ว่าง"

    sets, params = [], []
    if phone is not None:
        sets.append("phone = ?"); params.append(phone)
    if address is not None:
        sets.append("address = ?"); params.append(address)
    if avatar_path is not None:
        sets.append("avatar_path = ?"); params.append(avatar_path)

    if not sets:
        return False, "ไม่มีฟิลด์ให้อัปเดต"

    params.append(username)

    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(f"UPDATE users SET {', '.join(sets)} WHERE username = ?", params)
        conn.commit()
        conn.close()
        return True, "อัปเดตโปรไฟล์สำเร็จ"
    except Exception as e:
        try: conn.close()
        except: pass
        return False, f"อัปเดตโปรไฟล์ล้มเหลว: {e}"


# ----- อัปเดตรหัสผ่านของ user_id -----
def update_user_password(user_id: int, new_password: str):

    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "UPDATE users SET password = ? WHERE id = ?",
            (new_password, user_id)
        )
        conn.commit()
        conn.close()
        return True, "อัปเดตรหัสผ่านสำเร็จ"
    except Exception as e:
        try: conn.close()
        except: pass
        return False, f"อัปเดตรหัสผ่านล้มเหลว: {e}"

# ----- ดึง role ของ username -----
def get_role_after_login(username: str):
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT role FROM users WHERE username = ?",
            (username,)
        )
        row = cur.fetchone()
        conn.close()
        if not row:
            return None
        return row[0]
    except Exception as e:
        print("get_role_after_login ERROR:", e)
        return None

# ----- ดึงข้อมูลโปรไฟล์ทั้งหมดของผู้ใช้ 1 คน -----
def get_user_profile(username: str):
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT fullname, username, email, role, phone, address, avatar_path FROM users WHERE username = ?",
            (username,)
        )
        row = cur.fetchone()
        conn.close()
        if not row:
            return None
        return {
            "fullname":   row[0],
            "username":   row[1],
            "email":      row[2],
            "role":       row[3],
            "phone":      row[4],
            "address":    row[5],
            "avatar_path":row[6],
        }
    except Exception as e:
        print("get_user_profile ERROR:", e)
        return None

def ensure_admin_account():
    try:
        conn = get_connection()
        cur = conn.cursor()

        # มี admin อยู่แล้วไหม
        cur.execute(
            "SELECT id FROM users WHERE role = 'admin' LIMIT 1"
        )
        row = cur.fetchone()

        if row:
            # มี admin แล้ว -> ไม่ต้องทำอะไร
            conn.close()
            return True, "admin account already exists"

        # ยังไม่มี admin -> สร้างใหม่
        default_fullname = "SYSTEM ADMIN"
        default_username = "admincpp"
        default_password = "Admincpp1719"
        default_email    = "Tintintinnapop2548@gmail.com"
        default_role     = "admin"

        cur.execute(
            """
            INSERT INTO users (fullname, username, password, email, role)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                default_fullname,
                default_username,
                default_password,
                default_email,
                default_role
            )
        )
        conn.commit()
        conn.close()
        return True, "admin account created"

    except Exception as e:
        try:
            conn.close()
        except:
            pass
        return False, f"cannot create admin: {e}"

# ====================== PRODUCT HELPERS / QUERIES ======================

def _now_update(conn, product_id: int):
    cur = conn.cursor()
    cur.execute("UPDATE products SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", (product_id,))
    conn.commit()

def add_product(name: str, category: str, price: float, stock: int,
                cover_image: str | None, extra_images: list[str] | None,
                description: str | None = None):
    """คืน (True, product_id) หรือ (False, error_message)"""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO products (name, category, price, stock, cover_image, description)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (name, category, price, stock, cover_image, description))
        pid = cur.lastrowid

        # รูปเพิ่มเติม
        extras = extra_images or []
        for i, p in enumerate(extras):
            cur.execute("""
                INSERT INTO product_images (product_id, image_path, sort_order)
                VALUES (?, ?, ?)
            """, (pid, p, i))

        conn.commit()
        conn.close()
        return True, pid
    except Exception as e:
        try: conn.close()
        except: pass
        return False, f"{e}"

def set_promotion(product_id: int, promo_price: float | None, active: bool):
    try:
        conn = get_connection()
        cur = conn.cursor()
        if promo_price is None:
            cur.execute("""
                UPDATE products
                SET promo_price = NULL, promo_active = 0, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (product_id,))
        else:
            cur.execute("""
                UPDATE products
                SET promo_price = ?, promo_active = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (promo_price, 1 if active else 0, product_id))
        conn.commit()
        conn.close()
        return True, "OK"
    except Exception as e:
        try: conn.close()
        except: pass
        return False, f"{e}"

def list_products(category: str | None = None, order_by: str = "name ASC", limit: int | None = None):
    sql = """
        SELECT id, name, category, price, promo_price, promo_active, stock, cover_image
        FROM products
    """
    params = []
    if category:
        sql += " WHERE category = ?"
        params.append(category)
    sql += f" ORDER BY {order_by}"
    if limit:
        sql += " LIMIT ?"
        params.append(limit)
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()
        conn.close()

        res = []
        for r in rows:
            price = float(r[3])
            promo_price = r[4] if r[4] is not None else None
            active = bool(r[5])
            eff = float(promo_price) if (active and promo_price is not None) else price
            cover = r[7]
            res.append({
                "id": r[0], "name": r[1], "category": r[2],
                "price": price,
                "promo_price": promo_price,
                "promo_active": active,
                "stock": r[6],
                "cover_image": cover,
                "image_path": cover,          # alias เพื่อให้ UI เดิมใช้ได้
                "effective_price": eff,       # >>> ใช้ราคานี้ในการแสดงผล/คิดเงิน
            })
        return res
    except Exception:
        try: conn.close()
        except: pass
        return []

def list_categories():
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT category FROM products ORDER BY category COLLATE NOCASE ASC")
        cats = [r[0] for r in cur.fetchall()]
        conn.close()
        return cats
    except Exception:
        try: conn.close()
        except: pass
        return []

def update_stock(product_id: int, delta: int):
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            UPDATE products
            SET stock = MAX(0, stock + ?), updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (delta, product_id))
        conn.commit()
        conn.close()
        return True
    except Exception:
        try: conn.close()
        except: pass
        return False

def set_product_stock(product_id: int, new_stock: int):
    """
    ตั้งค่าสต็อกเป็นค่าใหม่ (absolute) — ใช้กับ UI ที่ต้องการตัวเลขตรงๆ
    คืน (True, "OK") หรือ (False, "error message")
    """
    try:
        new_stock = max(0, int(new_stock))
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            UPDATE products
            SET stock = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (new_stock, product_id))
        conn.commit()
        conn.close()
        return True, "OK"
    except Exception as e:
        try: conn.close()
        except: pass
        return False, f"{e}"


def get_product_images(product_id: int):
    """คืน list[str] ของพาธภาพเพิ่มเติม (เรียงตาม sort_order ASC)"""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT image_path FROM product_images
            WHERE product_id = ?
            ORDER BY sort_order ASC, id ASC
        """, (product_id,))
        rows = cur.fetchall()
        conn.close()
        return [r[0] for r in rows]
    except Exception:
        try: conn.close()
        except: pass
        return []


def update_product_fields(product_id: int, name=None, price=None, category=None,
                          description=None, cover_image=None, extra_images=None):
    """
    อัปเดตเฉพาะฟิลด์ที่ส่งมา (ปล่อย None คือไม่แก้)
    - cover_image: ตั้งค่าไฟล์ภาพปก
    - extra_images: list[str] = แทนที่รูปเพิ่มเติมทั้งหมด (ลบเก่าแล้วใส่ใหม่)
    คืน (True, "OK") หรือ (False, "error message")
    """
    sets, params = [], []

    if name is not None:        sets.append("name = ?");        params.append(str(name))
    if category is not None:    sets.append("category = ?");    params.append(str(category))
    if price is not None:
        try:
            price = float(price)
        except:
            return False, "ราคาสินค้าต้องเป็นตัวเลข"
        sets.append("price = ?"); params.append(price)
    if description is not None: sets.append("description = ?"); params.append(str(description))
    if cover_image is not None: sets.append("cover_image = ?"); params.append(str(cover_image))

    if not sets and extra_images is None:
        return False, "ไม่มีฟิลด์ให้อัปเดต"

    try:
        conn = get_connection()
        cur = conn.cursor()

        if sets:
            sets.append("updated_at = CURRENT_TIMESTAMP")
            sql = f"UPDATE products SET {', '.join(sets)} WHERE id = ?"
            params.append(product_id)
            cur.execute(sql, tuple(params))

        if extra_images is not None:
            # เคลียร์ของเก่า แล้วแทนที่ใหม่ตามลำดับ
            cur.execute("DELETE FROM product_images WHERE product_id = ?", (product_id,))
            for i, path in enumerate(extra_images):
                cur.execute("""
                    INSERT INTO product_images (product_id, image_path, sort_order)
                    VALUES (?, ?, ?)
                """, (product_id, str(path), int(i)))

        conn.commit()
        conn.close()
        return True, "OK"
    except Exception as e:
        try: conn.close()
        except: pass
        return False, f"{e}"


def delete_product(product_id: int):
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM products WHERE id = ?", (product_id,))
        conn.commit()
        conn.close()
        return True, "OK"
    except Exception as e:
        try: conn.close()
        except: pass
        return False, f"{e}"

def get_product(product_id: int):
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT id, name, category, price, promo_price, promo_active, stock, cover_image, description
            FROM products
            WHERE id=?
        """, (product_id,))
        r = cur.fetchone()
        conn.close()
        if not r:
            return None
        price = float(r[3])
        promo_price = r[4] if r[4] is not None else None
        active = bool(r[5])
        eff = float(promo_price) if (active and promo_price is not None) else price
        cover = r[7]
        desc  = r[8] if r[8] is not None else ""
        return {
            "id": r[0], "name": r[1], "category": r[2],
            "price": price,
            "promo_price": promo_price,
            "promo_active": active,
            "stock": r[6],
            "cover_image": cover,
            "image_path": cover,
            "effective_price": eff,
            "description": desc,   # ← เพิ่มคีย์นี้
        }
    except Exception:
        try: conn.close()
        except: pass
        return None

# ===============================[ ADD: promo wrappers ]===============================
def set_product_promo(product_id: int, promo_price: float):
    """ตั้งราคาโปรและเปิดใช้งานโปร (wrapper ให้โค้ดฝั่ง UI เรียกง่าย)"""
    return set_promotion(product_id, promo_price, True)

def clear_product_promo(product_id: int):
    """ลบราคาโปรและปิดโปร"""
    return set_promotion(product_id, None, False)
# =====================================================================================

# [ADD] CART BACKEND FUNCS

def _get_conn_cursor():
    conn = get_connection()
    return conn, conn.cursor()

def add_to_cart(username: str, product_id: int, qty: int = 1):
    """เพิ่มสินค้าลงตะกร้า: กด 1 ครั้ง = เพิ่ม 1 ชิ้น (ป้องกันเด้งเป็น 2/6/10)"""
    if not username:
        return False, "กรุณาเข้าสู่ระบบก่อนใช้งานตะกร้า"
    try:
        qty = max(1, int(qty))
    except:
        qty = 1

    conn, cur = _get_conn_cursor()
    try:
        # ดูสต็อกจริงก่อน
        cur.execute("SELECT stock FROM products WHERE id = ?", (product_id,))
        row = cur.fetchone()
        if not row:
            conn.close(); return False, "ไม่พบสินค้า"
        stock = max(0, int(row[0]))
        if stock <= 0:
            conn.close(); return False, "สินค้าหมด"

        # UPSERT + บีบเพดานไม่เกินสต็อก
        cur.execute("""
            INSERT INTO cart (username, product_id, qty)
            VALUES (?, ?, ?)
            ON CONFLICT(username, product_id) DO UPDATE SET
                qty = MIN(cart.qty + excluded.qty, ?),
                updated_at = CURRENT_TIMESTAMP
        """, (username, product_id, qty, stock))
        conn.commit()
        conn.close()
        return True, "หยิบใส่ตะกร้าแล้ว"
    except Exception as e:
        try: conn.close()
        except: pass
        return False, f"เพิ่มลงตะกร้าไม่สำเร็จ: {e}"

def set_cart_qty(username: str, product_id: int, qty: int):
    """ปรับจำนวนรายการในตะกร้า — ถ้า <=0 จะลบรายการนั้น"""
    if not username:
        return False, "ยังไม่ได้เข้าสู่ระบบ"
    conn, cur = _get_conn_cursor()
    try:
        if int(qty) <= 0:
            cur.execute("DELETE FROM cart WHERE username=? AND product_id=?", (username, product_id))
        else:
            # บีบไม่เกิน stock
            cur.execute("SELECT stock FROM products WHERE id=?", (product_id,))
            row = cur.fetchone()
            if not row:
                conn.close(); return False, "ไม่พบสินค้า"
            stock = max(0, int(row[0]))
            new_qty = min(int(qty), stock)
            cur.execute("""
                UPDATE cart
                SET qty = ?, updated_at = CURRENT_TIMESTAMP
                WHERE username=? AND product_id=?
            """, (new_qty, username, product_id))
        conn.commit(); conn.close()
        return True, "อัปเดตจำนวนแล้ว"
    except Exception as e:
        try: conn.close()
        except: pass
        return False, f"อัปเดตจำนวนไม่สำเร็จ: {e}"

def remove_from_cart(username: str, product_id: int):
    if not username:
        return False, "ยังไม่ได้เข้าสู่ระบบ"
    conn, cur = _get_conn_cursor()
    try:
        cur.execute("DELETE FROM cart WHERE username=? AND product_id=?", (username, product_id))
        conn.commit(); conn.close()
        return True, "ลบรายการแล้ว"
    except Exception as e:
        try: conn.close()
        except: pass
        return False, f"ลบไม่สำเร็จ: {e}"

def clear_cart(username: str):
    if not username:
        return False, "ยังไม่ได้เข้าสู่ระบบ"
    conn, cur = _get_conn_cursor()
    try:
        cur.execute("DELETE FROM cart WHERE username=?", (username,))
        conn.commit(); conn.close()
        return True, "เคลียร์ตะกร้าแล้ว"
    except Exception as e:
        try: conn.close()
        except: pass
        return False, f"เคลียร์ไม่สำเร็จ: {e}"

def get_cart(username: str):
    """คืนค่ารายการตะกร้า พร้อมข้อมูลราคาโปรและ alias คีย์สำหรับ UI หลายแบบ"""
    if not username:
        return []
    conn, cur = _get_conn_cursor()
    try:
        cur.execute("""
            SELECT
                c.product_id, c.qty,
                p.name, p.price, p.promo_price, p.promo_active, p.cover_image, p.stock
            FROM cart c
            JOIN products p ON p.id = c.product_id
            WHERE c.username=?
            ORDER BY p.name ASC
        """, (username,))
        rows = cur.fetchall()
        conn.close()
        items = []
        for (pid, qty, name, price, promo_price, promo_active, cover, stock) in rows:
            base = float(price)
            promo = float(promo_price) if promo_price is not None else None
            active = bool(promo_active)
            eff = promo if (active and promo is not None) else base
            item = {
                "product_id": pid,
                "qty": int(qty),
                "name": name,
                "price": base,                 # ราคาเต็ม
                "promo_price": promo,          # ราคาโปร (หรือ None)
                "promo_active": active,        # เปิดโปร?
                "effective_price": eff,        # ราคาใช้จริง
                "unit_price": eff,             # คีย์เดิม (backward compatible)
                "stock": int(stock or 0),
                "cover_image": cover,
                "image_path": cover,           # alias ให้ UI ที่ใช้ image_path
            }
            items.append(item)
        return items
    except Exception:
        try: conn.close()
        except: pass
        return []

# ===============================[ ADD: cart qty helpers ]===============================
def _get_product_stock(product_id: int) -> int:
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT stock FROM products WHERE id=?", (product_id,))
        r = cur.fetchone()
        conn.close()
        return int(r[0]) if r else 0
    except Exception:
        try: conn.close()
        except: pass
        return 0

def _get_cart_qty(username: str, product_id: int) -> int:
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT qty FROM cart WHERE username=? AND product_id=?", (username, product_id))
        r = cur.fetchone()
        conn.close()
        return int(r[0]) if r else 0
    except Exception:
        try: conn.close()
        except: pass
        return 0

def add_to_cart_qty(username: str, product_id: int, add_qty: int = 1):
    """
    เพิ่มสินค้าลงตะกร้าแล้ว 'คืน (new_qty, stock)' เพื่ออัปเดต UI ได้ทันที
    ใช้ logic ของ add_to_cart เดิม แล้วอ่านค่าจริงกลับมา
    """
    ok, _ = add_to_cart(username, product_id, add_qty)
    stock = _get_product_stock(product_id)
    qty = _get_cart_qty(username, product_id)
    # clamp เผื่อกรณีพิเศษ
    qty = min(qty, stock)
    return qty, stock

def update_cart_qty(username: str, product_id: int, new_qty: int):
    """
    ตั้งจำนวนเป็นค่าใหม่แล้ว 'คืน (new_qty, stock)'
    (ชื่อเดียวกับที่ UI เดิมของผมเรียก)
    """
    ok, _ = set_cart_qty(username, product_id, new_qty)
    stock = _get_product_stock(product_id)
    qty = _get_cart_qty(username, product_id)
    qty = min(qty, stock)
    return qty, stock

def get_cart_totals(username: str):
    items = get_cart(username)
    total_qty = sum(i["qty"] for i in items)
    total_price = sum(i["qty"] * i["unit_price"] for i in items)
    return total_qty, total_price



# เรียกใช้โดยไฟล์อื่นก่อนเริ่มโปรแกรม
def setup_database():
    init_db()
    ok_admin, admin_msg = ensure_admin_account()
    print("[SETUP]", admin_msg)

if __name__ == "__main__":
    setup_database()
    print("DB READY at:", DB_PATH)