# MainMenu.py
#importing requred module 
import os , sys, subprocess , webbrowser
import tkinter as tk
import customtkinter as ctk
from PIL import Image, ImageDraw , ImageTk , ImageFont
from tkinter import filedialog
import re
import base64
from io import BytesIO
import requests
import json
from urllib.parse import urlparse


# =====================[ cardplayer ]=====================
import importlib.util

scratch_cart = {}

BASE_DIR = os.path.dirname(__file__)
CARDPLAYER_PATH = os.path.join(BASE_DIR, "cardplayer.py")

PRODUCTS_DIR = os.path.join(BASE_DIR, "products")
os.makedirs(PRODUCTS_DIR, exist_ok=True)

if not os.path.exists(CARDPLAYER_PATH):
    raise FileNotFoundError(f"ไม่พบไฟล์ cardplayer.py ที่ {CARDPLAYER_PATH}")

_spec = importlib.util.spec_from_file_location("cardplayer_local", CARDPLAYER_PATH)
cardplayer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cardplayer)

try:
    cardplayer.init_db()
except Exception as e:
    print("[INIT DB ERROR]", e)

# ---- Shim: update_profile_fields (กันกรณีใน cardplayer.py ยังไม่มี) ----
if not hasattr(cardplayer, "update_profile_fields"):
    print("[PATCH] add shim cardplayer.update_profile_fields()")

    def _compat_update_profile_fields(username: str, phone=None, address=None, avatar_path=None):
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
            conn = cardplayer.get_connection()
            cur = conn.cursor()
            cur.execute(f"UPDATE users SET {', '.join(sets)} WHERE username = ?", params)
            conn.commit()
            conn.close()
            return True, "อัปเดตโปรไฟล์สำเร็จ (shim)"
        except Exception as e:
            try: conn.close()
            except: pass
            return False, f"อัปเดตโปรไฟล์ล้มเหลว (shim): {e}"

    cardplayer.update_profile_fields = _compat_update_profile_fields

# [ADD] --- Shim: user_addresses table + helpers (ถ้าใน cardplayer.py ยังไม่มี) ---
if not hasattr(cardplayer, "get_user_address") or not hasattr(cardplayer, "upsert_user_address"):
    print("[PATCH] add shim user_addresses (get_user_address / upsert_user_address)")
    import sqlite3, datetime

    def _get_conn():
        # ใช้ของ cardplayer ถ้ามี
        if hasattr(cardplayer, "get_connection") and callable(cardplayer.get_connection):
            return cardplayer.get_connection()
        # fallback: ต่อ db ตรง
        dbp = os.path.join(BASE_DIR, "cardplayer.db")
        return sqlite3.connect(dbp)

    def _ensure_user_addresses():
        conn = _get_conn(); cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS user_addresses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                full_name TEXT,
                phone TEXT,
                address TEXT,
                subdistrict TEXT,
                district TEXT,
                province TEXT,
                postcode TEXT,
                updated_at TEXT
            )
        """)
        conn.commit(); conn.close()

    def _get_user_address_impl(username: str):
        if not username: return None
        _ensure_user_addresses()
        conn = _get_conn(); cur = conn.cursor()
        cur.execute("SELECT full_name, phone, address, subdistrict, district, province, postcode FROM user_addresses WHERE username=?", (username,))
        row = cur.fetchone()
        conn.close()
        if not row: return None
        return {
            "full_name":  row[0] or "",
            "phone":      row[1] or "",
            "address":    row[2] or "",
            "subdistrict":row[3] or "",
            "district":   row[4] or "",
            "province":   row[5] or "",
            "postcode":   row[6] or "",
        }

    def _upsert_user_address_impl(username: str, **fields):
        if not username: return (False, "no username")
        _ensure_user_addresses()
        now = datetime.datetime.now().isoformat(timespec="seconds")
        allow = ("full_name","phone","address","subdistrict","district","province","postcode")
        payload = {k: (fields.get(k) or "").strip() for k in allow}
        conn = _get_conn(); cur = conn.cursor()
        cur.execute("SELECT 1 FROM user_addresses WHERE username=?", (username,))
        exists = cur.fetchone() is not None
        if exists:
            cur.execute("""
                UPDATE user_addresses SET
                  full_name=? , phone=?, address=?, subdistrict=?, district=?, province=?, postcode=?, updated_at=?
                WHERE username=?
            """, (payload["full_name"], payload["phone"], payload["address"], payload["subdistrict"],
                  payload["district"], payload["province"], payload["postcode"], now, username))
        else:
            cur.execute("""
                INSERT INTO user_addresses (username, full_name, phone, address, subdistrict, district, province, postcode, updated_at)
                VALUES (?,?,?,?,?,?,?,?,?)
            """, (username, payload["full_name"], payload["phone"], payload["address"], payload["subdistrict"],
                  payload["district"], payload["province"], payload["postcode"], now))
        conn.commit(); conn.close()
        return (True, "saved")

    cardplayer.get_user_address   = _get_user_address_impl
    cardplayer.upsert_user_address= _upsert_user_address_impl

# [ADD] --- Shim: contact_messages table + helpers (ถ้าใน cardplayer.py ยังไม่มี) ---
if not hasattr(cardplayer, "insert_contact_message") or not hasattr(cardplayer, "list_contact_messages"):
    print("[PATCH] add shim contact_messages (insert_contact_message / list_contact_messages)")
    import sqlite3, datetime

    def _cm_conn():
        # ใช้ connection เดียวกับ cardplayer ถ้ามี
        if hasattr(cardplayer, "get_connection") and callable(cardplayer.get_connection):
            return cardplayer.get_connection()
        dbp = os.path.join(BASE_DIR, "cardplayer.db")
        return sqlite3.connect(dbp)

    def _ensure_contact_table():
        conn = _cm_conn(); cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS contact_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username  TEXT NOT NULL,
                name      TEXT,
                phone     TEXT,
                email     TEXT,
                subject   TEXT,
                message   TEXT,
                created_at TEXT
            )
        """)
        conn.commit(); conn.close()

    def _insert_contact_message(username, name, phone, email, subject, message):
        _ensure_contact_table()
        now = datetime.datetime.now().isoformat(timespec="seconds")
        conn = _cm_conn(); cur = conn.cursor()
        cur.execute("""
            INSERT INTO contact_messages (username, name, phone, email, subject, message, created_at)
            VALUES (?,?,?,?,?,?,?)
        """, (username, name, phone, email, subject, message, now))
        conn.commit(); conn.close()
        return True

    def _list_contact_messages():
        _ensure_contact_table()
        conn = _cm_conn(); cur = conn.cursor()
        cur.execute("""
            SELECT id, username, name, phone, email, subject, message, created_at
            FROM contact_messages
            ORDER BY created_at DESC
        """)
        rows = cur.fetchall()
        conn.close()
        out = []
        for r in rows:
            out.append({
                "id":        r[0],
                "username":  r[1] or "",
                "name":      r[2] or "",
                "phone":     r[3] or "",
                "email":     r[4] or "",
                "subject":   r[5] or "",
                "message":   r[6] or "",
                "created_at":r[7] or "",
            })
        return out

    cardplayer.insert_contact_message = _insert_contact_message
    cardplayer.list_contact_messages  = _list_contact_messages


# [ADD] ================== SHIM: Orders / Order Items / Stock Consume ==================
if not all(hasattr(cardplayer, fn) for fn in [
    "create_order_with_items", "list_user_orders", "list_all_orders", "update_order_status",
    "decrement_stock", "clear_cart_items"
]):
    print("[PATCH] add shim orders/order_items + stock consume")
    import sqlite3, json, datetime

    def _conn():
        if hasattr(cardplayer, "get_connection") and callable(cardplayer.get_connection):
            return cardplayer.get_connection()
        return sqlite3.connect(os.path.join(BASE_DIR, "cardplayer.db"))

    def _ensure_order_schema():
        con = _conn(); cur = con.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT,
                full_name TEXT,
                address_json TEXT,
                slip_path TEXT,
                subtotal REAL,
                vat REAL,
                total REAL,
                status TEXT,            -- 'รอการตรวจสอบ','กำลังจัดส่ง','จัดส่งสินค้า','จัดส่งสำเร็จ'
                created_at TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER,
                product_id INTEGER,
                name TEXT,
                unit_price REAL,
                qty INTEGER
            )
        """)
        con.commit(); con.close()
    _ensure_order_schema()

    def create_order_with_items(username: str, full_name: str, address_dict: dict,
                                items: list[dict], totals: dict, slip_path: str):
        _ensure_order_schema()
        con = _conn(); cur = con.cursor()
        now = datetime.datetime.now().isoformat(timespec="seconds")
        cur.execute("""
            INSERT INTO orders (username, full_name, address_json, slip_path, subtotal, vat, total, status, created_at)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, (username, full_name, json.dumps(address_dict, ensure_ascii=False),
              slip_path, float(totals.get("subtotal",0.0)), float(totals.get("vat",0.0)),
              float(totals.get("total",0.0)), "รอการตรวจสอบ", now))
        oid = cur.lastrowid
        for it in items:
            cur.execute("""
                INSERT INTO order_items (order_id, product_id, name, unit_price, qty)
                VALUES (?,?,?,?,?)
            """, (oid, int(it["product_id"]), it["name"], float(it["unit_price"]), int(it["qty"])))
        con.commit(); con.close()
        return oid

    def list_user_orders(username: str):
        _ensure_order_schema()
        con = _conn(); cur = con.cursor()
        cur.execute("SELECT id, username, full_name, address_json, slip_path, subtotal, vat, total, status, created_at FROM orders WHERE username=? ORDER BY id DESC", (username,))
        orders = []
        for (oid, un, fn, addrj, slip, sub, v, tot, st, ts) in cur.fetchall():
            cur.execute("SELECT product_id,name,unit_price,qty FROM order_items WHERE order_id=? ORDER BY id ASC", (oid,))
            items = [{"product_id":r[0], "name":r[1], "unit_price":r[2], "qty":r[3]} for r in cur.fetchall()]
            orders.append({
                "id": oid, "username": un, "full_name": fn,
                "address": json.loads(addrj) if addrj else {},
                "slip_path": slip, "subtotal": sub, "vat": v, "total": tot,
                "status": st, "created_at": ts, "items": items
            })
        con.close()
        return orders

    def list_all_orders():
        _ensure_order_schema()
        con = _conn(); cur = con.cursor()
        cur.execute("SELECT id, username, full_name, address_json, slip_path, subtotal, vat, total, status, created_at FROM orders ORDER BY id DESC")
        res = []
        for row in cur.fetchall():
            oid, un, fn, addrj, slip, sub, v, tot, st, ts = row
            cur.execute("SELECT product_id,name,unit_price,qty FROM order_items WHERE order_id=? ORDER BY id ASC", (oid,))
            items = [{"product_id":r[0], "name":r[1], "unit_price":r[2], "qty":r[3]} for r in cur.fetchall()]
            res.append({
                "id": oid, "username": un, "full_name": fn,
                "address": json.loads(addrj) if addrj else {},
                "slip_path": slip, "subtotal": sub, "vat": v, "total": tot,
                "status": st, "created_at": ts, "items": items
            })
        con.close()
        return res

    def update_order_status(order_id: int, new_status: str):
        _ensure_order_schema()
        con = _conn(); cur = con.cursor()
        cur.execute("UPDATE orders SET status=? WHERE id=?", (new_status, int(order_id)))
        con.commit(); con.close()
        return True

    def decrement_stock(product_id: int, qty: int):
        # ลด stock ในตาราง products ถ้ามี
        try:
            con = _conn(); cur = con.cursor()
            cur.execute("UPDATE products SET stock = MAX(stock - ?, 0) WHERE id=?", (int(qty), int(product_id)))
            con.commit(); con.close()
        except: pass

    def clear_cart_items(username: str, product_ids: list[int]):
        # ลบรายการเฉพาะ product_id เหล่านี้ออกจากตะกร้าผู้ใช้
        if hasattr(cardplayer, "remove_from_cart"):
            for pid in product_ids:
                try: cardplayer.remove_from_cart(username, int(pid))
                except: pass
        elif hasattr(cardplayer, "set_cart_qty"):
            for pid in product_ids:
                try: cardplayer.set_cart_qty(username, int(pid), 0)
                except: pass

    # ผูกเข้า cardplayer
    cardplayer.create_order_with_items = create_order_with_items
    cardplayer.list_user_orders        = list_user_orders
    cardplayer.list_all_orders         = list_all_orders
    cardplayer.update_order_status     = update_order_status
    cardplayer.decrement_stock         = decrement_stock
    cardplayer.clear_cart_items        = clear_cart_items

# =====================[ RECEIPT UTILS ]=====================
RECEIPT_DIR = os.path.join(BASE_DIR, "receipts")
os.makedirs(RECEIPT_DIR, exist_ok=True)

# บางโปรเจ็กต์เซ็ตชื่อสถานะไม่เหมือนกัน ให้ถือว่า "มีคำว่า สำเร็จ" = สำเร็จ
SUCCESS_ALIASES = {
    "จัดส่งสำเร็จ", "ส่งสินค้าสำเร็จ", "จัดส่งสินค้าเสร็จสิ้น", "ส่งสำเร็จ"
}
def is_delivery_success(status: str) -> bool:
    s = (status or "").strip().replace(" ", "")
    return ("สำเร็จ" in s) or (s in SUCCESS_ALIASES)

# (ถ้า cardplayer ยังไม่มี) ดึงออเดอร์+รายการ ด้วย id
if not hasattr(cardplayer, "get_order_with_items"):
    import sqlite3, json
    def _conn__():
        return cardplayer.get_connection() if hasattr(cardplayer, "get_connection") else sqlite3.connect(os.path.join(BASE_DIR, "cardplayer.db"))
    def get_order_with_items(order_id: int) -> dict | None:
        con = _conn__(); cur = con.cursor()
        cur.execute("SELECT id, username, full_name, address_json, slip_path, subtotal, vat, total, status, created_at FROM orders WHERE id=?",(int(order_id),))
        r = cur.fetchone()
        if not r:
            con.close(); return None
        cur.execute("SELECT product_id,name,unit_price,qty FROM order_items WHERE order_id=? ORDER BY id ASC",(int(order_id),))
        items = [{"product_id":x[0],"name":x[1],"unit_price":x[2],"qty":x[3]} for x in cur.fetchall()]
        con.close()
        return {
            "id": r[0], "username": r[1], "full_name": r[2],
            "address": json.loads(r[3]) if r[3] else {},
            "slip_path": r[4], "subtotal": r[5], "vat": r[6], "total": r[7],
            "status": r[8], "created_at": r[9], "items": items
        }
    cardplayer.get_order_with_items = get_order_with_items

def _money(v): 
    try: return f"{float(v):,.2f}"
    except: return str(v)

def _load_font(size=28):
    # พยายามใช้ฟอนต์ที่มี ถ้าไม่มีใช้ default
    try:
        return ImageFont.truetype("DB Adman X.ttf", size)
    except Exception:
        try:
            return ImageFont.truetype("arial.ttf", size)
        except Exception:
            return ImageFont.load_default()

def generate_receipt_pdf(order_id: int) -> str:
    """สร้างใบเสร็จ A4 (portrait) และคืน path ของ PDF"""
    order = cardplayer.get_order_with_items(int(order_id))
    if not order: 
        raise RuntimeError(f"ไม่พบออเดอร์ #{order_id}")

    # ไฟล์ปลายทาง
    out_pdf = os.path.join(RECEIPT_DIR, f"receipt_{order_id}.pdf")
    # ขนาด A4 ที่อ่านง่าย (พิกเซล) แล้วเซฟเป็น PDF
    W, H = 2480, 3508  # ~300 DPI
    from PIL import ImageDraw

    img = Image.new("RGB", (W, H), "white")
    draw = ImageDraw.Draw(img)

    # ส่วนหัว
    f_big   = _load_font(72)
    f_h1    = _load_font(52)
    f_h2    = _load_font(36)
    f_body  = _load_font(30)
    x, y = 140, 120

    # โลโก้
    logo_path = None
    for cand in ("LOGO.png","logo.png","ICONLOGO.ico"):
        p = os.path.join(BASE_DIR, cand)
        if os.path.exists(p): logo_path = p; break
    if logo_path:
        try:
            lg = Image.open(logo_path)
            lg = lg.convert("RGBA")
            # scale สูง ~180
            ratio = lg.width / max(1, lg.height)
            lh = 180; lw = int(lh*ratio)
            lg = lg.resize((lw, lh), Image.Resampling.LANCZOS)
            img.paste(lg, (x, y), lg)
        except Exception:
            pass

    # ชื่อร้าน/หัวกระดาษ
    shop_name = "Card Player Premier"
    shop_addr = "164/161 ถนนอดุลยาราม อำเภอเมืองขอนแก่น จังหวัดขอนแก่น 40000"
    shop_tel  = "โทร 092-575-5311   อีเมล tintintinnapop2548@gmail.com"

    draw.text((x, y+200), "ใบเสร็จรับเงิน", fill=(0,0,0), font=f_big)
    draw.text((x, y+320), shop_name,       fill=(0,0,0), font=f_h1)
    draw.text((x, y+400), shop_addr,       fill=(30,30,30), font=f_body)
    draw.text((x, y+460), shop_tel,        fill=(30,30,30), font=f_body)

    # ข้อมูลลูกค้า/ออเดอร์
    line_y = y + 560
    draw.line((x, line_y, W-x, line_y), fill=(200,200,200), width=3); line_y += 40

    created = order.get("created_at","")
    cust    = (order.get("full_name") or order.get("username") or "-")
    addr    = order.get("address") or {}
    cust_full = f"ชื่อลูกค้า: {cust}"
    cust_addr = f"ที่อยู่: {addr.get('address','')} {addr.get('subdistrict','')} {addr.get('district','')} {addr.get('province','')} {addr.get('postcode','')}".strip()
    draw.text((x, line_y), f"เลขที่ใบเสร็จ: #{order_id}", fill=(0,0,0), font=f_h2); line_y += 48
    draw.text((x, line_y), f"วันที่สั่งซื้อและเวลา: {created}", fill=(0,0,0), font=f_h2); line_y += 48
    draw.text((x, line_y), cust_full, fill=(0,0,0), font=f_h2); line_y += 48
    draw.text((x, line_y), cust_addr, fill=(0,0,0), font=f_body); line_y += 48

    line_y += 10
    draw.line((x, line_y, W-x, line_y), fill=(200,200,200), width=3); line_y += 40

    # หัวตารางสินค้า
    col_no, col_name, col_qty, col_price, col_amt = x, x+140, x+1320, x+1620, x+1960
    draw.text((col_no,   line_y), "ลำดับ",    fill=(0,0,0), font=f_h2)
    draw.text((col_name, line_y), "รายการ",   fill=(0,0,0), font=f_h2)
    draw.text((col_qty,  line_y), "จำนวน",    fill=(0,0,0), font=f_h2)
    draw.text((col_price,line_y), "ราคา/หน่วย",fill=(0,0,0), font=f_h2)
    draw.text((col_amt,  line_y), "จำนวนเงิน", fill=(0,0,0), font=f_h2)
    line_y += 46
    draw.line((x, line_y, W-x, line_y), fill=(150,150,150), width=2); line_y += 24

    # รายการสินค้า
    i = 1
    for it in (order.get("items") or []):
        name = str(it.get("name") or f"สินค้า #{it.get('product_id')}")
        qty  = int(it.get("qty") or 0)
        unit = float(it.get("unit_price") or 0.0)
        amt  = qty * unit
        draw.text((col_no,   line_y), f"{i}",            fill=(0,0,0), font=f_body)
        draw.text((col_name, line_y), name[:60],        fill=(0,0,0), font=f_body)
        draw.text((col_qty,  line_y), f"{qty}",         fill=(0,0,0), font=f_body)
        draw.text((col_price,line_y), _money(unit),     fill=(0,0,0), font=f_body)
        draw.text((col_amt,  line_y), _money(amt),      fill=(0,0,0), font=f_body)
        line_y += 42
        i += 1

    line_y += 10
    draw.line((x, line_y, W-x, line_y), fill=(150,150,150), width=2); line_y += 20

    # สรุปยอด
    subtotal = float(order.get("subtotal") or 0)
    vat      = float(order.get("vat") or 0)
    total    = float(order.get("total") or 0)
    right_x  = x + 1400
    draw.text((right_x, line_y),     f"ยอดรวมสินค้า: {_money(subtotal)} บาท", fill=(0,0,0), font=f_h2); line_y += 44
    draw.text((right_x, line_y),     f"VAT 7%: {_money(vat)} บาท",            fill=(0,0,0), font=f_h2); line_y += 44
    draw.text((right_x, line_y+6),   f"รวมสุทธิ: {_money(total)} บาท",       fill=(0,120,0), font=_load_font(48)); line_y += 70

    # เซ็นรับเงิน (ถ้าต้องการ)
    line_y += 60
    draw.text((W-900, line_y), "ผู้รับเงิน ....................................", fill=(0,0,0), font=f_body)

    # เซฟเป็น PDF
    img.save(out_pdf, "PDF", resolution=300.0)
    return out_pdf

def open_receipt_for(order_id: int):
    pdf = generate_receipt_pdf(int(order_id))
    try:
        if sys.platform.startswith("win"):
            os.startfile(pdf)  # type: ignore
        else:
            webbrowser.open(f"file://{pdf}")
    except Exception:
        webbrowser.open(f"file://{pdf}")


# [ADD] รวมงาน: สร้างออเดอร์ + ตัดสต็อก + เคลียร์ตะกร้า
def create_order_and_consume_cart(username: str, items: list[dict], totals: dict, slip_path: str):
    try:
        prof_name = ""
        try:
            addr = cardplayer.get_user_address(username) or {}
            prof_name = addr.get("full_name","") or (cardplayer.get_user_profile(username) or {}).get("full_name","")
        except: pass
        if not prof_name: prof_name = username

        # สร้างออเดอร์
        oid = cardplayer.create_order_with_items(
            username=username, full_name=prof_name, address_dict=(cardplayer.get_user_address(username) or {}),
            items=items, totals=totals, slip_path=slip_path
        )

        # ตัดสต็อก + ลบจากตะกร้า
        for it in items:
            try: cardplayer.decrement_stock(int(it["product_id"]), int(it["qty"]))
            except: pass
        try: cardplayer.clear_cart_items(username, [int(it["product_id"]) for it in items])
        except: pass

        # อัปเดต badge ตะกร้า
        try: _update_cart_badge(); position_cart_badge()
        except: pass

        return oid, "ok"
    except Exception as e:
        return None, str(e)

# =====================[ role และ username ]=====================
if len(sys.argv) > 1:
    CURRENT_ROLE = sys.argv[1].strip().lower()   # "admin" / "user"
else:
    CURRENT_ROLE = "guest"

if len(sys.argv) > 2:
    CURRENT_USERNAME = sys.argv[2].strip()
else:
    CURRENT_USERNAME = None  # แขกยังไม่ล็อกอิน

print("DEBUG CURRENT_ROLE =", CURRENT_ROLE)
print("DEBUG CURRENT_USERNAME =", CURRENT_USERNAME)
# =====================================================================

# ----- สถานะล็อกอิน -----
is_logged_in = CURRENT_USERNAME is not None and CURRENT_ROLE in ("admin", "user")

# ----- state สำหรับหน้า club -----
has_loaded_club = {"done": False}


ctk.set_appearance_mode("light") #เราสามารถ set light or dark ได้ 
ctk.set_default_color_theme("dark-blue") #สามารถกำหนด Themes : blue, dark-blue or green

app=ctk.CTk() #สร้าง window customtkinter 
app.geometry("1280x720")
app.title('CARD PLAYER PREMIER')
try:
    app.iconbitmap(os.path.join(BASE_DIR, "ICONLOGO.ico"))
except Exception as _e:
    print("[iconbitmap warning]", _e)

TYPING_FONT = ctk.CTkFont(family="DB Adman X", size=18)
def set_typing_font_only(root, font):
    for w in root.winfo_children():
        if isinstance(w, (ctk.CTkEntry, ctk.CTkTextbox)):
            try: w.configure(font=font)
            except: pass
        set_typing_font_only(w, font)


def FONT_ADUM(size=16, weight="normal"):
    return ctk.CTkFont(family="DB Adum", size=size, weight=weight)
# =====================[ฟังก์ชันเปิดหน้า SignIN_account.py ]=====================
def open_signin_window():
    script_path = os.path.join(os.path.dirname(__file__), "SignIN_account.py")
    subprocess.Popen([sys.executable, script_path])
    app.destroy()

# =====================[ออกจากระบบ SignIN_account.py ]=====================

def do_logout():
    # กลับไปหน้า SignIN_account อีกครั้ง
    open_signin_window()

# =====================[ ปุ่มสไลด์ด้านขวา ]=====================
def go_profile():
    show_profile()
    set_active_tab(None)

def go_order_history():
    show_order_history()
    set_active_tab(None)

def go_orders_admin():
    show_orders_admin()
    set_active_tab(None)

def go_manage_products():
    show_manage_products()
    set_active_tab(None)

def go_follow():
    show_follow()
    set_active_tab(None)

def go_sales_summary():
    show_sales_summary()
    set_active_tab(None)

# ----- Full และ Exit Screen -----
def toggle_fullscreen(event=None):
    app.attributes("-fullscreen", True)
    close_all_dropdowns()
    rebuild_right_box_order()

def exit_fullscreen(event=None):
    app.attributes("-fullscreen", False)
    close_all_dropdowns()
    rebuild_right_box_order()
app.bind("<F11>", toggle_fullscreen)
app.bind("<Escape>", exit_fullscreen)

def _on_app_configure(event):
    try:
        pop = profile_menu_win.get("w")
        wrap = profile_menu_win.get("wrap")
        anchor = profile_menu_win.get("anchor")
        if pop is not None and pop.winfo_exists() and anchor is not None and anchor.winfo_exists():
            reposition_profile_menu(pop, wrap, anchor)
    except Exception:
        pass

app.bind("<Configure>", _on_app_configure)


# ===== COPY/PASTE helpers (CTkEntry/CTkTextbox + ปุ่ม) =====
def _bind_input_copy_paste(widget):
    # คีย์ลัด
    widget.bind("<Control-c>", lambda e: (e.widget.event_generate("<<Copy>>"), "break"))
    widget.bind("<Control-x>", lambda e: (e.widget.event_generate("<<Cut>>"), "break"))
    widget.bind("<Control-v>", lambda e: (e.widget.event_generate("<<Paste>>"), "break"))
    # เลือกทั้งหมด
    def _select_all(e):
        w = e.widget
        # Entry-like
        try:
            w.select_range(0, "end")
            w.icursor("end")
            return "break"
        except Exception:
            pass
        # Text-like
        try:
            w.tag_add("sel", "1.0", "end-1c")
            return "break"
        except Exception:
            return

    widget.bind("<Control-a>", _select_all)

    # เมนูคลิกขวา
    def _popup(e):
        w = e.widget
        m = tk.Menu(w, tearoff=False)
        m.add_command(label="Cut",   command=lambda: w.event_generate("<<Cut>>"))
        m.add_command(label="Copy",  command=lambda: w.event_generate("<<Copy>>"))
        m.add_command(label="Paste", command=lambda: w.event_generate("<<Paste>>"))
        m.add_separator()
        # Select All ต้องรองรับทั้ง Entry/Text
        def _do_select_all():
            try:
                w.select_range(0, "end"); w.icursor("end")
            except Exception:
                try: w.tag_add("sel","1.0","end-1c")
                except: pass
        m.add_command(label="Select All", command=_do_select_all)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            try: m.grab_release()
            except: pass
    widget.bind("<Button-3>", _popup)

def make_inputs_copy_paste(container):
    """ผูกคีย์ลัด + เมนูคลิกขวาให้ทุก Entry/Textbox ใต้ container นี้ทั้งหมด"""
    try:
        import customtkinter as _ctk
    except Exception:
        _ctk = None

    for w in container.winfo_children():
        # ลงลึกไปเรื่อย ๆ
        make_inputs_copy_paste(w)
        # ผูกเฉพาะ input
        try:
            if _ctk and isinstance(w, (_ctk.CTkEntry, _ctk.CTkTextbox)):
                _bind_input_copy_paste(w)
            elif isinstance(w, (tk.Entry, tk.Text)):
                _bind_input_copy_paste(w)
        except Exception:
            pass

def make_button_copyable(btn):
    """ทำให้ CTkButton สามารถคัดลอก 'ข้อความบนปุ่ม' ได้ (Ctrl+C / คลิกขวา)"""
    def _copy_text():
        try:
            txt = str(btn.cget("text") or "")
        except Exception:
            txt = ""
        top = btn.winfo_toplevel()
        try:
            top.clipboard_clear()
            top.clipboard_append(txt)
        except Exception as e:
            print("[WARN] clipboard:", e)

    # Ctrl+C บนปุ่ม = คัดลอกข้อความปุ่ม
    btn.bind("<Control-c>", lambda e: (_copy_text(), "break"))

    # เมนูคลิกขวาเฉพาะปุ่ม
    def _popup_btn(e):
        m = tk.Menu(btn, tearoff=False)
        m.add_command(label="คัดลอกข้อความปุ่ม", command=_copy_text)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            try: m.grab_release()
            except: pass
    btn.bind("<Button-3>", _popup_btn)

def close_all_dropdowns():
    try: close_profile_menu()
    except Exception: pass
    try: close_cat_menu()
    except Exception: pass

# [ADD] ----- ปิดโปรแกรมแบบปลอดภัย (release grab ของทุก Toplevel ก่อน)
def safe_exit_app():
    try:
        close_all_dropdowns()
    except Exception:
        pass
    # ไล่ปิดทุก Toplevel ที่อาจมี grab_set
    try:
        for w in app.winfo_children():
            try:
                if isinstance(w, (tk.Toplevel, ctk.CTkToplevel)):
                    try: w.grab_release()
                    except: pass
                    try: w.destroy()
                    except: pass
            except:
                pass
    except:
        pass
    # ปิด root
    try: app.quit()
    except: pass
    try: app.destroy()
    except: pass
    # กันค้างจาก thread/งานพื้นหลัง
    os._exit(0)

# สั่งให้กดกากบาทบนหน้าต่างหลัก เรียก safe_exit_app
app.protocol("WM_DELETE_WINDOW", safe_exit_app)

# =====================[ เพจหลัก ]=====================
home_frame             = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
category_frame         = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
contact_frame          = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
club_frame             = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
profile_frame          = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
order_history_frame    = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
orders_admin_frame     = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
follow_frame           = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
manage_products_frame  = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
sales_summary_frame    = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
cart_frame = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)

# =====================[ ฟังก์ชันจัดการ การสลับหน้า ]=====================
current_page = {"name": "home"}

def hide_all_pages():
    for fr in (
        home_frame, category_frame, contact_frame, club_frame, profile_frame,
        order_history_frame, orders_admin_frame, manage_products_frame,follow_frame,sales_summary_frame,cart_frame
    ):
        fr.pack_forget()

def show_home():
    close_all_dropdowns()
    current_page["name"] = "home"
    hide_all_pages()
    home_frame.pack(fill="both", expand=True)
    set_active_tab("home")

def show_category():
    close_all_dropdowns()
    current_page["name"] = "cats"
    hide_all_pages()
    category_frame.pack(fill="both", expand=True)
    set_active_tab("cats")

def show_contact():
    close_all_dropdowns()
    current_page["name"] = "contact"
    hide_all_pages()
    contact_frame.pack(fill="both", expand=True)
    set_active_tab("contact")

# club page logic (โหลดเว็บ liverpool)
def show_club():
    close_all_dropdowns()
    current_page["name"] = "club"
    hide_all_pages()
    club_frame.pack(fill="both", expand=True)
    set_active_tab("club")
    if not has_loaded_club["done"]:
        app.after(500, embed_liverpool_into_frame)
        has_loaded_club["done"] = True

def show_profile():
    current_page["name"] = "profile"
    hide_all_pages()
    profile_frame.pack(fill="both", expand=True)
    set_active_tab("profile")
    try:
        load_profile_data()
    except Exception as e:
        print("load_profile_data() error:", e)

def show_order_history():
    current_page["name"] = "order_history"
    hide_all_pages()
    order_history_frame.pack(fill="both", expand=True)
    set_active_tab(None)
    rebuild_order_history()

def show_orders_admin():
    current_page["name"] = "orders_admin"
    hide_all_pages()
    orders_admin_frame.pack(fill="both", expand=True)
    set_active_tab(None)
    rebuild_orders_admin()

def show_manage_products():
    current_page["name"] = "manage_products"
    hide_all_pages()
    manage_products_frame.pack(fill="both", expand=True)
    set_active_tab(None)
    try:
        rebuild_stock_list()
    except Exception:
        pass 

def show_follow():
    close_profile_menu()
    current_page["name"] = "follow"
    hide_all_pages()
    follow_frame.pack(fill="both", expand=True)
    set_active_tab(None)
    try:
        rebuild_follow_page()
    except Exception as e:
        print("rebuild_follow_page() error:", e)

def show_sales_summary():
    close_profile_menu()
    current_page["name"] = "sales_summary"
    hide_all_pages()
    sales_summary_frame.pack(fill="both", expand=True)
    set_active_tab(None)

def show_cart():
    if not is_logged_in:
        fancy_alert("ต้องเข้าสู่ระบบ", "กรุณาเข้าสู่ระบบก่อนเปิดตะกร้า", "ปิด", color="#BC0003")
        return
    close_profile_menu()
    current_page["name"] = "cart"
    hide_all_pages()
    cart_frame.pack(fill="both", expand=True)
    set_active_tab(None)
    try:
        build_cart_page()
    except Exception as e:
        print("build_cart_page() error:", e)
        fancy_alert("ตะกร้า", "ไม่สามารถโหลดตะกร้าได้", "ปิด", color="#BC0003")

# =====================[ TOP TAB BAR ]=====================

TOP_HEIGHT = 80 #อันนี้แท็บ
TOPBAR_BG    = "#BC0003"    # สีหน้าเว็บ
TOPBAR_HOVER = "#e11d2a"
TOPBARCOLOR_TEXT  = "#ffffff"

TOPBAR_FONT  = ctk.CTkFont(family="DB Adman X", size=18, weight="bold")
INACTIVE_TEXT = "#FFFFFF"
RED_MAIN  = "#00FF40"
ACTIVE_BG = "#FFE100"

TOPBAR = ctk.CTkFrame(app, height=TOP_HEIGHT, fg_color=TOPBAR_BG , corner_radius=0 ,border_width=0)
TOPBAR.pack(fill="x", side="top", padx=0, pady=0)
TOPBAR.pack_propagate(False)

BTN_H = 28 # ความสูงปุ่ม/entry บนบาร์
V_PAD = max(0, (TOP_HEIGHT - BTN_H) // 2) # จัดให้อยู่กึ่งกลางแนวตั้ง

# ----- LOGO  -----
def on_logo_click():
    show_home()
    close_profile_menu()

try:
    logocpp = Image.open("logo.png")
    LOGO_MARGIN = 10
    LOGO_H = max(12, TOP_HEIGHT + LOGO_MARGIN)
    ratio  = logocpp.width / logocpp.height if logocpp.height else 1.0
    LOGO_W = max(1, int(LOGO_H * ratio))

    logo_img = ctk.CTkImage(light_image=logocpp, dark_image=logocpp, size=(LOGO_W, LOGO_H))
    logo_btn = ctk.CTkButton(TOPBAR, image=logo_img, text="", fg_color="transparent", hover_color=TOPBAR_HOVER, width=LOGO_W, height=LOGO_H, command=on_logo_click)
    logo_btn.image = logo_img
    logo_pad_y = max(0, (TOP_HEIGHT - LOGO_H) // 2)
    logo_btn.pack(side="left", padx=12, pady=logo_pad_y)

except Exception as e:
    logo_btn = ctk.CTkButton(TOPBAR, text="CARD PLAYER PREMIER", text_color=TOPBARCOLOR_TEXT, font=TOPBAR_FONT, fg_color="transparent", hover_color=TOPBAR_HOVER, command=on_logo_click)
    logo_btn.pack(side="left", padx=12, pady=V_PAD)
    print("Logo load error:", e)


# ----- frame ใส่แท็บบาร์  -----
tabs_container = ctk.CTkFrame(TOPBAR, fg_color="transparent")
tabs_container.pack(side="left", padx=0, pady=0)

ACTIVE_TEXT = "#FFE100"  # สีเหลืองสำหรับแท็บที่ active
active_key = {"k": None}

# ----- hover สำหรับตอนเอาเมาส์ไปชี้ และตอนที่กำลัง active -----

def make_tab(text, key, callback):
    btn = ctk.CTkButton(tabs_container, text=text, fg_color="transparent", hover_color=TOPBAR_HOVER, text_color=INACTIVE_TEXT, font=TOPBAR_FONT, corner_radius=BTN_H//2, height=BTN_H, width=1, anchor="center",border_width=0, 
        command=callback)
    btn.pack(side="left", padx=10, pady=V_PAD)
    apply_tab_hover(btn, key)
    return btn

def apply_tab_hover(btn, key):
    def on_enter(e):
        if active_key["k"] != key:
            btn.configure(text_color=RED_MAIN)
    def on_leave(e):
        if active_key["k"] != key:
            btn.configure(text_color=INACTIVE_TEXT)
    btn.bind("<Enter>", on_enter)
    btn.bind("<Leave>", on_leave)

tabs = {
    "home":    make_tab("หน้าแรก", "home", show_home),
    "cats":    make_tab("หมวดหมู่สินค้า ▾", "cats", show_category),
    "club":    make_tab("สโมสร", "club", show_club),
    "contact": make_tab("ติดต่อเรา", "contact", show_contact),
}

# ----- ACTIVE_BAR_COLOR  -----
def set_active_tab(key):
    active_key["k"] = key

    for k, btn in tabs.items():
        if k == key:
            btn.configure(fg_color=ACTIVE_BG, text_color="#000000", hover_color=ACTIVE_BG,)
        else:
            btn.configure(fg_color="transparent", text_color=INACTIVE_TEXT, hover_color=TOPBAR_HOVER,)

# =====================[ ฝั่งขวา ]=====================

right_box = ctk.CTkFrame(TOPBAR, fg_color="transparent")
right_box.pack(side="right", padx=8, pady=0)

# เราจะเรียงจากขวาไปซ้าย = [mode_box][account_box][cart_search_box]
mode_box         = ctk.CTkFrame(right_box, fg_color="transparent")
account_box      = ctk.CTkFrame(right_box, fg_color="transparent")
cart_search_box  = ctk.CTkFrame(right_box, fg_color="transparent")

# pack ตามลำดับ
mode_box.pack(side="right", padx=(0,0), pady=0)
account_box.pack(side="right", padx=(8,0),  pady=0)
cart_search_box.pack(side="right", padx=(8,0),  pady=0)

# ----- โหลดไอคอน cart/search -----
try:
    cart_png   = Image.open("cart_24_white.png")
except:
    cart_png   = Image.new("RGBA", (24,24), (255,255,255,0))
try:
    search_png = Image.open("search_24_white.png")
except:
    search_png = Image.new("RGBA", (24,24), (255,255,255,0))

cart_img   = ctk.CTkImage(light_image=cart_png, dark_image=cart_png, size=(20,20))
search_img = ctk.CTkImage(light_image=search_png, dark_image=search_png, size=(20,20))

def apply_right_text_hover(btn, normal=TOPBARCOLOR_TEXT, hover="#00FF40"):
    btn.bind("<Enter>", lambda e: btn.configure(text_color=hover))
    btn.bind("<Leave>", lambda e: btn.configure(text_color=normal))

# ----- Mode toggle -----
_mode = tk.IntVar(value=0)  # 0=light, 1=dark

def toggle_mode_switch():
    close_profile_menu()
    ctk.set_appearance_mode("dark" if _mode.get() else "light")
    rebuild_right_box_order()   # ให้จัดเลย์เอาต์ใหม่ (กันตำแหน่งขยับเพี้ยน)

mode_btn = ctk.CTkSwitch(
    mode_box, text="", variable=_mode, command=toggle_mode_switch,
    width=44, height=BTN_H, corner_radius=BTN_H//2,
    progress_color=TOPBAR_HOVER, button_color="#FFFFFF",
    button_hover_color="#FFFFFF", fg_color="#717171"
)
mode_btn.pack(side="right", padx=0, pady=V_PAD)

# =====================[ ปุ่มเข้าสู่ระบบ / เมนูโปรไฟล์ ]=====================

# -----[ DROPDOWN CONFIG ]-----
PIN_MODE = "anchor-right"   # "window-right" ใช้สำหรับชิดขวาสุดของหน้าจอ "anchor-right" ใช้สำหรับชิดขวาสุดของปุ่ม
RIGHT_MARGIN = 12           # ระยะจากขอบขวา
V_OFFSET = 33               # ระยะเลื่อนลงจากปุ่ม ขอบบน
MENU_W = 168                # ความกว้างของ Dropdown
ITEM_H = 25                 # ความสูงปุ่ม
PAD_TOP = 0                 # ช่องว่างหัว ท้าย
GAP = 3                     # ช่องว่างระหว่างรายการ
RADIUS = 0                  # มุมเหลี่ยม
BOTTOM_TRIM_PX = 30

# สี
CLR_BG       = "#FFFFFF"
CLR_BORDER   = "#E5E7EB"
CLR_TEXT     = "#111827"
CLR_HOVER    = "#F3F4F6"

DROPDOWN_FONT = ctk.CTkFont(family="DB Adman X", size=16, weight="bold")  # << ย่อฟอนต์
META_FONT     = ctk.CTkFont(family="DB Adman X", size=14)

# =====================[ ตั้งค่าชื่อ Gmail ในกรณียาวเกินไป ]=====================
MAX_EMAIL_CHARS = 22  # (อีเมลยาวสุดที่จะโชว์ก่อนใส่ …)

def ellipsize(text: str, max_chars: int = MAX_EMAIL_CHARS) -> str:
    s = (text or "").strip()
    return s if len(s) <= max_chars else (s[:max_chars-1] + "…")

# ----- Avatar -----
profile_image_data = {"img": None}

def make_circle_avatar(pil_img: Image.Image, size_px=32, border_px=2, border_color="#FFFFFF"):
    # ย่อรูปและแปลงเป็น RGBA
    img = pil_img.copy().resize((size_px, size_px), Image.Resampling.LANCZOS).convert("RGBA")

    # ทำมาสก์วงกลมแบบ anti-alias (สร้างใหญ่แล้วค่อยย่อ)
    big = size_px * 3
    mask = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, big, big), fill=255)
    mask = mask.resize((size_px, size_px), Image.Resampling.LANCZOS)
    img.putalpha(mask)

    # วาดขอบวงกลมบางๆ สีขาว (หรือเปลี่ยนสีได้ผ่าน border_color)
    if border_px and border_px > 0:
        overlay = Image.new("RGBA", (size_px, size_px), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        inset = border_px / 2
        od.ellipse((inset, inset, size_px - 1 - inset, size_px - 1 - inset),
                   outline=border_color, width=border_px)
        img = Image.alpha_composite(img, overlay)

    return ctk.CTkImage(light_image=img, dark_image=img, size=(size_px, size_px))
profile_menu_win = {"w": None}

profile_menu_frame = None

# ----- หาไฟล์อวาตาร์ผู้ใช้ -----
def find_user_avatar_path(username):
    # 1) เช็คใน DB ก่อน
    try:
        prof = cardplayer.get_user_profile(username or "")
        ap = (prof or {}).get("avatar_path")
        if ap and os.path.exists(ap):
            return ap
    except Exception:
        pass

    # 2) fallback: โฟลเดอร์ avatars/
    candidates = []
    if username:
        candidates += [
            os.path.join(BASE_DIR, "avatars", f"{username}.png"),
            os.path.join(BASE_DIR, "avatars", f"{username}.jpg"),
            os.path.join(BASE_DIR, "avatars", f"{username}.jpeg"),
        ]
    candidates.append(os.path.join(BASE_DIR, "avatar.png"))
    for p in candidates:
        if os.path.exists(p):
            return p
    return None

# ----- โหลดรูปผู้ใช้ -----
def get_user_avatar_ctk(size_px=32):
    try:
        path = find_user_avatar_path(CURRENT_USERNAME)
        if path:
            pil = Image.open(path)
        else:
            pil = Image.new("RGBA", (size_px, size_px), (200, 200, 200, 255))
    except Exception:
        pil = Image.new("RGBA", (size_px, size_px), (200, 200, 200, 255))
    return make_circle_avatar(pil, size_px=size_px)

def close_profile_menu():
    global profile_menu_frame
    if profile_menu_win["w"] is not None and profile_menu_win["w"].winfo_exists():
        try:
            profile_menu_win["w"].destroy()
        except:
            pass
    profile_menu_win["w"] = None
    profile_menu_frame = None

def _is_descendant(widget, ancestor):
    while widget is not None:
        if widget == ancestor:
            return True
        widget = widget.master
    return False

profile_main_btn_widget = {"btn": None}

# ----- การ pop warp anchor_widgy -----
def reposition_profile_menu(pop, wrap, anchor_widget):
    if not (pop and wrap and anchor_widget):
        return
    try:
        app.update_idletasks()
        TOPBAR.update_idletasks()
        anchor_widget.update_idletasks()
    except Exception:
        pass

    w_fixed = int(profile_menu_win.get("w_fixed", MENU_W + 4))
    h_fixed = int(profile_menu_win.get("h_fixed", 200))

    # ขอบเขต "หน้าต่างแอป" (ไม่ใช่ทั้งจอ)
    root_x = app.winfo_rootx()
    root_y = app.winfo_rooty()
    win_w  = app.winfo_width()
    win_h  = app.winfo_height()
    left_limit   = root_x + RIGHT_MARGIN
    right_limit  = root_x + win_w - RIGHT_MARGIN - w_fixed
    top_limit    = root_y + 2                       # กันติดขอบ
    bottom_limit = root_y + win_h - 2

    # ตำแหน่ง ขนาดของปุ่ม anchor
    ax = anchor_widget.winfo_rootx()
    ay = anchor_widget.winfo_rooty()
    aw = anchor_widget.winfo_width()  or anchor_widget.winfo_reqwidth()
    ah = anchor_widget.winfo_height() or anchor_widget.winfo_reqheight()

    if PIN_MODE == "window-right":
        x = right_limit
    else:
        x = ax + aw - w_fixed

    # พยายามเปิดลง ถ้าชนขอบล่างให้เปิดขึ้น
    y_down = ay + ah + V_OFFSET
    if y_down + h_fixed > bottom_limit:
        y = ay - h_fixed - V_OFFSET
    else:
        y = y_down

    x = max(left_limit,  min(x, right_limit))
    y = max(top_limit,   min(y, bottom_limit - h_fixed))

    pop.geometry(f"{w_fixed}x{h_fixed}+{x}+{y}")
    
# ----- on root click-----

def on_root_click(event):
    clicked = app.winfo_containing(event.x_root, event.y_root)

    # --- โปรไฟล์ dropdown ---
    pop = profile_menu_win.get("w")
    wrap = profile_menu_win.get("wrap")
    btn  = profile_main_btn_widget.get("btn") if isinstance(profile_main_btn_widget, dict) else None
    if pop is not None and pop.winfo_exists():
        inside_menu   = (clicked is not None and wrap is not None and _is_descendant(clicked, wrap))
        inside_anchor = (clicked is not None and btn  is not None and _is_descendant(clicked, btn))
        if not (inside_menu or inside_anchor):
            close_profile_menu()

    # --- หมวดหมู่ dropdown ---
    cpop  = cat_menu_win.get("w")
    cwrap = cat_menu_win.get("wrap")
    canch = cat_menu_win.get("anchor")
    if cpop is not None and cpop.winfo_exists():
        inside_menu2   = (clicked is not None and cwrap is not None and _is_descendant(clicked, cwrap))
        inside_anchor2 = (clicked is not None and canch is not None and _is_descendant(clicked, canch))
        if not (inside_menu2 or inside_anchor2):
            close_cat_menu()

app.bind("<Escape>", lambda e: (close_profile_menu(), close_cat_menu()), add="+")

# ----- แสดงเมนูโปรไฟล์เป็น popup วางนอก TOPBAR -----

def build_profile_dropdown(anchor_widget, is_admin=False, is_guest=False):
    # --- Toggle ถ้าเปิดอยู่และ anchor เดิม ปิด ---
    existing = profile_menu_win.get("w")
    current_anchor = profile_menu_win.get("anchor")
    if existing is not None and existing.winfo_exists():
        if current_anchor == anchor_widget:
            close_profile_menu()
            return
        else:
            close_profile_menu()

    # ----- Popup -----
    app.update_idletasks()
    pop = ctk.CTkToplevel(app)
    pop.overrideredirect(True)
    pop.transient(app)
    pop.lift()
    pop.attributes("-topmost", True)
    pop.resizable(False, False)     # กันขยายเอง

    # ----- ทำพื้นหลัง popup ให้ขาวเหมือนกล่องจริง -----
    try:
        pop.configure(fg_color=CLR_BG)
    except Exception:
        pass

    # กล่องจริง
    wrap = ctk.CTkFrame(
        pop,
        fg_color=CLR_BG,
        corner_radius=RADIUS,
        border_width=1,
        border_color=CLR_BORDER,
    )
    # ไม่ใช้ expand เพื่อไม่ให้ popup สูงเกินคอนเทนต์
    wrap.pack(fill="both", expand=False)
    wrap.pack_propagate(True)

    # ให้คลิกนอกเมนูแล้วปิดได้ 
    global profile_menu_frame
    profile_menu_frame = wrap

    # ---------- Header (avatar ชื่อ อีเมล) ----------
    header = ctk.CTkFrame(wrap, fg_color=CLR_BG, corner_radius=RADIUS)
    header.pack(fill="x", padx=10, pady=(PAD_TOP, 0))

    av = get_user_avatar_ctk(26)
    av_lbl = ctk.CTkLabel(header, image=av, text="")
    av_lbl.image = av
    av_lbl.pack(side="left", padx=(0,8))

    user_txt = CURRENT_USERNAME if (CURRENT_USERNAME and not is_guest) else "Guest"
    meta_top = ctk.CTkLabel(header, text=user_txt, font=DROPDOWN_FONT, text_color=CLR_TEXT)
    meta_top.pack(anchor="w")

    #อีเมล แสดงจากตัวแรก และตัดด้วย … ถ้าเกิน
    email_txt = "—"
    if not is_guest:
        try:
            prof = cardplayer.get_user_profile(CURRENT_USERNAME or "")
            email_txt = prof.get("email", "—") if prof else "—"
        except Exception:
            pass
    email_txt = ellipsize(email_txt, MAX_EMAIL_CHARS)  # ตัดให้เป็น …

    meta_sub = ctk.CTkLabel(header, text=email_txt,  font=META_FONT, text_color="#6B7280", anchor="w")
    meta_sub.pack(anchor="w")

    def _go_profile_from_header(_e=None):
        close_profile_menu()
        go_profile()
        return "break"
    for _w in (header, av_lbl, meta_top, meta_sub):
        try: _w.bind("<Button-1>", _go_profile_from_header)
        except: pass

    # ---- รายการเมนู ----
    items_area = ctk.CTkFrame(wrap, fg_color=CLR_BG, corner_radius=0)
    items_area.pack(fill="x", padx=10, pady=(0, 0))
    items_area.pack_propagate(True)

    def make_item(text, cmd=None, icon_path=None, variant="normal"):
        tcol, hover = (CLR_TEXT, CLR_HOVER)
        if variant == "danger":
            tcol, hover = ("#DC2626", "#FEE2E2")

        # ไอคอน
        if icon_path and os.path.exists(icon_path):
            try:
                pil = Image.open(icon_path).resize((18,18), Image.LANCZOS)
                ic = ctk.CTkImage(light_image=pil, dark_image=pil, size=(18,18))
            except Exception:
                ic = None
        else:
            ic = None

        row = ctk.CTkFrame(items_area, fg_color="transparent")
        row.pack(fill="x", pady=(0, GAP))

        btn = ctk.CTkButton(
            row, text=text, image=ic, compound="left",
            height=ITEM_H, corner_radius=8,
            fg_color="transparent", hover_color=hover,
            text_color=tcol, font=DROPDOWN_FONT, anchor="w",
            command=lambda: (close_profile_menu(), cmd() if cmd else None)
        )
        btn.pack(fill="x")
        return btn

    icon_map = {
        "profile": "icon_user.png",
        "orders" : "icon_receipt.png",
        "admin_o": "icon_list.png",
        "admin_p": "icon_box.png",
        "login"  : "icon_login.png",
        "logout" : "icon_logout.png",
        "follow" : "icon_follow.png",
        "summary": "icon_chart.png",
    }

    if is_guest:
        make_item("เข้าสู่ระบบ", cmd=open_signin_window, icon_path=icon_map["login"])
    else:
        if not is_admin:
            make_item("ประวัติการสั่งซื้อ", cmd=go_order_history,  icon_path=icon_map["orders"])
            make_item("ติดตามสินค้า",       cmd=go_follow,         icon_path=icon_map["follow"])
        if is_admin:
            make_item("คำสั่งซื้อ",         cmd=go_orders_admin,    icon_path=icon_map["admin_o"])
            make_item("จัดการสินค้า",       cmd=go_manage_products, icon_path=icon_map["admin_p"])
            make_item("สรุปข้อมูลซื้อขาย",  cmd=go_sales_summary,   icon_path=icon_map["summary"])

        # ปุ่มออกจากระบบ
        logout_btn = make_item("ออกจากระบบ", cmd=do_logout, icon_path=icon_map["logout"], variant="danger")
        ctk.CTkFrame(wrap, fg_color=CLR_BG, height=1, corner_radius=0).pack(fill="x", padx=10, pady=0)

        # --- ตัดช่องว่างด้านล่างเมนูให้ออกหมด ---
    if not is_guest:
        logout_btn.master.pack_configure(pady=(0, 0))
    items_area.pack_configure(pady=(0, 0))  
    wrap.pack_configure(pady=(0, 0))

    # ---- คำนวณขนาดจริง แล้ว "ล็อก" ขนาด popup ให้เท่าคอนเทนต์ ----
    wrap.configure(width=MENU_W)
    wrap.update_idletasks()
    req_h   = wrap.winfo_reqheight()
    w_fixed = MENU_W
    h_fixed = max(req_h - BOTTOM_TRIM_PX, 1)

    # ล็อกให้ popup เท่าคอนเทนต์พอดี
    pop.geometry(f"{w_fixed}x{h_fixed}+0+0")
    pop.minsize(w_fixed, h_fixed)
    pop.maxsize(w_fixed, h_fixed)

    profile_menu_win["w"]       = pop
    profile_menu_win["wrap"]    = wrap
    profile_menu_win["anchor"]  = anchor_widget
    profile_menu_win["w_fixed"] = w_fixed
    profile_menu_win["h_fixed"] = h_fixed

    reposition_profile_menu(pop, wrap, anchor_widget)

# =====================[ ตระกร้า ]=====================
# ----- ปุ่มตะกร้า (อยู่ใน cart_search_box) -----

def on_cart_click():
    close_profile_menu()
    if not is_logged_in:
        fancy_alert("ต้องเข้าสู่ระบบ", "กรุณาเข้าสู่ระบบก่อนเปิดตะกร้า", "ปิด", color="#BC0003")
        return
    if is_admin_role():
        _deny_admin_cart_alert()
        return
    show_cart()

cart_btn = ctk.CTkButton(
    cart_search_box,
    image=cart_img, text="",
    width=36, height=BTN_H,
    fg_color="transparent", hover_color=TOPBAR_HOVER,
    text_color=TOPBARCOLOR_TEXT, corner_radius=6,
    command=on_cart_click   # [FIX] ใช้ handler ใหม่
)
cart_btn.pack(side="right", padx=(4,0), pady=V_PAD)

def refresh_cart_button_state():
    try:
        if is_logged_in and not is_admin_role():
            cart_btn.configure(state="normal")
        else:
            cart_btn.configure(state="disabled")
            _cart_badge.place_forget()  # ซ่อน badge เมื่อ guest หรือ admin
    except Exception:
        pass

refresh_cart_button_state()

_cart_badge = ctk.CTkLabel(
    cart_search_box,
    text="",
    width=18, height=18,
    corner_radius=9,
    fg_color="#E11D2A",
    text_color="#FFFFFF",
    font=ctk.CTkFont(family="DB Adman X", size=12, weight="bold")
)
_cart_badge.place_forget()  # ซ่อนไว้ก่อน

def _style_cart_badge(n: int):
    """อัปเดตขนาด/ข้อความของ badge แล้วจัดวางให้ติดมุมขวาบนของปุ่มตะกร้า"""
    if n <= 0:
        _cart_badge.place_forget()
        return

    s = "99+" if n > 99 else str(n)

    # ขนาดตามจำนวนหลัก
    if len(s) == 1:
        w, h, r = 18, 18, 9     # 1 หลัก = กลม
    elif len(s) == 2:
        w, h, r = 26, 18, 9     # 2 หลัก = แคปซูล
    else:
        w, h, r = 32, 18, 9     # 3+ หลัก = แคปซูลยาว

    _cart_badge.configure(
        text=s,
        width=w, height=h, corner_radius=r,
        fg_color="#E11D2A", text_color="#FFFFFF",
        font=ctk.CTkFont(family="DB Adman X", size=12, weight="bold"),
        border_width=2, border_color="#FFFFFF",  # ขอบขาวให้อ่านชัด
    )
    position_cart_badge()

BADGE_OUTSIDE = True

def position_cart_badge():
    """วาง badge ให้ชิดมุมขวาบนของปุ่มตะกร้า โดยไม่บังไอคอน"""
    try:
        cart_btn.update_idletasks()
        _cart_badge.lift()
        if BADGE_OUTSIDE:
            bx, by = cart_btn.winfo_x(), cart_btn.winfo_y()
            bw, bh = cart_btn.winfo_width(), cart_btn.winfo_height()
            # ออกไปด้านขวาบนเล็กน้อย เพื่อไม่ให้ทับ icon
            _cart_badge.place(in_=cart_search_box, x=bx + bw - 2, y=max(0, by - 8))
        else:
            _cart_badge.place(in_=cart_btn, relx=1.0, rely=0.0, x=-2, y=-2, anchor="ne")
    except Exception:
        pass

for w in (app, TOPBAR, cart_search_box, cart_btn):
    try: w.bind("<Configure>", lambda e: position_cart_badge(), add="+")
    except: pass
# ติดตามการเลื่อนด้วยล้อเมาส์ (รวมถึง ScrollableFrame)
app.bind_all("<MouseWheel>", lambda e: position_cart_badge(), add="+")
app.bind_all("<Button-4>",  lambda e: position_cart_badge(), add="+")   # Linux
app.bind_all("<Button-5>",  lambda e: position_cart_badge(), add="+")

# [ADD] ----- วางเหนือ loop วาดรายการใน build_cart_page() -----
def _cart_image_of(it: dict) -> str:
    for k in ("cover_image", "image", "image_path", "img", "thumbnail", "thumb"):
        v = it.get(k)
        if v:
            return v
    return ""

def truthy(x): 
    return str(x).strip().lower() in ("1","true","yes","y","on")

def fmt_price(v):
    try: return f"฿ {float(v):,.0f}"
    except: return f"฿ {v}"

def strike_text(s):  # CTkLabel ไม่มี strike จึงปล่อยเป็นข้อความเฉยๆ
    return str(s)


def make_cart_thumb_ctkimage(path, box_w=50, box_h=70, bg="#F5F5F5"):
    try:
        if path and os.path.exists(path):
            pil = Image.open(path).resize((box_w, box_h), Image.Resampling.LANCZOS)
        else:
            pil = Image.new("RGBA", (box_w, box_h), (230,230,230,255))
    except Exception:
        pil = Image.new("RGBA", (box_w, box_h), (230,230,230,255))
    return ctk.CTkImage(light_image=pil, dark_image=pil, size=(box_w, box_h))

# [REPLACE] ================= CART PAGE (เต็มหน้า) =================
def build_cart_page():
    # ล้างคอนเทนต์เดิม
    for w in list(cart_frame.winfo_children()):
        w.destroy()

    # ---------------- Header ----------------
    header = ctk.CTkFrame(cart_frame, fg_color="#FFFFFF", corner_radius=0, height=88)
    header.pack(fill="x")
    header.pack_propagate(False)
    ctk.CTkLabel(
        header, text="ตะกร้าสินค้า",
        font=ctk.CTkFont(family="DB Adman X", size=44, weight="bold"),
        text_color="#BC0003"
    ).pack(anchor="w", padx=30, pady=20)

    # ---------------- Body (Scrollable) ----------------
    body = ctk.CTkScrollableFrame(cart_frame, fg_color="#FFFFFF", corner_radius=0)
    body.pack(fill="both", expand=True, padx=30, pady=(0,88))  # เผื่อพื้นที่ BottomBar

    # เก็บสถานะการเลือกแบบรายสินค้า + ฟังก์ชัน refresh วงกลมต่อสินค้า
    selected: dict[int, tk.BooleanVar] = {}
    sel_widgets: dict[int, callable] = {}

    # ---------- ปุ่ม "เลือกทั้งหมด" ----------
    select_all_wrap = ctk.CTkFrame(body, fg_color="#FFFFFF")
    select_all_wrap.pack(fill="x", pady=(8,6))

    def _toggle_all():  # [FIX] ให้ไอคอนทุกแถวรีเฟรชเสมอ
        make_all_true = any(not v.get() for v in selected.values())
        for pid, var in selected.items():
            var.set(make_all_true)
            try:
                if pid in sel_widgets:
                    sel_widgets[pid]()   # refresh ไอคอน ●/○ ของแถวนั้น
            except:
                pass
        _update_bottom()

    ctk.CTkButton(
        select_all_wrap, text="เลือกทั้งหมด",
        width=120, height=30,
        fg_color="#E5E7EB", hover_color="#D1D5DB",
        text_color="#111827",
        font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
        corner_radius=8,
        command=_toggle_all
    ).pack(side="left")

    # ---------------- พื้นที่รายการ ----------------
    list_area = ctk.CTkFrame(body, fg_color="#FFFFFF")
    list_area.pack(fill="x")

    # ---------------- BottomBar (สรุปราคา + ปุ่มชำระเงิน) ----------------
    bott = ctk.CTkFrame(cart_frame, fg_color="#FFFFFF", corner_radius=0, height=76)
    bott.pack(fill="x", side="bottom")
    bott.pack_propagate(False)

    total_lbl = ctk.CTkLabel(
        bott, text="รวม 0 ชิ้น • ฿ 0    |    VAT 7% ฿ 0 • รวมสุทธิ ฿ 0",
        font=ctk.CTkFont(family="DB Adman X", size=20, weight="bold"),
        text_color="#111827"
    )
    total_lbl.pack(side="left", padx=30)

    def _compute_vat(subtotal: float) -> float:
        try: return float(subtotal) * 0.07
        except: return 0.0

    def _fmt_amt(v):
        try: return f"฿ {float(v):,.0f}"
        except: return f"฿ {v}"

    _pay_ctx = {"subtotal": 0.0, "vat": 0.0, "total": 0.0}

    def _update_bottom():
        tqty = 0
        subtotal = 0.0
        for it in items:
            pid = it["product_id"]
            if selected.get(pid, tk.BooleanVar(value=False)).get():
                q = int(it["qty"])
                p = _price_each(it)
                tqty += q
                subtotal += (p * q)
        vat = _compute_vat(subtotal)
        total = subtotal + vat
        total_lbl.configure(
            text=f"รวม {tqty} ชิ้น • {_fmt_amt(subtotal)} • VAT 7% {_fmt_amt(vat)} • รวมสุทธิ {_fmt_amt(total)}"
        )
        _pay_ctx.update(subtotal=subtotal, vat=vat, total=total)

    def _on_pay():
        # รวบรวมเฉพาะรายการที่ "ติ๊กเลือก"
        selected_items = []
        for it in items:
            pid = it["product_id"]
            if selected.get(pid, tk.BooleanVar(value=False)).get():
                unit = _price_each(it)
                selected_items.append({
                    "product_id": pid,
                    "name": it.get("name", f"สินค้า #{pid}"),
                    "unit_price": float(unit),
                    "qty": int(it.get("qty", 0)),
                    "cover_image": it.get("cover_image", ""),
                })

        if not selected_items:
            fancy_alert("ตะกร้า", "กรุณาเลือกสินค้าอย่างน้อย 1 รายการก่อนชำระเงิน", "ปิด")
            return

        # [REMOVED] ไม่ตรวจที่อยู่ตรงนี้แล้ว — ให้ไปตรวจในหน้าชำระเงิน
        show_payment_modal(
            selected_items,
            totals={
                "subtotal": float(_pay_ctx["subtotal"]),
                "vat": float(_pay_ctx["vat"]),
                "total": float(_pay_ctx["total"]),
            }
        )

    ctk.CTkButton(
        bott, text="ชำระเงิน", width=140, height=42,
        fg_color="#1A9F6B", hover_color="#147d52", text_color="white",
        font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
        corner_radius=8, command=_on_pay
    ).pack(side="right", padx=30)

    def _open_address():
        open_address_modal()

    ctk.CTkButton(
        bott, text="ที่อยู่", width=120, height=42,
        fg_color="#1A9F6B", hover_color="#1f2937", text_color="white",
        font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
        corner_radius=8, command=_open_address
    ).pack(side="right", padx=(0,6))

    def _normalize_cart_item(raw: dict) -> dict:
        d = dict(raw or {})
        pid = d.get("product_id") or d.get("pid") or d.get("id")
        try: pid = int(pid)
        except: pid = None

        qty = d.get("qty", d.get("quantity", d.get("amount", 0)))
        try: qty = int(qty or 0)
        except: qty = 0

        base = _lookup_product_for_cart(pid) if pid is not None else {}
        name         = d.get("name") or d.get("product_name") or base.get("name") or (f"สินค้า #{pid}" if pid else "สินค้า")
        unit_price   = d.get("unit_price", d.get("price", base.get("price", 0)))
        promo_active = d.get("promo_active", base.get("promo_active", 0))
        promo_price  = d.get("promo_price", base.get("promo_price", ""))
        cover_image  = d.get("cover_image") or d.get("image") or d.get("image_path") or d.get("thumbnail") or d.get("thumb") or base.get("cover_image") or base.get("image") or ""
        stock        = d.get("stock", base.get("stock", 0))
        category     = d.get("category", base.get("category", ""))

        try: unit_price = float(str(unit_price).replace(",", "")) if unit_price not in ("", None) else 0.0
        except: unit_price = 0.0
        try: promo_active = 1 if str(promo_active).strip().lower() not in ("", "0", "false", "none", "null") else 0
        except: promo_active = 0
        try: promo_price  = float(str(promo_price).replace(",", "")) if str(promo_price).strip() != "" else ""
        except: promo_price = ""
        try: stock = int(stock or 0)
        except: stock = 0

        return {
            "product_id": pid, "name": name, "unit_price": unit_price,
            "promo_active": promo_active, "promo_price": promo_price,
            "cover_image": cover_image, "stock": stock, "qty": qty,
            "category": category,
        }

    def _normalize_many(rows: list[dict]) -> list[dict]:
        out = []
        for r in rows or []:
            try:
                it = _normalize_cart_item(r if isinstance(r, dict) else {})
                if it.get("product_id") is not None and it.get("qty", 0) > 0:
                    out.append(it)
            except: pass
        return out

    try:
        raw_db = cardplayer.get_cart(CURRENT_USERNAME) if (is_logged_in and hasattr(cardplayer, "get_cart")) else []
    except Exception as e:
        print("[get_cart error]", e); raw_db = []

    norm_db = _normalize_many(raw_db)

    by_pid: dict[int, dict] = {int(it["product_id"]): it for it in norm_db if it.get("product_id") is not None}
    try:
        for pid, q in (scratch_cart or {}).items():
            try:
                pid_i = int(pid); add_q = int(q or 0)
            except: continue
            if pid_i in by_pid:
                by_pid[pid_i]["qty"] = max(0, int(by_pid[pid_i].get("qty", 0)) + add_q)
            else:
                by_pid[pid_i] = _normalize_cart_item({"product_id": pid_i, "qty": add_q})
    except Exception as e:
        print("[merge scratch_cart error]", e)

    items = [it for it in by_pid.values() if int(it.get("qty", 0)) > 0]

    if not items:
        empty_box = ctk.CTkFrame(body, fg_color="#FFFFFF")
        empty_box.pack(fill="both", expand=True, pady=60)
        ctk.CTkLabel(empty_box, text="ยังไม่มีสินค้าในตะกร้า", text_color="#6B7280",
                     font=ctk.CTkFont(family="DB Adman X", size=22, weight="bold")).pack(pady=10)
        return

    # ---------------- Helpers ----------------
    def _price_each(it):
        try:
            if truthy(it.get("promo_active")) and str(it.get("promo_price") or "").strip() != "":
                return float(it["promo_price"])
            return float(it["unit_price"])
        except Exception:
            return float(it.get("unit_price", 0) or 0)

    # ---------------- วาดแต่ละรายการ ----------------
    for idx, it in enumerate(items, start=1):
        try:
            pid   = it["product_id"]
            qty   = int(it["qty"])
            stock = int(it.get("stock") or 0)

            # เก็บสถานะเลือกของ "แต่ละ pid" แยกกัน
            sel = selected.setdefault(pid, tk.BooleanVar(value=False))

            row = ctk.CTkFrame(
                list_area, fg_color="#FFFFFF",
                corner_radius=10, border_width=1, border_color="#E5E7EB"
            )
            row.pack(fill="x", pady=6)

            # ---------- ปุ่มวงกลมเลือก (ต้อง bind-by-value) ----------
            sel_lbl = ctk.CTkLabel(
                row,
                text=("●" if sel.get() else "○"),
                width=36, height=36,
                fg_color="#FFFFFF",
                text_color=("#BC0003" if sel.get() else "#6B7280"),
                font=ctk.CTkFont(family="DB Adman X", size=20, weight="bold"),
                corner_radius=18
            )
            sel_lbl.pack(side="left", padx=(8,6), pady=8)

            def _refresh_sel_label(var=sel, lab=sel_lbl):  # [ADD] ฟังก์ชันรีเฟรชไอคอนของแถวนี้เท่านั้น
                lab.configure(
                    text=("●" if var.get() else "○"),
                    text_color=("#BC0003" if var.get() else "#6B7280")
                )

            sel_widgets[pid] = _refresh_sel_label  # [ADD] เก็บไว้ให้ “เลือกทั้งหมด” เรียกใช้

            try:
                # [ADD] ถ้ามีการ set() ที่ BooleanVar จากที่ไหนก็ตาม จะรีเฟรชไอคอนอัตโนมัติ
                sel.trace_add("write", lambda *_a, pid=pid: sel_widgets.get(pid, lambda: None)())
            except Exception:
                pass

            def _toggle_sel_event(_e=None, var=sel, lab=sel_lbl):  # [FIX] จับตัวแปรไว้ที่นิยาม
                var.set(not var.get())   # การ set() จะไปไล่เรียก trace_add ด้านบนด้วย
                _refresh_sel_label(var, lab)  # ซ้ำอีกทีเพื่อความชัวร์ (ทันทีที่คลิก)
                _update_bottom()

            sel_lbl.bind("<Button-1>", _toggle_sel_event)
            
            # ---------- ซ้าย: ลำดับ + รูป ----------
            left = ctk.CTkFrame(row, fg_color="#FFFFFF"); left.pack(side="left", padx=8, pady=8)
            ctk.CTkLabel(left, text=f"{idx}.",
                        font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold")).pack()
            thumb = make_cart_thumb_ctkimage(_cart_image_of(it), box_w=50, box_h=70, bg="#F5F5F5")
            ctk.CTkLabel(left, image=thumb, text="").pack(pady=(4,0))

            # ---------- กลาง: ชื่อ + ราคา + สต็อก ----------
            mid = ctk.CTkFrame(row, fg_color="#FFFFFF")
            mid.pack(side="left", fill="x", expand=True, padx=8, pady=8)

            ctk.CTkLabel(
                mid, text=it.get("name", f"สินค้า #{pid}"),
                font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold")
            ).pack(anchor="w")

            price_line = ctk.CTkFrame(mid, fg_color="#FFFFFF"); price_line.pack(anchor="w")
            if it.get("promo_active") and str(it.get("promo_price") or "").strip():
                ctk.CTkLabel(price_line, text=strike_text(fmt_price(it.get("unit_price",0))),
                            font=ctk.CTkFont(family="DB Adman X", size=14), text_color="#9CA3AF").pack(side="left")
                ctk.CTkLabel(price_line, text="  →  ").pack(side="left")
                ctk.CTkLabel(price_line, text=fmt_price(it.get("promo_price",0)),
                            font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                            text_color="#E11D2A").pack(side="left")
            else:
                ctk.CTkLabel(price_line, text=fmt_price(it.get("unit_price",0)),
                            font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                            text_color="#0078FF").pack(side="left")

            ctk.CTkLabel(mid, text=f"ในสต็อก: {stock}", text_color="#6B7280",
                        font=ctk.CTkFont(family="DB Adman X", size=12)).pack(anchor="w", pady=(2,0))

            # ---------- ขวา: ปุ่ม - จำนวน + และ ลบ ----------
            right = ctk.CTkFrame(row, fg_color="#FFFFFF"); right.pack(side="right", padx=8, pady=8)
            ctl = ctk.CTkFrame(right, fg_color="#FFFFFF"); ctl.pack()

            qty_var = tk.IntVar(value=qty)

            def _apply_qty(new_qty, pid=pid, qty_var=qty_var):
                new_qty = max(0, int(new_qty))
                if is_logged_in and hasattr(cardplayer, "set_cart_qty"):
                    ok, msg = cardplayer.set_cart_qty(CURRENT_USERNAME or "", pid, new_qty)
                else:
                    _deny_guest_alert()
                    return
                if not ok:
                    fancy_alert("ตะกร้า", msg, "ปิด"); return
                qty_var.set(new_qty)
                _update_cart_badge(); position_cart_badge()
                build_cart_page()

            def _dec(pid=pid, qty_var=qty_var):
                cur = int(qty_var.get())
                if cur > 1:
                    _apply_qty(cur - 1, pid=pid, qty_var=qty_var)

            def _inc(pid=pid, qty_var=qty_var, stock=stock):
                cur = int(qty_var.get())
                if cur < stock:
                    _apply_qty(cur + 1, pid=pid, qty_var=qty_var)


            ctk.CTkButton(ctl, text="-", width=24, height=28,
                        fg_color="#FFFFFF", hover_color="#F3F4F6",
                        text_color="#111827",
                        font=ctk.CTkFont(family="DB Adman X", size=20, weight="bold"),
                        corner_radius=6, border_width=0, command=_dec).pack(side="left", padx=2)

            ctk.CTkLabel(ctl, textvariable=qty_var, width=30,
                        font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
                        text_color="#111827").pack(side="left", padx=2)

            ctk.CTkButton(ctl, text="+", width=24, height=28,
                        fg_color="#FFFFFF", hover_color="#F3F4F6",
                        text_color="#111827",
                        font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
                        corner_radius=6, border_width=0, command=_inc).pack(side="left", padx=2)

            def _remove_this(pid=pid):
                if not is_logged_in:
                    _deny_guest_alert(); return
                r = cardplayer.remove_from_cart(CURRENT_USERNAME or "", pid)
                fancy_alert("ตะกร้า", r[1] if not r[0] else "ลบสินค้าแล้ว", "ปิด", color="#1A9F6B" if r[0] else "#BC0003")
                _update_cart_badge(); position_cart_badge(); build_cart_page()

            ctk.CTkButton(
                right, text="ลบ", width=60,
                fg_color="#DC2626", hover_color="#b61f1f", text_color="#FFFFFF",
                font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
                corner_radius=8, command=_remove_this  # [FIX] ไม่ใช้ lambda ทับซ้อนซ้อนซ้อน
            ).pack(pady=(6,0))

        except Exception as e:
            print("[CART ROW ERROR]", e, "| item =", it)

PROMPTPAY_IMAGE_CANDIDATES = ["Prompay.jpg", "Prompay.png", "qrpayment.jpg", "qrpayment.png"]

    # ---------------- โหลดรายการจาก DB + normalize ----------------
def _lookup_product_for_cart(pid: int) -> dict:
    for fn in ("get_product_by_id", "get_product", "get_product_detail"):
        if hasattr(cardplayer, fn):
            try:
                p = getattr(cardplayer, fn)(pid)
                if p: return p
            except: pass
    try:
        for pp in (cardplayer.list_products() or []):
            if int(pp.get("id")) == int(pid): return pp
    except: pass
    return {"id": pid, "name": f"สินค้า #{pid}", "price": 0, "stock": 0, "cover_image": "", "promo_active": 0, "promo_price": ""}



def _load_promptpay_ctkimage(size=380):
    for name in PROMPTPAY_IMAGE_CANDIDATES:
        p = os.path.join(BASE_DIR, name)
        if os.path.exists(p):
            try:
                pil = Image.open(p).resize((size, size), Image.Resampling.LANCZOS)
                ctki = ctk.CTkImage(light_image=pil, dark_image=pil, size=(size, size))
                return ctki, p
            except:
                pass
    return None, None

def show_payment_modal(selected_items: list[dict], totals: dict):
    win = ctk.CTkToplevel(app)
    win.title("การชำระเงิน")
    win.grab_set(); win.transient(app)
    win.resizable(False, False)
    win.configure(fg_color="#FFFFFF")

    # center
    try:
        sw, sh = app.winfo_screenwidth(), app.winfo_screenheight()
        W, H = 640, 820
        x = max(0, (sw - W)//2); y = max(0, (sh - H)//2)
        win.geometry(f"{W}x{H}+{x}+{y}")
    except:
        win.geometry("640x820")

    header = ctk.CTkFrame(win, fg_color="#BC0003", height=70, corner_radius=0)
    header.pack(fill="x"); header.pack_propagate(False)
    ctk.CTkLabel(header, text="การชำระเงิน", text_color="#FFFFFF",
                 font=ctk.CTkFont(family="DB Adman X", size=24, weight="bold")).pack(pady=16)

    body = ctk.CTkFrame(win, fg_color="#FFFFFF"); body.pack(fill="both", expand=True, padx=20, pady=16)

    # สรุปยอด
    info = ctk.CTkFrame(body, fg_color="#FFFFFF", border_width=1, border_color="#E5E7EB"); info.pack(fill="x", pady=(0,8))
    ctk.CTkLabel(info, text=f"ยอดรวมสินค้า (ยังไม่รวม VAT): ฿ {totals['subtotal']:,.2f}",
                 font=ctk.CTkFont(family="DB Adman X", size=16)).pack(anchor="w")
    ctk.CTkLabel(info, text=f"VAT 7%: ฿ {totals['vat']:,.2f}",
                 font=ctk.CTkFont(family="DB Adman X", size=16)).pack(anchor="w")
    ctk.CTkLabel(info, text=f"ยอดชำระทั้งหมด: ฿ {totals['total']:,.2f}",
                 font=ctk.CTkFont(family="DB Adman X", size=20, weight="bold"),
                 text_color="#1A9F6B").pack(anchor="w", pady=(4,0))

    # --------------------[ REPLACE BLOCK | กล่อง QR + ลิงก์ดูภาพ ]--------------------
    qr_box = ctk.CTkFrame(body, fg_color="#F3F4F6", corner_radius=12, width=420, height=420)
    qr_box.pack(pady=(10,4)); qr_box.pack_propagate(False)

    qr_img, qr_path = _load_promptpay_ctkimage(size=400)
    if qr_img is not None:
        ctk.CTkLabel(qr_box, image=qr_img, text="").pack(expand=True)
    else:
        ctk.CTkLabel(qr_box, text="(โปรดวางไฟล์ Prompay.jpg / qrpayment.jpg ในโฟลเดอร์โปรเจ็กต์)",
                     font=ctk.CTkFont(family="DB Adman X", size=14),
                     text_color="#111827").pack(expand=True, padx=12)

    # ลิงก์ดู QR (ถ้ามีไฟล์)
    LINK_FONT = ctk.CTkFont(family="DB Adman X", size=14, underline=True)
    if qr_path:
        qr_link = ctk.CTkLabel(body, text="ดูภาพ QR", font=LINK_FONT, text_color="#2563EB")
        qr_link.configure(cursor="hand2")
        qr_link.bind("<Button-1>", lambda e, p=qr_path: _open_image_popup(p, title="QR PromptPay"))
        qr_link.pack(pady=(0,10), anchor="w")
    # --------------------[ /REPLACE BLOCK ]--------------------------------------------

    # ปุ่มต่าง ๆ (อัปโหลดสลิป / ที่อยู่)
    row = ctk.CTkFrame(body, fg_color="#FFFFFF"); row.pack(pady=(6,0))

    slip_path_var = tk.StringVar(value="")
    addr_ok_var   = tk.BooleanVar(value=False)

    try:
        addr = cardplayer.get_user_address(CURRENT_USERNAME or "")
    except Exception:
        addr = None

    def _addr_ok(a):
        if not a: return False
        need = ("full_name","address","district","province","postcode")
        return all((str(a.get(k,"")).strip() for k in need))
    addr_ok_var.set(_addr_ok(addr))

    # --- ปุ่มอัปโหลดสลิป ---
    def _upload_slip():
        path = filedialog.askopenfilename(
            title="เลือกสลิปโอนเงิน",
            filetypes=[("รูปภาพ", "*.png *.jpg *.jpeg *.webp")]
        )
        if not path:
            return
        slip_path_var.set(path)
        fancy_alert("สลิป", "อัปโหลดสลิปเรียบร้อย", "ปิด", color="#1A9F6B")
        _refresh_confirm_state()
        _show_slip_link()

    ctk.CTkButton(row, text="อัปโหลดสลิป", width=200, height=44,
                  fg_color="#FFFFFF", hover_color="#ffffff", text_color="#000000",
                  font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                  corner_radius=10, command=_upload_slip).pack(side="left", padx=10)

    def _open_address():
        open_address_modal()
        app.after(200, lambda: (addr_ok_var.set(_addr_ok(cardplayer.get_user_address(CURRENT_USERNAME or ""))), _refresh_confirm_state()))

    ctk.CTkButton(row, text="ที่อยู่", width=200, height=44,
                  fg_color="#FFFFFF", hover_color="#ffffff", text_color="#000000",
                  font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                  corner_radius=10, command=_open_address).pack(side="left", padx=6)

    # --- ลิงก์ดูสลิปที่อัปโหลด (แสดงเมื่อมีไฟล์) ---
    slip_link_row = ctk.CTkFrame(body, fg_color="#FFFFFF")
    slip_link = ctk.CTkLabel(slip_link_row, text="Upload", font=LINK_FONT, text_color="#2563EB")
    slip_link.configure(cursor="hand2")
    slip_link.bind("<Button-1>", lambda e: _open_image_popup(slip_path_var.get().strip(),
                                                         title="สลิปที่อัปโหลด",
                                                         fixed_size=(1074,1329)))

    def _show_slip_link():
        # โชว์ลิงก์เมื่อมีไฟล์
        if slip_path_var.get().strip():
            if not slip_link_row.winfo_ismapped():
                slip_link_row.pack(pady=(8, 4), anchor="w", fill="x")
                slip_link.pack(side="left")
        else:
            if slip_link_row.winfo_ismapped():
                slip_link_row.pack_forget()

    _show_slip_link()

    # ปุ่มยืนยัน/ยกเลิก
    btns = ctk.CTkFrame(body, fg_color="#FFFFFF"); btns.pack(pady=12)
    confirm_btn = ctk.CTkButton(btns, text="ยืนยันการชำระเงิน", width=200, height=44,
                                fg_color="#1A9F6B", hover_color="#147d52", text_color="#FFFFFF",
                                font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                                corner_radius=10, command=lambda: _do_confirm())
    confirm_btn.pack(side="left", padx=6)

    cancel_btn = ctk.CTkButton(btns, text="ยกเลิก", width=120, height=44,
                               fg_color="#BC0003", hover_color="#8f0002", text_color="#FFFFFF",
                               font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                               corner_radius=10, command=win.destroy)
    cancel_btn.pack(side="left", padx=6)

    if CURRENT_ROLE == "admin":
        confirm_btn.configure(state="disabled", fg_color="#9CA3AF", hover_color="#9CA3AF")
        ctk.CTkLabel(body, text="* แอดมินไม่สามารถยืนยันการสั่งซื้อได้",
                     font=ctk.CTkFont(family="DB Adman X", size=14), text_color="#DC2626").pack()

    def _refresh_confirm_state():
        ok = bool(slip_path_var.get().strip()) and bool(addr_ok_var.get()) and (CURRENT_ROLE == "user")
        confirm_btn.configure(state=("normal" if ok else "disabled"))

    _refresh_confirm_state()

    def _do_confirm():
        try:
            order_id, msg = create_order_and_consume_cart(
                username=CURRENT_USERNAME or "",
                items=selected_items,
                totals=totals,
                slip_path=slip_path_var.get().strip()
            )
            if not order_id:
                fancy_alert("ผิดพลาด", msg or "สร้างออเดอร์ไม่สำเร็จ", "ปิด", color="#BC0003")
                return
            fancy_alert("สำเร็จ", f"รับคำสั่งซื้อ #{order_id} แล้ว\nกำลังพาไปหน้า 'ติดตามสินค้า'", "ปิด", color="#1A9F6B")
            try: win.destroy()
            except: pass
            show_follow()
        except Exception as e:
            fancy_alert("ผิดพลาด", str(e), "ปิด", color="#BC0003")


def _deny_guest_alert():
    fancy_alert("ต้องเข้าสู่ระบบ", "กรุณาเข้าสู่ระบบก่อนหยิบสินค้าใส่ตะกร้า", "ปิด", color="#BC0003")

def add_to_cart_guarded(pid: int, qty: int = 1):
    if not is_logged_in:
        _deny_guest_alert()
        return False, "guest"
    if is_admin_role():
        _deny_admin_cart_alert()
        return False, "admin"
    try:
        if hasattr(cardplayer, "add_to_cart"):
            ok, msg = cardplayer.add_to_cart(CURRENT_USERNAME or "", int(pid), int(qty or 1))
        else:
            # โหมด fallback (scratch_cart) — บล็อก admin ไปแล้วด้านบน
            scratch_cart[int(pid)] = scratch_cart.get(int(pid), 0) + int(qty or 1)
            ok, msg = True, "added"
        if ok:
            _update_cart_badge(); position_cart_badge()
        return ok, msg
    except Exception as e:
        fancy_alert("ตะกร้า", f"เพิ่มสินค้าไม่สำเร็จ: {e}", "ปิด", color="#BC0003")
        return False, str(e)

# [ADD] monkey-patch ให้โค้ดเก่าที่เรียก cardplayer.add_to_cart โดนดัก guest
try:
    _orig_add_to_cart = getattr(cardplayer, "add_to_cart", None)
    if callable(_orig_add_to_cart):
        def _guarded_add_to_cart(username, product_id, qty=1):
            if not is_logged_in:
                _deny_guest_alert()
                return (False, "guest")
            return _orig_add_to_cart(username, product_id, qty)
        cardplayer.add_to_cart = _guarded_add_to_cart
except Exception:
    pass

# [ADD] --- Popup แสดงภาพจากพาธไฟล์ ---
def _open_image_popup(img_path: str, title: str = "ดูภาพ", fixed_size: tuple[int,int]|None=None):
    if not (img_path and os.path.exists(img_path)):
        fancy_alert("ไม่พบไฟล์", "ไม่พบไฟล์ภาพสำหรับแสดง", "ปิด", color="#BC0003")
        return

    try:
        pil = Image.open(img_path)
    except Exception as e:
        fancy_alert("เปิดภาพไม่ได้", f"{e}", "ปิด", color="#BC0003")
        return

    top = ctk.CTkToplevel(app)
    top.title(title)
    top.configure(fg_color="#FFFFFF")
    top.grab_set()
    top.resizable(True, True)

    canvas = ctk.CTkFrame(top, fg_color="#FFFFFF")
    canvas.pack(fill="both", expand=True, padx=16, pady=16)
    label = ctk.CTkLabel(canvas, text="")
    label.pack(expand=True)

    def _show(w, h):
        try:
            resized = pil.resize((max(1,w), max(1,h)), Image.Resampling.LANCZOS)
        except Exception:
            resized = pil
        ctki = ctk.CTkImage(light_image=resized, dark_image=resized, size=(resized.width, resized.height))
        label.configure(image=ctki)
        label.image = ctki  # กัน GC

    if fixed_size:
        W, H = fixed_size
        # เผื่อขอบหน้าต่างเล็กน้อย
        try:
            sw, sh = app.winfo_screenwidth(), app.winfo_screenheight()
            x = max(0, (sw - W)//2); y = max(0, (sh - H)//2)
            top.geometry(f"{W+40}x{H+80}+{x}+{y}")
        except:
            pass
        _show(W, H)
    else:
        # โหมดยืดหยุ่นเดิม
        try:
            sw, sh = app.winfo_screenwidth(), app.winfo_screenheight()
            W, H = min(900, sw-160), min(900, sh-160)
            x = max(0, (sw - W)//2); y = max(0, (sh - H)//2)
            top.geometry(f"{W}x{H}+{x}+{y}")
        except:
            W, H = 800, 800
        def _fit_and_show(_e=None):
            cw = max(100, canvas.winfo_width()-4)
            ch = max(100, canvas.winfo_height()-4)
            w0, h0 = pil.size
            scale = min(cw / w0, ch / h0, 1.0)
            _show(int(w0*scale), int(h0*scale))
        canvas.bind("<Configure>", _fit_and_show)
        _fit_and_show()

# [ADD] --- ป็อปอัปฟอร์มที่อยู่: ชื่อ, ที่อยู่, ตำบล, อำเภอ, จังหวัด, รหัสไปรษณีย์, เบอร์โทร ---
def open_address_modal():
    if not is_logged_in:
        fancy_alert("ต้องเข้าสู่ระบบ", "กรุณาเข้าสู่ระบบก่อนบันทึกที่อยู่", "ปิด", color="#BC0003")
        return

    win = ctk.CTkToplevel(app)
    win.title("ที่อยู่จัดส่ง / ที่อยู่ออกบิล")
    win.grab_set(); win.transient(app)
    win.resizable(False, False)
    win.configure(fg_color="#FFFFFF")

    # จัดกึ่งกลาง
    try:
        sw, sh = app.winfo_screenwidth(), app.winfo_screenheight()
        W, H = 560, 520
        x = max(0, (sw - W)//2); y = max(0, (sh - H)//2)
        win.geometry(f"{W}x{H}+{x}+{y}")
    except Exception:
        win.geometry("560x520")

    head = ctk.CTkFrame(win, fg_color="#BC0003", height=60, corner_radius=0)
    head.pack(fill="x"); head.pack_propagate(False)
    ctk.CTkLabel(head, text="แก้ไขที่อยู่", text_color="#FFFFFF",
                 font=ctk.CTkFont(family="DB Adman X", size=22, weight="bold")).pack(pady=12)

    body = ctk.CTkFrame(win, fg_color="#FFFFFF"); body.pack(fill="both", expand=True, padx=18, pady=14)
    grid = ctk.CTkFrame(body, fg_color="#FFFFFF"); grid.pack(fill="both", expand=True)

    # โหลดค่าเดิม
    try:
        addr0 = cardplayer.get_user_address(CURRENT_USERNAME or "") or {}
    except Exception:
        addr0 = {}
    # ดึงเบอร์จากโปรไฟล์เป็นค่าเริ่มต้น (ถ้ามี)
    if not addr0.get("phone"):
        try:
            prof = cardplayer.get_user_profile(CURRENT_USERNAME or "") or {}
            if prof.get("phone"): addr0["phone"] = prof.get("phone")
        except Exception:
            pass

    # สร้างช่องกรอก
    def row(label, var_text, col=0, colspan=2):
        lab = ctk.CTkLabel(grid, text=label, text_color="#111827",
                           font=ctk.CTkFont(family="DB Adman X", size=16))
        lab.grid(row=row.i, column=col, columnspan=colspan, sticky="w", pady=(6,2))
        ent = ctk.CTkEntry(grid, height=36, corner_radius=6, fg_color="white",
                    font=ctk.CTkFont(family="DB Adman X", size=16))
        ent.insert(0, var_text or "")
        ent.grid(row=row.i+1, column=col, columnspan=colspan, sticky="we")
        return ent
    row.i = 0
    for c in range(2): grid.grid_columnconfigure(c, weight=1)

    full_name_e = row("ชื่อ-นามสกุล", addr0.get("full_name",""));          row.i += 2
    phone_e     = row("เบอร์โทรศัพท์", addr0.get("phone",""));              row.i += 2
    address_e   = row("ที่อยู่ (บ้านเลขที่/ถนน/หมู่บ้าน)", addr0.get("address","")); row.i += 2

    # 2 คอลัมน์: ตำบล/แขวง + อำเภอ/เขต
    subdistrict_e = row("ตำบล/แขวง", addr0.get("subdistrict",""), col=0, colspan=1)
    district_e    = row("อำเภอ/เขต",  addr0.get("district",""),    col=1, colspan=1)
    row.i += 2

    # 2 คอลัมน์: จังหวัด + รหัสไปรษณีย์
    province_e = row("จังหวัด",       addr0.get("province",""),  col=0, colspan=1)
    postcode_e = row("รหัสไปรษณีย์", addr0.get("postcode",""),  col=1, colspan=1)
    row.i += 2

    # ปุ่มล่าง
    btns = ctk.CTkFrame(body, fg_color="#FFFFFF"); btns.pack(fill="x", pady=(8,0))
    def _save():
        data = {
            "full_name":  full_name_e.get().strip(),
            "phone":      phone_e.get().strip(),
            "address":    address_e.get().strip(),
            "subdistrict":subdistrict_e.get().strip(),
            "district":   district_e.get().strip(),
            "province":   province_e.get().strip(),
            "postcode":   postcode_e.get().strip(),
        }
        # ตรวจง่ายๆ
        required = ("full_name","address","district","province","postcode")
        if any(not data[k] for k in required):
            fancy_alert("ข้อมูลไม่ครบ", "กรุณากรอกข้อมูลที่จำเป็นให้ครบ (*): ชื่อ, ที่อยู่, อำเภอ, จังหวัด, รหัสไปรษณีย์", "ปิด")
            return
        ok, msg = cardplayer.upsert_user_address(CURRENT_USERNAME or "", **data)
        if ok:
            fancy_alert("บันทึกแล้ว", "บันทึกที่อยู่เรียบร้อย", "ปิด", color="#1A9F6B")
            try:
                _update_cart_badge(); position_cart_badge()
            except: pass
            win.destroy()
        else:
            fancy_alert("บันทึกล้มเหลว", msg or "ไม่ทราบสาเหตุ", "ปิด", color="#BC0003")

    ctk.CTkButton(btns, text="บันทึก", width=120, height=40,
                  fg_color="#1A9F6B", hover_color="#147d52", text_color="white",
                  font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
                  corner_radius=8, command=_save).pack(side="right", padx=(6,0))
    ctk.CTkButton(btns, text="ปิด", width=100, height=40,
                  fg_color="#BC0003", hover_color="#8f0002", text_color="white",
                  font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
                  corner_radius=8, command=win.destroy).pack(side="right", padx=(0,6))
    
    set_typing_font_only(win, ctk.CTkFont(family="DB Adum", size=14))

def is_admin_role() -> bool:
    try:
        return str(CURRENT_ROLE or "").strip().lower() == "admin"
    except Exception:
        return False

def _deny_admin_cart_alert():
    fancy_alert("โหมดผู้ดูแล", "แอดมินไม่สามารถใช้ตะกร้าสินค้าได้", "ปิด", color="#DC2626")

# =====================[ SEARCH STATE / HELPERS ]=====================
# เก็บคำค้นหาปัจจุบัน (ใช้กรองสินค้าบนหน้า Home / หมวดหมู่)
CURRENT_SEARCH = {"text": ""}

def _get_search_keyword() -> str:
    """คืนคำค้นหาปัจจุบันในรูปแบบตัวพิมพ์เล็ก"""
    return (CURRENT_SEARCH.get("text") or "").strip().lower()

def _product_match_keyword(p: dict, kw: str) -> bool:
    """เช็คว่าสินค้าตรงกับคำค้นหรือไม่ (เช็คหลาย ๆ ฟิลด์ใน dict ของสินค้า)"""
    if not kw:
        return True
    try:
        parts = []
        for key in ("name", "category", "description", "detail", "tags"):
            val = p.get(key)
            if val:
                parts.append(str(val))
        haystack = " ".join(parts).lower()
    except Exception:
        haystack = str(p).lower()
    return kw in haystack

# ----- ช่องค้นหา (อยู่ใน cart_search_box) -----
SEARCH_TARGET_W = 220
search_area = ctk.CTkFrame(cart_search_box, fg_color="transparent")
search_entry = ctk.CTkEntry(search_area, width=0, height=BTN_H, corner_radius=BTN_H//2, border_width=0)
search_entry.pack(side="left")

search_go = ctk.CTkButton(search_area, image=search_img, text="", width=30, height=BTN_H,
                           fg_color="transparent", hover_color=TOPBAR_HOVER,
                           text_color=TOPBARCOLOR_TEXT, corner_radius=6)
search_go.pack(side="left", padx=(4,0))

search_close = ctk.CTkButton(search_area, text="✕", width=26, height=24,
                             fg_color="transparent", hover_color=TOPBAR_HOVER,
                             text_color=TOPBARCOLOR_TEXT, corner_radius=6)
search_close.pack(side="left", padx=(2,0), pady=(0,0.1))

def open_search():
    close_all_dropdowns()
    search_entry.configure(width=SEARCH_TARGET_W)
    rebuild_right_box_order()
    search_entry.focus_set()

def close_search():
    close_all_dropdowns()
    search_entry.delete(0, "end")
    search_entry.configure(width=0)
    # เคลียร์คำค้นออกจาก state
    CURRENT_SEARCH["text"] = ""
    rebuild_right_box_order()
    # รีเซ็ตสินค้าให้กลับมาแสดงปกติ
    try:
        _apply_search_to_views()
    except Exception as e:
        print("[search] close_search error:", e)

def _apply_search_to_views():
    """
    รีเฟรชหน้าสินค้าตามคำค้นปัจจุบัน
    - ถ้าอยู่หน้า Home → กรองสินค้าใหม่บนหน้า Home
    - ถ้าอยู่หน้า หมวดหมู่ → กรองสินค้าในหมวดปัจจุบัน
    - ถ้าอยู่หน้าอื่น แต่มีคำค้น → โชว์หน้าหมวดหมู่ (ทั้งหมด) แล้วกรอง
    """
    kw = _get_search_keyword()
    page = current_page.get("name")
    try:
        if page == "home":
            rebuild_home_products()
        elif page == "cats":
            rebuild_category_products()
        else:
            if kw:
                # สลับไปหน้า "หมวดหมู่สินค้า" และตั้งหมวดเป็นทั้งหมด
                try:
                    _current_cat["name"] = "ทั้งหมด"
                except Exception:
                    pass
                show_category()
                rebuild_category_products()
    except Exception as e:
        print("[search] apply error:", e)

def perform_search(event=None):
    """
    ดึงคำค้นจากช่อง search แล้วสั่งให้หน้าแสดงสินค้าปรับตาม
    """
    CURRENT_SEARCH["text"] = search_entry.get()
    _apply_search_to_views()

search_toggle_btn = ctk.CTkButton(
    cart_search_box, text="ค้นหา", width=64, height=BTN_H,
    fg_color="transparent", font=TOPBAR_FONT,
    hover_color=TOPBAR_HOVER, text_color=TOPBARCOLOR_TEXT, corner_radius=6,
    command=open_search
)
search_toggle_btn.pack(side="right", padx=(4,0), pady=V_PAD)
apply_right_text_hover(search_toggle_btn)

# ผูกปุ่ม/คีย์ลัดกับการค้นหา
search_go.configure(command=perform_search)          # กดไอคอนแว่นขยาย = ค้นหา
search_close.configure(command=close_search)         # กด ✕ = ปิดและล้างคำค้น
search_entry.bind("<Escape>", lambda e: close_search())
search_entry.bind("<Return>", perform_search)        # กด Enter ในช่องค้นหา = ค้นหา

def rebuild_right_box_order():  # [REPLACE]
    for w in list(cart_search_box.winfo_children()):
        try:
            if w is cart_btn:
                continue
        except:
            pass
        w.pack_forget()

    cart_btn.pack(side="right", padx=(4,0), pady=V_PAD)

    try:
        width_now = int(search_entry.cget("width"))
    except Exception:
        width_now = 0

    if width_now > 0:
        search_area.pack(side="right", padx=(4,0), pady=V_PAD)
    else:
        search_toggle_btn.pack(side="right", padx=(4,0), pady=V_PAD)

    # [ADD] จัด badge ให้ลอยบนไอคอนตะกร้า
    try:
        cart_search_box.update_idletasks()
        bx = cart_btn.winfo_x(); by = cart_btn.winfo_y()
        bw = cart_btn.winfo_width(); bh = cart_btn.winfo_height()
        # วาง badge มุมขวาบนของปุ่ม
        position_cart_badge()
    except Exception:
        pass

# =====================[ USER / ADMIN AVATAR BUTTON (แทนปุ่มเข้าสู่ระบบ) ]=====================

# ----- คืนค่า CTkImage แบบวงกลมสำหรับปุ่มโปรไฟล์บน TOPBAR -----
def build_topbar_user_button():
    # เคลียร์ปุ่มเดิมใน account_box
    for child in list(account_box.winfo_children()):
        try:
            txt = str(child.cget("text"))
        except Exception:
            txt = ""
        if isinstance(child, ctk.CTkButton) and (txt.endswith("▾") or txt == "เข้าสู่ระบบ"):
            child.destroy()

    print("DEBUG build_topbar_user_button()", "CURRENT_ROLE =", CURRENT_ROLE, "CURRENT_USERNAME =", CURRENT_USERNAME)

    if is_logged_in:
        # ❌ ไม่ใส่ image บน Topbar (เอาออกให้เหลือแต่ชื่อ)
        profile_main_btn = ctk.CTkButton(
            account_box,
            text=f"{CURRENT_USERNAME} ▾",
            width=0,
            height=BTN_H,
            corner_radius=6,
            fg_color="transparent",
            hover_color=TOPBAR_HOVER,
            text_color=TOPBARCOLOR_TEXT,
            font=('DB Adman X', 18, 'bold')
        )
        apply_right_text_hover(profile_main_btn)
        profile_main_btn.pack(side="right", padx=(0,0), pady=V_PAD)
        profile_main_btn_widget["btn"] = profile_main_btn

        # เปิดเมนูตอนปล่อยคลิก
        def _open_dd(e=None):
            app.after(1, lambda: build_profile_dropdown(
                profile_main_btn_widget["btn"],
                is_admin=(CURRENT_ROLE == "admin"),
                is_guest=False))
            return "break"
        profile_main_btn.bind("<ButtonRelease-1>", _open_dd)

        def _reposition_if_open(event=None):
            pop = profile_menu_win.get("w")
            wrap = profile_menu_win.get("wrap")
            if pop is not None and pop.winfo_exists():
                reposition_profile_menu(pop, wrap, profile_main_btn_widget["btn"])
        profile_main_btn.bind("<Configure>", _reposition_if_open)

    else:
        def on_login_click(event=None):
            close_profile_menu()
            open_signin_window()
            return "break"

        login_btn = ctk.CTkButton(
            account_box, text="เข้าสู่ระบบ",
            width=4, height=BTN_H, corner_radius=6,
            fg_color="transparent", hover_color=TOPBAR_HOVER,
            text_color=TOPBARCOLOR_TEXT,
            font=('DB Adman X', 18, 'bold'),
            command=on_login_click
        )
        apply_right_text_hover(login_btn)
        login_btn.pack(side="right", padx=(0,0), pady=V_PAD)
        profile_main_btn_widget["btn"] = login_btn
    
        try: _update_cart_badge(); position_cart_badge()
        except: pass

# =====================[ พื้นที่หลักแบบเลื่อน Scrollable ]=====================
MAIN_SCROLL = ctk.CTkScrollableFrame(
    home_frame,
    fg_color="#FFFFFF",
    corner_radius=0
)
MAIN_SCROLL.pack(fill="both", expand=True)

# =====================[ IMAGE SLIDER MAIN AREA ]=====================

SLIDER_H = 500   # ความสูงโซนสไลด์
slider_frame = ctk.CTkFrame(MAIN_SCROLL,corner_radius=0,fg_color="#FFFFFF")
slider_frame.pack(fill="x", side="top")
slider_frame.pack_propagate(False)
slider_frame.configure(height=SLIDER_H)


# ----- โหลดรูปslide -----
slide_files = [
    "slide1.png",
    "slide2.png",
    "slide3.png",
    "slide4.png",
    "slide5.png",
]

loaded_slides = []
for path in slide_files:
    try:
        pil_img = Image.open(path)
        pil_img = pil_img.resize((1600, SLIDER_H), Image.Resampling.LANCZOS)

        tk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(1600, SLIDER_H))
        loaded_slides.append(tk_img)
    except Exception as e:
        print("โหลดรูปสไลด์ไม่ได้:", path, e)

if not loaded_slides:
    blank = Image.new("RGB", (1600, SLIDER_H), "#222222")
    loaded_slides.append(
        ctk.CTkImage(light_image=blank, dark_image=blank, size=(1600, SLIDER_H))
    )

current_index = {"i": 0}
is_animating = {"flag": False}

# ----- label โชว์รูป -----
image_label = ctk.CTkLabel( master=slider_frame, text="", image=loaded_slides[current_index["i"]],corner_radius=0)
image_label.pack(fill="both", expand=True)

# ----- สไลด์ภาพแบบเลื่อนข้าง -----
def animate_to_slide(new_idx, direction=1, duration_ms=200, steps=20):
    #direction = 1 สไลด์ไปขวา (ภาพใหม่เข้าจากขวา)
    #direction = -1 สไลด์ไปซ้าย (ภาพใหม่เข้าจากซ้าย)
    #duration_ms = ระยะเวลารวมของแอนิเมชัน
    #steps = จำนวนเฟรม (ยิ่งเยอะยิ่งลื่น)

    # ----- ถ้ากำลังเล่น animation อยู่ ให้กันไม่ให้ซ้ำ -----
    if is_animating["flag"]:
        return
    is_animating["flag"] = True

    n = len(loaded_slides)
    new_idx = new_idx % n

    frame_w = slider_frame.winfo_width()
    frame_h = slider_frame.winfo_height()
    if frame_w <= 1:
        frame_w = 1600 

    # ----- รูปปัจจุบันและรูปใหม่ -----
    current_img = loaded_slides[current_index["i"]]
    next_img    = loaded_slides[new_idx]

    # ----- label = รูปปัจจุบัน (อยู่ตรงกลางเริ่มต้น) -----
    label_old = ctk.CTkLabel(master=slider_frame, text="", image=current_img, corner_radius=0)
    # ----- label B = รูปใหม่ -----
    label_new = ctk.CTkLabel(master=slider_frame, text="", image=next_img, corner_radius=0)
    image_label.pack_forget()

    start_offset = frame_w * direction 
    label_old.place(x=0, y=0, relheight=1, relwidth=1)
    label_new.place(x=start_offset, y=0, relheight=1, relwidth=1)

    # ----- animation loop -----
    step_data = {"i": 0}
    total_dx = -start_offset  

    def step():
        i = step_data["i"]
        t = (i + 1) / steps  # 0..1
        # ----- easing แบบ ease-out cubic ให้รู้สึกนุ่ม -----
        eased = 1 - (1 - t) ** 3

        move_x = int(start_offset + eased * total_dx)

        # ----- label_new ขยับจาก start_offset -> 0 -----
        label_new.place(x=move_x, y=0, relheight=1, relwidth=1)

        # ----- label_old ขยับตามไปอีกทิศ (0 -> -total_dx) -----
        label_old.place(x=move_x - start_offset, y=0, relheight=1, relwidth=1)

        step_data["i"] += 1
        if step_data["i"] < steps:
            slider_frame.after(max(1, duration_ms // steps), step)
        else:
            # ----- animation ----- 
            current_index["i"] = new_idx
            image_label.configure(image=loaded_slides[current_index["i"]])

            image_label.pack(fill="both", expand=True)

            label_old.destroy()
            label_new.destroy()

            is_animating["flag"] = False

    step()

def show_slide(idx, is_next=True):
    direction = 1 if is_next else -1
    animate_to_slide(idx, direction=direction)

AUTO_DELAY_MS = 5000  # เปลี่ยนรูปถัดไป (มิลลิวินาที) = 5 วินาที

def auto_next_slide():
    if is_animating["flag"]:
        # รอใหม่รอบหน้า
        app.after(AUTO_DELAY_MS, auto_next_slide)
        return

    next_idx = current_index["i"] + 1

    # เรียกอนิเมชันเลื่อนไปภาพถัดไป (เข้าจากขวา)
    show_slide(next_idx, is_next=True)

    # ตั้งเวลานัดรอบต่อไปอีกครั้ง
    app.after(AUTO_DELAY_MS, auto_next_slide)

auto_next_slide()

# =====================[ SECTION: สินค้าใหม่ ]=====================
PRODUCT_SECTION = ctk.CTkFrame(MAIN_SCROLL, fg_color="#FFFFFF", corner_radius=0)
PRODUCT_SECTION.pack(fill="x", pady=(40, 60))

title_label = ctk.CTkLabel(
    PRODUCT_SECTION,
    text="สินค้าใหม่",
    font=ctk.CTkFont(family="DB Adman X", size=40, weight="bold"),
    text_color="#BC0003"
)
title_label.pack(pady=(0, 10))

subtitle_label = ctk.CTkLabel(
    PRODUCT_SECTION,
    text="สั่งซื้อออนไลน์ พร้อมส่งทั่วไทย การ์ดนักเตะลิเวอร์พูล ชุดปัจจุบัน ชุดเก่า ชุดใหม่ ครบ!!",
    font=ctk.CTkFont(family="DB Adman X", size=20),
    text_color="#333333"
)
subtitle_label.pack(pady=(0, 20))

# ----- วางสินค้า (ดึงจาก DB) -----
home_grid_holder = ctk.CTkFrame(PRODUCT_SECTION, fg_color="transparent")
home_grid_holder.pack(padx=30, pady=10)

def rebuild_home_products():
    """
    วางสินค้าในหน้า Home
    - ถ้าไม่มีคำค้น → แสดงสินค้าใหม่ล่าสุด limit=8 (พฤติกรรมเดิม)
    - ถ้ามีคำค้น → ดึงสินค้าทั้งหมดจาก DB แล้วกรองตามคำค้น
    """
    for w in list(home_grid_holder.winfo_children()):
        w.destroy()

    kw = _get_search_keyword()
    if kw:
        try:
            items = cardplayer.list_products(order_by="name ASC")
        except Exception as e:
            print("[rebuild_home_products] list_products error:", e)
            items = []
        # กรองตามคำค้น
        items = [p for p in items if _product_match_keyword(p, kw)]
    else:
        items = load_recent_products_for_home(limit=8)

    if not items:
        # แสดงข้อความเมื่อไม่พบสินค้า
        msg = "ไม่พบสินค้าที่ตรงกับคำค้นหา" if kw else "ยังไม่มีรายการสินค้า"
        ctk.CTkLabel(
            home_grid_holder,
            text=msg,
            font=ctk.CTkFont(family="DB Adman X", size=18),
            text_color="#6B7280",
        ).grid(row=0, column=0, padx=15, pady=15, sticky="w")
        return

    COLS = 4
    for idx, p in enumerate(items):
        row = idx // COLS
        col = idx % COLS
        card = create_product_card_DB(home_grid_holder, p)
        card.grid(row=row, column=col, padx=15, pady=15)

# ======= PRODUCT UI HELPERS (DB-Driven) =======
def make_cover_ctkimage(src, box_w=200, box_h=280, bg="#F9FAFB"):
    """
    แปลง src เป็น CTkImage ขนาด box_w x box_h แบบครอปกลาง
    ถ้ามีปัญหากับรูป ให้ใช้รูปเทา ๆ แทน (กันแอปเด้ง)
    """
    try:
        pil = _resolve_image_to_pil(src)
        pil = pil.convert("RGBA")

        src_w, src_h = pil.size
        if src_w <= 0 or src_h <= 0:
            raise ValueError(f"invalid image size: {src_w}x{src_h}")

        target_ratio = box_w / max(1, box_h)
        src_ratio = src_w / src_h

        if src_ratio > target_ratio:
            # รูปกว้างกว่า – ให้กว้างสุดตามกล่อง
            new_w = box_w
            new_h = max(1, int(round(new_w / src_ratio)))
        else:
            # รูปสูงกว่า – ให้สูงสุดตามกล่อง
            new_h = box_h
            new_w = max(1, int(round(new_h * src_ratio)))

        # กัน float หรือค่าติดลบ
        new_w = max(1, int(new_w))
        new_h = max(1, int(new_h))

        resized = pil.resize((new_w, new_h), Image.LANCZOS)

        canvas = Image.new("RGBA", (box_w, box_h), bg)
        ox = (box_w - new_w) // 2
        oy = (box_h - new_h) // 2
        canvas.paste(resized, (ox, oy), resized)

    except Exception as e:
        # ถ้ารูปไหนพัง ให้ใช้ placeholder แทน แล้วพิมพ์ error ไว้ดูใน console
        print("[make_cover_ctkimage] fallback:", e, "src =", src)
        canvas = Image.new("RGBA", (box_w, box_h), (220, 220, 220, 255))
        draw = ImageDraw.Draw(canvas)
        draw.rectangle([4, 4, box_w - 4, box_h - 4], outline=(180, 180, 180, 255), width=2)
        draw.line([4, box_h - 4, box_w - 4, 4], fill=(180, 180, 180, 255), width=2)
        draw.line([4, 4, box_w - 4, box_h - 4], fill=(180, 180, 180, 255), width=2)

    return ctk.CTkImage(light_image=canvas, dark_image=canvas, size=(box_w, box_h))

def fmt_price(v):
    try: return f"฿ {float(v):,.0f}"
    except: return f"฿ {v}"

def truthy(v) -> bool:
    try:
        return int(str(v).strip()) != 0
    except Exception:
        s = str(v).strip().lower()
        return s not in ("", "0", "false", "none", "null")
def _is_url(s: str) -> bool:
    try:
        u = urlparse(str(s or "").strip())
        return u.scheme in ("http", "https") and bool(u.netloc)
    except Exception:
        return False

# [ADD] ----- ตัวช่วย: แปลงแหล่งรูปเป็น PIL.Image (รองรับ URL / base64 / ชื่อไฟล์ใน products/) -----
def _resolve_image_to_pil(src) -> Image.Image:
    if isinstance(src, Image.Image):
        return src

    s = str(src or "").strip()
    if not s:
        raise FileNotFoundError("empty image source")

    # URL
    if _is_url(s):
        r = requests.get(s, timeout=15)
        r.raise_for_status()
        return Image.open(BytesIO(r.content))

    # data URL base64
    if s.startswith("data:image"):
        try:
            b64 = s.split(",", 1)[1]
            return Image.open(BytesIO(base64.b64decode(b64)))
        except Exception:
            pass

    # สันนิษฐานเป็น base64 ยาว ๆ
    if len(s) > 100 and re.fullmatch(r"[A-Za-z0-9+/=\r\n]+", s):
        try:
            return Image.open(BytesIO(base64.b64decode(s)))
        except Exception:
            pass

    # ไฟล์ในเครื่อง: ลองหลายตำแหน่ง
    candidates = [
        s,
        os.path.join(PRODUCTS_DIR, s),
        os.path.join(BASE_DIR, s),
        os.path.join(BASE_DIR, "media", "products", s),
    ]
    for p in candidates:
        if os.path.exists(p):
            return Image.open(p)

    # ไม่พบจริง ๆ
    raise FileNotFoundError(f"image not found: {s}")
# ==== >>> ADD: Money format helpers (baht) START =================================
# ใช้ re แล้วในไฟล์มี import re แล้ว ไม่ต้องเพิ่มซ้ำก็ได้
def _money_clean(s: str) -> str:
    """คืนค่าตัวเลขล้วนๆ (ลบ '฿', คอมมา, เว้นวรรค, อักขระอื่น ๆ) เหลือแค่ 0-9 และจุดทศนิยม 1 จุด"""
    s = str(s or "")
    s = s.replace("฿", "").replace(",", "").strip()
    # เหลือเฉพาะตัวเลขกับจุด
    s = re.sub(r"[^0-9.]", "", s)
    # ให้มีจุดทศนิยมได้แค่ 1 จุด
    if s.count(".") > 1:
        first, *rest = s.split(".")
        s = first + "." + "".join(rest)
    return s

def _money_format_baht(v) -> str:
    """แปลงเป็นรูปแบบ ฿ 1,234 (ปัดเป็นจำนวนเต็ม)"""
    try:
        num = float(_money_clean(v))
    except Exception:
        return ""
    return f"฿ {num:,.0f}"   # อยากมีทศนิยม เปลี่ยนเป็น {num:,.2f}

def attach_baht_formatter(entry: ctk.CTkEntry):
    """
    ทำความสะอาดระหว่างพิมพ์ (ลบ ฿ และคอมมาออก) และจัดรูปแบบเป็น ฿ 1,234
    เมื่อกด Enter หรือออกจากช่อง
    """
    def _cleanup(_e=None):
        txt = entry.get()
        # เอา prefix และคอมมาออกระหว่างพิมพ์ เพื่อให้กดตัวเลขต่อได้ลื่น
        if txt.startswith("฿"):
            txt = txt[1:].strip()
        new = txt.replace(",", "")
        if new != entry.get():
            entry.delete(0, "end")
            entry.insert(0, new)

    def _format(_e=None):
        cleaned = _money_clean(entry.get())
        entry.delete(0, "end")
        if cleaned:
            entry.insert(0, _money_format_baht(cleaned))

    # ระหว่างพิมพ์: ทำความสะอาด
    entry.bind("<KeyRelease>", _cleanup, add="+")
    # จัดรูปแบบตอนกด Enter หรือย้ายโฟกัสออก
    entry.bind("<Return>", _format, add="+")
    entry.bind("<FocusOut>", _format, add="+")

# ==== <<< ADD: Money format helpers (baht) END ===================================

def strike_text(s: str) -> str:
    # ทำขีดฆ่าด้วย U+0336 (อาจไม่รองรับในบางฟอนต์ แต่ CTkFont ส่วนใหญ่โอเค)
    return "".join(ch + "\u0336" for ch in s)

def add_to_cart_backend(pid: int, qty: int):
    """ห้าม Guest เพิ่มสินค้า: เด้งแจ้งเตือน และไม่แตะ scratch_cart"""
    return add_to_cart_guarded(pid, qty)
    
def _update_cart_badge():
    try:
        total_qty = 0

        # ถ้าล็อกอิน ดึงจาก DB ก่อน (รองรับ key 'qty' หรือ 'quantity')
        if is_logged_in and hasattr(cardplayer, "get_cart"):
            try:
                items = cardplayer.get_cart(CURRENT_USERNAME or "") or []
                total_qty += sum(int(i.get("qty", i.get("quantity", 0)) or 0) for i in items)
            except Exception:
                pass

        # รวมกับ scratch_cart เสมอ (กันกรณี backend ช้า หรือหน้าอื่นเพิ่มมา)
        try:
            total_qty += sum(int(v) for v in scratch_cart.values())
        except Exception:
            pass

        if total_qty > 0:
            _style_cart_badge(total_qty)
        else:
            _cart_badge.place_forget()
    except Exception:
        _cart_badge.place_forget()

app.after(120, lambda: (_update_cart_badge(), position_cart_badge()))
for w in (app, TOPBAR, cart_search_box, cart_btn):
    try: w.bind("<Configure>", lambda e: position_cart_badge(), add="+")
    except: pass


def create_product_card_DB(master, p: dict):
    card = ctk.CTkFrame(master, fg_color="#FFFFFF", border_width=1, border_color="#DDDDDD", corner_radius=12)
    CARD_W, CARD_H = 220, 440
    card.configure(width=CARD_W, height=CARD_H)
    card.pack_propagate(False)

    # รูป
    img_box = ctk.CTkFrame(card, fg_color="#FAFAFA", corner_radius=8)
    img_box.pack(padx=10, pady=(10, 6))
    cover_img = make_cover_ctkimage(p.get("cover_image") or "", box_w=200, box_h=280, bg="#F5F5F5")
    img = ctk.CTkLabel(img_box, image=cover_img, text="")
    img.image = cover_img
    img.pack()

    # ชื่อ
    ctk.CTkLabel(card, text=p["name"], font=ctk.CTkFont(family="DB Adman X", size=16),
                 wraplength=200, justify="center").pack(padx=8, pady=(2, 2))

    # ราคา
    price_row = ctk.CTkFrame(card, fg_color="transparent"); price_row.pack(pady=(0, 2))
    has_promo = truthy(p.get("promo_active")) and str(p.get("promo_price") or "").strip() != ""
    if has_promo:
        ctk.CTkLabel(
            price_row, text=strike_text(fmt_price(p["price"])),
            font=ctk.CTkFont(family="DB Adman X", size=14), text_color="#9CA3AF"
        ).pack(side="left")
        ctk.CTkLabel(
        price_row, text="  →  ",
        font=ctk.CTkFont(family="DB Adman X", size=14), text_color="#6B7280"
        ).pack(side="left")
        ctk.CTkLabel(
        price_row, text=fmt_price(p["promo_price"]),
        font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"), text_color="#E11D2A"
        ).pack(side="left")
    else:
        ctk.CTkLabel(
        price_row, text=fmt_price(p["price"]),
        font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"), text_color="#0078FF"
        ).pack(side="left")

    stock_left = int(p.get("stock") or 0)
    if stock_left <= 0:
        ctk.CTkLabel(card, text="สินค้าหมด", font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
                     text_color="#FFFFFF", fg_color="#DC2626", corner_radius=6).pack(pady=(6,10))
        return card

    # จำนวน
    qty_row = ctk.CTkFrame(card, fg_color="transparent"); qty_row.pack(pady=(6,4))
    qty = tk.IntVar(value=1)
    def _sync():
        minus.configure(state=("disabled" if qty.get() <= 1 else "normal"))
        plus.configure(state=("disabled" if qty.get() >= stock_left else "normal"))
    def _inc(): 
        if qty.get() < stock_left: qty.set(qty.get()+1); _sync()
    def _dec():
        if qty.get() > 1: qty.set(qty.get()-1); _sync()

    minus = ctk.CTkButton(qty_row, text="−", width=30, height=30, command=_dec,
                          font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"))
    minus.pack(side="left", padx=2)
    ctk.CTkLabel(qty_row, textvariable=qty, width=36,
                 font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                 text_color="#111827").pack(side="left", padx=4)
    plus  = ctk.CTkButton(qty_row, text="+", width=30, height=30, command=_inc,
                          font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"))
    plus.pack(side="left", padx=2)
    _sync()

    # ปุ่มหยิบตะกร้า (กว้าง เต็ม, ไม่ยุบ)

    def _add():
        ok, msg = add_to_cart_guarded(p["id"], qty.get())
        # ถ้าเป็น guest หรือ admin: popup ถูกเด้งไปแล้วจาก add_to_cart_guarded() ไม่ต้องเด้งซ้ำ
        code = str(msg).strip().lower()
        if (not ok) and code in ("guest", "admin"):   # [FIX] กันเด้งซ้ำสำหรับ admin ด้วย
            return

        color = "#1A9F6B" if ok else "#BC0003"
        fancy_alert("ตะกร้า", (msg if isinstance(msg, str) else "OK"), "ปิด", color=color)

    ctk.CTkButton(card, text="หยิบใส่ตะกร้า",
                  height=38, width=180, fg_color="#1A9F6B", hover_color="#147d52",
                  font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                  text_color="#FFFFFF", corner_radius=8, command=_add
    ).pack(pady=(2,10))
    return card

# ===== โหลดสินค้าจาก DB เพื่อหน้า Home & Category =====
def load_recent_products_for_home(limit=8):
    try:
        return cardplayer.list_products(order_by="created_at DESC", limit=limit)
    except Exception:
        return []

def load_products_for_category(selected_cat: str | None):
    if selected_cat and selected_cat != "ทั้งหมด":
        return cardplayer.list_products(category=selected_cat, order_by="name ASC")
    return cardplayer.list_products(order_by="name ASC")

def get_all_categories_with_all():
    cats = cardplayer.list_categories()
    return ["ทั้งหมด"] + cats


# =====================[ FOOTER SECTION ]=====================
def build_footer(parent):
    FOOT_BG = "#BC0003"       
    FOOT_TEXT = "#FFFFFF"     
    FOOT_SUBTEXT = "#DDE4FF"  

    footer_frame = ctk.CTkFrame(parent, fg_color=FOOT_BG, corner_radius=0)
    footer_frame.pack(fill="x", side="bottom")

# ----- ใส่เนื้อหาใน inner grid (ขนาด fix-width ดูเป็นระเบียบ) -----
    footer_inner = ctk.CTkFrame(footer_frame, fg_color="transparent", corner_radius=0)
    footer_inner.pack(fill="x", padx=30, pady=30)

# ----- จัด grid 4 คอลัมน์: [ข้อมูลร้าน][Social][บัญชี][ติดต่อ] -----
    footer_inner.grid_columnconfigure(0, weight=1)
    footer_inner.grid_columnconfigure(1, weight=1)
    footer_inner.grid_columnconfigure(2, weight=1)
    footer_inner.grid_columnconfigure(3, weight=1)

# ----- คอลัมน์ 1 โลโก้ / เกี่ยวกับร้าน -----
    col1 = ctk.CTkFrame(footer_inner, fg_color="transparent")
    col1.grid(row=0, column=0, sticky="nw", padx=10, pady=10)

# โลโก้ร้าน (ใส่รูปโลโก้จริงถ้ามี)
    try:
        pil_logo_footer = Image.open("LOGO.png").resize((150, 150), Image.Resampling.LANCZOS) 
        logo_footer_img = ctk.CTkImage(
            light_image=pil_logo_footer, dark_image=pil_logo_footer, size=(150, 150))

        logo_label_footer = ctk.CTkLabel(col1, image=logo_footer_img, text="")
        logo_label_footer.image = logo_footer_img
        logo_label_footer.pack(anchor="w", pady=(0,2))

    except Exception as e:
        # ----- ถ้าโหลดรูปไม่ได้ ให้โชว์ข้อความชื่อร้านแทน -----
        logo_label_footer = ctk.CTkLabel(col1, text="CARD PLAYER PREMIER", font=ctk.CTkFont(family="DB Adman X", size=28, weight="bold"), text_color=FOOT_TEXT)
        logo_label_footer.pack(anchor="w", pady=(0,2))
        print("Footer logo load error:", e)

    # ชื่อร้าน
    shop_name_label = ctk.CTkLabel(col1, text="CARD PLAYER PREMIER",font=ctk.CTkFont(family="DB Adman X", size=20, weight="bold"), text_color=FOOT_TEXT)
    shop_name_label.pack(anchor="w")

    # คำอธิบายร้าน
    shop_desc_label = ctk.CTkLabel(col1,
        text=(
        "CARD PLAYER PREMIER ร่วมจำหน่ายการ์ดสะสม สติ๊กเกอร์สะสม "
        "อุปกรณ์เก็บรักษาการ์ด และอุปกรณ์อื่น ๆ\n"
        "ตัวแทนจำหน่ายการ์ดสะสมและสติ๊กเกอร์สะสม Panini อย่างเป็นทางการในประเทศไทย"),
    font=ctk.CTkFont(family="DB Adman X", size=16), text_color=FOOT_SUBTEXT, justify="left", wraplength=360)
    shop_desc_label.pack(anchor="w", pady=(4,16))

    # ----- คอลัมน์ 2 ติดตามเรา -----
    col2 = ctk.CTkFrame(footer_inner, fg_color="transparent")
    col2.grid(row=0, column=1, sticky="nw", padx=10, pady=10)

    follow_title = ctk.CTkLabel(col2, text="ติดตามเรา", font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"), text_color=FOOT_TEXT)
    follow_title.pack(anchor="w", pady=(0,8))

    # ----- โหลดไอคอนแต่ละแพลตฟอร์ม -----
    def load_icon(filename, size=(20, 20)):
        import os
        full_path = os.path.join(BASE_DIR, filename)

        try:
            pil_icon = Image.open(full_path).resize(size, Image.Resampling.LANCZOS)
        except Exception as e:
            # ถ้าโหลดไม่ได้ ให้ขึ้นสี่เหลี่ยมสีเทาแทน และพิมพ์ log ไว้ใน console
            print(f"[footer] โหลดไอคอนไม่ได้: {filename} -> {e}")
            pil_icon = Image.new("RGB", size, "#888888")

        return ctk.CTkImage(light_image=pil_icon, dark_image=pil_icon, size=size)

    icon_fb    = load_icon("icon_facebook.png",  size=(20,20))
    icon_line  = load_icon("icon_line.png",      size=(20,20))
    icon_ig    = load_icon("icon_instagram.png", size=(20,20))
    icon_yt    = load_icon("icon_youtube.png",   size=(20,20))
    icon_x     = load_icon("icon_x.png",         size=(20,20))

    socials = [
        (icon_fb,   "TinTin Tinnapop"),
        (icon_line, "@TheT1NT1N"),
        (icon_ig,   "ttiinnnnaappoopp"),
        (icon_yt,   "@TINTINCH"),
        (icon_x,    "TheT1NT1N"),
    ]

    for icon_img, handle in socials:
        row = ctk.CTkFrame(col2, fg_color="transparent")
        row.pack(anchor="w", pady=2)

        # ไอคอนซ้าย
        icon_label = ctk.CTkLabel(row, image=icon_img, text="")
        icon_label.image = icon_img
        icon_label.pack(side="left", padx=(0,8))

        # ข้อความ handle ขวา
        handle_label = ctk.CTkLabel(
            row,
            text=handle,
            font=ctk.CTkFont(family="DB Adman X", size=16),
            text_color=FOOT_SUBTEXT
        )
        handle_label.pack(side="left")


    # ----- คอลัมน์ 3 บัญชีของฉัน -----
    col3 = ctk.CTkFrame(footer_inner, fg_color="transparent")
    col3.grid(row=0, column=2, sticky="nw", padx=10, pady=10)

    acct_title = ctk.CTkLabel(
        col3,
        text="บัญชีของฉัน",
        font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
        text_color=FOOT_TEXT
    )
    acct_title.pack(anchor="w", pady=(0,8))

    acct_items = [
        "แจ้งชำระเงิน",
        "สมัครสมาชิก",
        "เข้าสู่ระบบ",
        #"วิธีการสั่งซื้อ",
        #"นโยบายการเปลี่ยนหรือคืนสินค้า",
    ]

    for item in acct_items:
        item_label = ctk.CTkLabel(
            col3,
            text=item,
            font=ctk.CTkFont(family="DB Adman X", size=16),
            text_color=FOOT_SUBTEXT
        )
        item_label.pack(anchor="w", pady=2)

    # ----- คอลัมน์ 4 ติดต่อเรา -----
    col4 = ctk.CTkFrame(footer_inner, fg_color="transparent")
    col4.grid(row=0, column=3, sticky="nw", padx=10, pady=10)

    contact_title = ctk.CTkLabel(col4, text="ติดต่อเรา", font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"), text_color=FOOT_TEXT)
    contact_title.pack(anchor="w", pady=(0,8))

    email_label = ctk.CTkLabel(col4, text="อีเมล\nTintintinnapop2548@gmail.com", font=ctk.CTkFont(family="DB Adman X", size=16), text_color=FOOT_SUBTEXT, justify="left")
    email_label.pack(anchor="w", pady=(0,10))

    tel_label = ctk.CTkLabel(col4, text="เบอร์ติดต่อ\n0925755311", font=ctk.CTkFont(family="DB Adman X", size=16), text_color=FOOT_SUBTEXT, justify="left")
    tel_label.pack(anchor="w")

    # ----- COPYRIGHT แถบล่าง -----
    copy_label = ctk.CTkLabel(footer_frame,text="Copyright @Deverlop By TINTIN.",font=ctk.CTkFont(family="DB Adman X", size=12),text_color=FOOT_TEXT)
    copy_label.pack(anchor="w", padx=45, pady=(0,20))

    spacer = ctk.CTkFrame(parent, fg_color="transparent", height=40)
    spacer.pack(fill="x")
build_footer(MAIN_SCROLL)

# =====================[ CATEGORY PAGE CONTENT ]=====================

cat_scroll_all = ctk.CTkScrollableFrame(category_frame, fg_color="#FFFFFF", corner_radius=0)
cat_scroll_all.pack(fill="both", expand=True, padx=0, pady=0)

cat_header = ctk.CTkFrame(cat_scroll_all, fg_color="#FFFFFF")
cat_header.pack(fill="x", pady=(20,10))

cat_title = ctk.CTkLabel(cat_header, text="หมวดหมู่สินค้า", font=ctk.CTkFont(family="DB Adman X", size=40, weight="bold"),text_color="#BC0003")
cat_title.pack(pady=(0,10))

cat_sub = ctk.CTkLabel(cat_header, text="เลือกหมวด / เลือกการ์ดที่คุณสนใจ", font=ctk.CTkFont(family="DB Adman X", size=20), text_color="#333333")
cat_sub.pack(pady=(0,20))

# ===== CATEGORY DROPDOWN (popup แบบเดียวกับโปรไฟล์) =====
CAT_MENU_W       = 170          # ← ปรับความกว้าง Dropdown ที่นี่
CAT_MENU_MAX_H   = 190          # ← สูงสุดของกล่อง (ถ้ารายการยาวจะเลื่อน)
CAT_ITEM_H       = 30           # ← สูงของแถวแต่ละรายการ
CAT_V_OFFSET     = 33           # ← ระยะห่างจากปุ่ม anchor ลงมา
CAT_H_MARGIN     = 12           # ← กันชนซ้าย/ขวาในขอบหน้าต่าง
CAT_PIN_MODE     = "anchor-right"  # "anchor-right" ชิดขวาปุ่ม / "anchor-left" ชิดซ้ายปุ่ม

CAT_FONT = ctk.CTkFont(family="DB Adman X", size=14, weight="bold")

cat_menu_win = {
    "w": None, "anchor": None, "wrap": None,
    "w_fixed": CAT_MENU_W, "h_fixed": CAT_MENU_MAX_H
}
_current_cat = {"name": "ทั้งหมด"}

def close_cat_menu(): 
    w = cat_menu_win.get("w") 
    if w and w.winfo_exists(): 
        w.destroy() 
    cat_menu_win.update({"w": None, "anchor": None, "wrap": None})

def reposition_cat_menu(pop, wrap, anchor_widget):
    if not (pop and wrap and anchor_widget):
        return
    try:
        app.update_idletasks()
        anchor_widget.update_idletasks()
    except Exception:
        pass

    w_fixed = CAT_MENU_W
    # ค่าความสูงจริงของคอนเทนต์ แต่จำกัดไว้ไม่เกิน CAT_MENU_MAX_H
    wrap.update_idletasks()
    req_h = wrap.winfo_reqheight()
    h_fixed = min(max(120, req_h), CAT_MENU_MAX_H)

    # ขอบหน้าต่างแอป (กันล้น)
    root_x = app.winfo_rootx()
    root_y = app.winfo_rooty()
    win_w  = app.winfo_width()
    win_h  = app.winfo_height()

    left_limit   = root_x + CAT_H_MARGIN
    right_limit  = root_x + win_w - CAT_H_MARGIN - w_fixed
    top_limit    = root_y + 2
    bottom_limit = root_y + win_h - 2

    # ตำแหน่งของปุ่ม anchor
    ax = anchor_widget.winfo_rootx()
    ay = anchor_widget.winfo_rooty()
    aw = anchor_widget.winfo_width()  or anchor_widget.winfo_reqwidth()
    ah = anchor_widget.winfo_height() or anchor_widget.winfo_reqheight()

    # จัดแนวนอน (ซ้าย/ขวาของปุ่ม ตามโหมด)
    if CAT_PIN_MODE == "anchor-left":
        x = ax
    else:  # anchor-right
        x = ax + aw - w_fixed

    # จัดแนวตั้ง: ปกติลงด้านล่าง ถ้าชนขอบล่างให้เด้งขึ้น
    y_down = ay + ah + CAT_V_OFFSET
    if y_down + h_fixed > bottom_limit:
        y = ay - h_fixed - CAT_V_OFFSET
    else:
        y = y_down

    # กันไม่ให้ล้นขอบ
    x = max(left_limit,  min(x, right_limit))
    y = max(top_limit,   min(y, bottom_limit - h_fixed))

    # ล็อกขนาดและวาง
    try:
        pop.geometry(f"{w_fixed}x{h_fixed}+{x}+{y}")
        pop.minsize(w_fixed, h_fixed)
        pop.maxsize(w_fixed, h_fixed)
    except Exception:
        pass

def build_category_dropdown(anchor_widget, on_select):
    # toggle
    if cat_menu_win["w"] is not None and cat_menu_win["anchor"] == anchor_widget:
        close_cat_menu()
        return
    else:
        close_cat_menu()  # ปิดของเดิมก่อนทุกครั้ง

    pop = ctk.CTkToplevel(app)
    pop.overrideredirect(True)
    pop.transient(app)
    pop.lift()
    pop.attributes("-topmost", True)
    pop.resizable(False, False)

    wrap = ctk.CTkFrame(
        pop,
        fg_color="#FFFFFF", corner_radius=0,
        border_width=1, border_color="#E5E7EB"
    )
    wrap.pack(fill="both", expand=True)
    wrap.pack_propagate(True)

    # พื้นที่รายการ (เลื่อน)
    area = ctk.CTkScrollableFrame(
        wrap, fg_color="#FFFFFF", corner_radius=0
    )
    area.pack(fill="both", expand=True, padx=6, pady=6)

    # สร้างรายการหมวด
    cats = get_all_categories_with_all()

    def make_row(text):
        row = ctk.CTkButton(
            area, text=text, height=CAT_ITEM_H,
            fg_color="transparent", hover_color="#F3F4F6",
            text_color="#111827", font=CAT_FONT, anchor="w",
            command=lambda: (on_select(text), close_cat_menu())
        )
        row.pack(fill="x")
        return row

    for c in cats:
        make_row(c)

    # เก็บ state และคำนวณตำแหน่ง/ขนาดจริง
    cat_menu_win.update({"w": pop, "wrap": wrap, "anchor": anchor_widget, "w_fixed": CAT_MENU_W})

    # ล็อกความกว้าง และคำนวณสูงจริง
    try:
        wrap.configure(width=CAT_MENU_W)
        wrap.update_idletasks()
    except Exception:
        pass

    # จัดตำแหน่งให้พอดีกับ anchor + ไม่ล้นขอบ
    reposition_cat_menu(pop, wrap, anchor_widget)
    def _keep_pinned(_e=None):
        try:
            reposition_cat_menu(pop, wrap, anchor_widget)
        except Exception:
            pass

    candidates = [app, TOPBAR, category_frame, manage_products_frame, cat_scroll_all]
    for _name in ("manage_products_scroll", "mp_body"):
        _obj = globals().get(_name)
        if _obj is not None:
            candidates.append(_obj)

    for w in candidates:
        try:
            w.bind("<Configure>", _keep_pinned, add="+")
        except Exception:
            pass

    # ติดตามการเลื่อนด้วยล้อเมาส์ (รวมเคส ScrollableFrame ภายใน)
    app.bind_all("<MouseWheel>", _keep_pinned, add="+")
    app.bind_all("<Button-4>", _keep_pinned, add="+")   # Linux
    app.bind_all("<Button-5>", _keep_pinned, add="+")

def on_choose_cat_topbar(name):
    # ไม่เปลี่ยนข้อความบนแท็บ  (ให้คง "หมวดหมู่สินค้า ▾")
    _current_cat["name"] = name
    show_category()              # ไปหน้าหมวดหมู่ก่อน
    rebuild_category_products()  # กรองตามหมวดที่เลือก
    close_cat_menu()             # ปิดเมนูหลังเลือก

def toggle_cat_menu_from_topbar():
    show_category()
    try:
        anchor = tabs["cats"]
    except Exception:
        return
    build_category_dropdown(anchor, on_choose_cat_topbar)

tabs["cats"].configure(command=toggle_cat_menu_from_topbar)

# รีบายนด์ปุ่มแท็บ “หมวดหมู่สินค้า ▾” ให้เปิดเมนูแทนการสลับหน้า
try:
    tabs["cats"].configure(command=toggle_cat_menu_from_topbar)
except Exception:
    pass

app.bind_all("<Button-1>", on_root_click, add="+")
app.bind_all("<Button-3>", on_root_click, add="+")

# ===== วางสินค้า (ดึงจาก DB ตามหมวดที่เลือก) =====
product_section = ctk.CTkFrame(cat_scroll_all, fg_color="#FFFFFF", corner_radius=0)
product_section.pack(fill="x", padx=30, pady=(0,40))

cat_grid = ctk.CTkFrame(product_section, fg_color="transparent")
cat_grid.pack()

def rebuild_category_products():
    """
    วางสินค้าในหน้า 'หมวดหมู่สินค้า'
    - ดูหมวดจาก _current_cat["name"]
    - ถ้ามีคำค้น → กรองสินค้าในหมวดนั้นตามคำค้น
    """
    for w in list(cat_grid.winfo_children()):
        w.destroy()

    items = load_products_for_category(_current_cat["name"])
    kw = _get_search_keyword()
    if kw:
        items = [p for p in items if _product_match_keyword(p, kw)]

    if not items:
        msg = "ไม่พบสินค้าที่ตรงกับคำค้นหา" if kw else "ยังไม่มีสินค้าในหมวดนี้"
        ctk.CTkLabel(
            cat_grid,
            text=msg,
            font=ctk.CTkFont(family="DB Adman X", size=18),
            text_color="#6B7280",
        ).grid(row=0, column=0, padx=15, pady=15, sticky="w")
        return

    COLS = 4
    for idx, p in enumerate(items):
        row = idx // COLS
        col = idx % COLS
        card = create_product_card_DB(cat_grid, p)
        card.grid(row=row, column=col, padx=15, pady=15)


rebuild_category_products()


# ----- FOOTER (อยู่ใน scroll ด้วย) -----
footer_section = ctk.CTkFrame(cat_scroll_all, fg_color="transparent")
footer_section.pack(fill="x")

build_footer(footer_section)

# =====================[ CONTACT PAGE ]=====================
# ----- SCROLL AREA หลัก -----
contact_body_scroll = ctk.CTkScrollableFrame(contact_frame, fg_color="#FFFFFF", corner_radius=0)
contact_body_scroll.pack(fill="both", expand=True)

# ----- GRID โครงสร้าง 2 คอลัมน์ -----
content_wrapper = ctk.CTkFrame(contact_body_scroll,fg_color="#FFFFFF",corner_radius=0)
content_wrapper.pack(fill="both", expand=True, padx=30, pady=(40, 40))

content_wrapper.grid_columnconfigure(0, weight=1)
content_wrapper.grid_columnconfigure(1, weight=1)

# =====================[ ข้อมูลร้าน ]=====================
left_col = ctk.CTkFrame(content_wrapper, fg_color="#FFFFFF",corner_radius=0)
left_col.grid(row=0, column=0, sticky="nsew", padx=(0,20), pady=10)

# ----- หัวข้อ "ติดต่อ CARD PLAYER PREMIER" -----
left_title = ctk.CTkLabel(left_col, text="ติดต่อ CARD PLAYER PREMIER", font=ctk.CTkFont(family="DB Adman X", size=28, weight="bold"), text_color="#BC0003")# สีแดงตัวหนังสือ
left_title.pack(anchor="w", pady=(0,10))

left_desc_text = (
    "CARD PLAYER PREMIER ตัวแทนจำหน่ายการ์ดสะสมและสติกเกอร์สะสมพกมินิในไทย "
    "นักฟุตบอลโลกสโมสรลิเวอร์พูล, แฟนการ์ด นักเตะ, การ์ดนักเตะทีมลิเวอร์ทุกยุคทุกสมัย ฯลฯ "
    "กล่องเก็บการ์ด และอุปกรณ์เสริมวัน ๆ อีกมากมาย")
left_desc = ctk.CTkLabel(left_col, text=left_desc_text, font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#333333", wraplength=500, justify="left")
left_desc.pack(anchor="w", pady=(0,20))

# ----- ช่องทางการติดต่อ -----
contact_header = ctk.CTkLabel(left_col, text="ช่องทางการติดต่อ", font=ctk.CTkFont(family="DB Adman X", size=20, weight="bold"), text_color="#000000")
contact_header.pack(anchor="w", pady=(0,10))

contact_list_frame = ctk.CTkFrame(left_col, fg_color="#FFFFFF", corner_radius=0)
contact_list_frame.pack(anchor="w", fill="x")

# ----- แถวอีเมล -----
row_email = ctk.CTkFrame(contact_list_frame, fg_color="#FFFFFF")
row_email.pack(anchor="w", fill="x", pady=(0,8))

# ----- วงกลมพื้นหลังส้ม -----
email_icon_wrap = ctk.CTkFrame(row_email, fg_color="#F67C1A", width=36, height=36, corner_radius=36)
email_icon_wrap.pack(side="left", padx=(0,8))
email_icon_wrap.pack_propagate(False)

# โหลดรูปไอคอนอีเมล
try:
    pil_email = Image.open("icon_email.png")
    pil_email = pil_email.resize((20, 20), Image.LANCZOS)

    email_ctkimg = ctk.CTkImage(light_image=pil_email, dark_image=pil_email, size=(20, 20))
except Exception as e:
    email_ctkimg = None

# แปะรูปกลางวงกลม
if email_ctkimg is not None:
    email_icon_label = ctk.CTkLabel(email_icon_wrap, image=email_ctkimg, text="")
    email_icon_label.image = email_ctkimg
else:
    email_icon_label = ctk.CTkLabel(email_icon_wrap, text="✉", font=ctk.CTkFont(size=16, weight="bold"), text_color="#FFFFFF")

email_icon_label.pack(expand=True)

# ข้อความอีเมล
email_label = ctk.CTkLabel(row_email, text="Tintintinnapop2548@gmail.com", font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#000000")
email_label.pack(side="left", padx=(0,20))

# ----- แถวโทรศัพท์ -----
row_tel = ctk.CTkFrame(contact_list_frame, fg_color="#FFFFFF")
row_tel.pack(anchor="w", fill="x", pady=(0,20))

# วงกลมพื้นหลังฟ้า
tel_icon_wrap = ctk.CTkFrame(row_tel,fg_color="#0097FF", width=36, height=36, corner_radius=36)
tel_icon_wrap.pack(side="left", padx=(0,8))
tel_icon_wrap.pack_propagate(False)

# โหลดรูปไอคอนโทร
try:
    pil_tel = Image.open("icon_call.png")
    pil_tel = pil_tel.resize((20, 20), Image.LANCZOS)

    tel_ctkimg = ctk.CTkImage(light_image=pil_tel, dark_image=pil_tel, size=(20, 20))
except Exception as e:
    tel_ctkimg = None

# แปะรูปกลางวงกลม
if tel_ctkimg is not None:
    tel_icon_label = ctk.CTkLabel(tel_icon_wrap, image=tel_ctkimg, text="")
    tel_icon_label.image = tel_ctkimg
else:
    tel_icon_label = ctk.CTkLabel(tel_icon_wrap, text="📞", font=ctk.CTkFont(size=16, weight="bold"), text_color="#FFFFFF")

tel_icon_label.pack(expand=True)

# ข้อความเบอร์
tel_label = ctk.CTkLabel(row_tel, text="0925755311", font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#000000")
tel_label.pack(side="left")

# ----- Social Media header -----
social_header = ctk.CTkLabel(left_col, text="Social Media", font=ctk.CTkFont(family="DB Adman X", size=20, weight="bold"), text_color="#000000") 
social_header.pack(anchor="w", pady=(0,10))
social_frame = ctk.CTkFrame(left_col, fg_color="#FFFFFF", corner_radius=0)
social_frame.pack(anchor="w", fill="x")


def make_social_row(parent, icon_path, handle_text, bg_color):
    row = ctk.CTkFrame(parent, fg_color="#FFFFFF")
    row.pack(anchor="w", fill="x", pady=6)

    # ----- วงกลมพื้นหลัง -----
    icon_wrapper = ctk.CTkFrame(row, fg_color=bg_color, width=36, height=36, corner_radius=36,)
    icon_wrapper.pack(side="left", padx=(0,8))
    icon_wrapper.pack_propagate(False)

    # ----- โหลดไอคอน -----
    try:
        pil_icon = Image.open(icon_path)
        pil_icon = pil_icon.resize((20, 20), Image.LANCZOS)

        icon_img = ctk.CTkImage(light_image=pil_icon, dark_image=pil_icon, size=(20, 20))
    except Exception as e:
        icon_img = None

    # ----- แปะไอคอนลงกลางวงกลม -----
    if icon_img is not None:
        icon_label = ctk.CTkLabel(icon_wrapper, image=icon_img, text="",)
        icon_label.image = icon_img  # กัน GC
    else:
        icon_label = ctk.CTkLabel(icon_wrapper, text="?", font=ctk.CTkFont(size=16, weight="bold"), text_color="#FFFFFF")

    icon_label.pack(expand=True)  # center ทั้งแนวตั้งแนวนอน

    # ----- ข้อความแฮนเดิล -----
    handle = ctk.CTkLabel(row, text=handle_text, font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#000000")
    handle.pack(side="left")


make_social_row(
    social_frame,"icon_facebook.png", "TinTin Tinnapop","#1877F2")

make_social_row(
    social_frame,"icon_instagram.png", "ttiinnnnaappoopp", "#E1306C")

make_social_row(
    social_frame,"icon_line.png", "@theT1NT1N","#00C300")

make_social_row(
    social_frame, "icon_youtube.png", "@TINTINCH", "#FF0000")

make_social_row(
    social_frame, "icon_x.png", "@theT1NT1N", "#000000")

# =====================[ ฟอร์มให้ลูกค้ากรอก ]=====================
right_col = ctk.CTkFrame(content_wrapper, fg_color="#ffffff", corner_radius=0)
right_col.grid(row=0, column=1, sticky="nsew", padx=(20,0), pady=10)

form_title = ctk.CTkLabel(right_col, text="กรอกข้อมูลเพื่อให้เราติดต่อกลับ", font=ctk.CTkFont(family="DB Adman X", size=32, weight="bold"), text_color="#BC0003")
form_title.pack(anchor="w", pady=(0,20))

img_box_right = ctk.CTkFrame(right_col, fg_color="#FFFFFF")
img_box_right.pack(fill="x", pady=(0, 16))

# ----- โหลดรูป contact (deverlop.png) -----
try:
    # ใช้ BASE_DIR ให้ชัวร์ว่าเปิดจากโฟลเดอร์เดียวกับ MainMenu.py
    contact_path = os.path.join(BASE_DIR, "deverlop.png")
    _contact_img = Image.open(contact_path)

    # ครอปให้เป็นจัตุรัส
    w, h = _contact_img.size
    side = min(w, h)
    x = (w - side) // 2
    y = (h - side) // 2
    _contact_img = _contact_img.crop((x, y, x + side, y + side))

    # ย่อให้พอดีกรอบ
    _contact_img = _contact_img.resize((360, 360), Image.LANCZOS)
except Exception as e:
    print("[contact image error]", e)
    _contact_img = Image.new("RGB", (360, 360), "#EEEEEE")

# ----- แสดงรูปบนหน้าจอ -----
_contact_ctk = ctk.CTkImage(
    light_image=_contact_img,
    dark_image=_contact_img,
    size=(360, 360)
)
contact_img_label = ctk.CTkLabel(img_box_right, image=_contact_ctk, text="")
contact_img_label.image = _contact_ctk   # กันรูปหายเพราะ GC
contact_img_label.pack()

# [ADD] แถวที่ 3: ที่อยู่
row_addr = ctk.CTkFrame(contact_list_frame, fg_color="#FFFFFF")
row_addr.pack(anchor="w", fill="x", pady=(0,8))
ctk.CTkLabel(row_addr, text="📍", width=36, font=ctk.CTkFont(size=18)).pack(side="left")
ctk.CTkLabel(row_addr, text="ที่อยู่ร้าน: Dimond Residence ห้อง 204 หมู่ 16 164/161 ถนนอดุลยาราม อำเภอเมืองขอนแก่น จ้งหวัดขอนแก่น", font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#000000").pack(side="left")

# [ADD] แถวที่ 4: เวลาเปิดทำการ
row_time = ctk.CTkFrame(contact_list_frame, fg_color="#FFFFFF")
row_time.pack(anchor="w", fill="x", pady=(0,8))
ctk.CTkLabel(row_time, text="🕒", width=36, font=ctk.CTkFont(size=18)).pack(side="left")
ctk.CTkLabel(row_time, text="เปิดทุกวัน 24 ชั่วโมง", font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#000000").pack(side="left")

# [ADD] แถวที่ 5: แผนที่/ลิงก์
MAP_URL = "https://maps.app.goo.gl/uUimQLbX8d1VXy6G9"  # ลิงก์ Google Maps ของร้าน

def open_map_link(url: str = MAP_URL):
    try:
        webbrowser.open(url)
    except Exception as e:
        # ถ้ามี fancy_alert อยู่แล้ว ใช้อันนี้แจ้งเตือน
        try:
            fancy_alert("เปิดลิงก์ไม่ได้", str(e), "ปิด", color="#BC0003")
        except Exception:
            print("เปิดลิงก์ไม่ได้:", e)

row_map = ctk.CTkFrame(contact_list_frame, fg_color="#FFFFFF")
row_map.pack(anchor="w", fill="x", pady=(0,8))

# ไอคอนแผนที่เหมือนเดิม
ctk.CTkLabel(
    row_map,
    text="🗺",
    width=36,
    font=ctk.CTkFont(size=18)
).pack(side="left")

# Label ลิงก์ที่ “คลิกได้”
map_label = ctk.CTkLabel(
    row_map,
    text="Google Maps: https://maps.app.goo.gl/uUimQLbX8d1VXy6G9",
    font=ctk.CTkFont(family="DB Adman X", size=18),
    text_color="#2563EB",          # ทำให้เป็นสีฟ้าแบบลิงก์
    wraplength=440,
    justify="left",
    cursor="hand2"                 # เมาส์เป็นรูปมือเวลาโฮเวอร์
)
map_label.pack(side="left")

# ผูก event คลิกซ้ายให้เปิดลิงก์
map_label.bind("<Button-1>", lambda e: open_map_link())

# ----- กล่องใหญ่รวมฟอร์ม -----
form_wrapper = ctk.CTkFrame(right_col, fg_color="#FFFFFF", corner_radius=0)
form_wrapper.pack(fill="x")

# ----- แถว เบอร์โทร + อีเมล (2 คอลัมน์ใน 1 แถว) -----
top_row = ctk.CTkFrame(form_wrapper, fg_color="#FFFFFF")
top_row.pack(fill="x", pady=(0,15))

# เบอร์โทร
phone_frame = ctk.CTkFrame(top_row, fg_color="#FFFFFF")
phone_frame.pack(side="left", fill="x", expand=True, padx=(0,10))

phone_label = ctk.CTkLabel(phone_frame, text="เบอร์มือถือ 10 หลัก *", font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#000000")
phone_label.pack(anchor="w", pady=(0,5))

phone_entry_row = ctk.CTkFrame(phone_frame, fg_color="#FFFFFF")
phone_entry_row.pack(fill="x")

# โหลดไอคอนโทรศัพท์
try:
    pil_phone = Image.open("icon_call2.png")
    pil_phone = pil_phone.resize((17, 17), Image.LANCZOS)
    phone_ctkimg = ctk.CTkImage(light_image=pil_phone, dark_image=pil_phone, size=(17, 17))
except Exception as e:
    phone_ctkimg = None

if phone_ctkimg is not None:
    phone_icon = ctk.CTkLabel(phone_entry_row, image=phone_ctkimg, text="", width=30 )
    phone_icon.image = phone_ctkimg
else:
    phone_icon = ctk.CTkLabel( phone_entry_row,  text="📞", font=ctk.CTkFont(size=18), width=30)

phone_icon.pack(side="left", padx=(0,6))

phone_entry = ctk.CTkEntry( phone_entry_row, placeholder_text="0925755311", font=ctk.CTkFont(family="DB Adman X", size=14), height=36, corner_radius=6)
phone_entry.pack(side="left", fill="x", expand=True)

# อีเมล
email_frame2 = ctk.CTkFrame(top_row, fg_color="#FFFFFF")
email_frame2.pack(side="left", fill="x", expand=True, padx=(10,0))

email_label2 = ctk.CTkLabel(email_frame2, text="อีเมล *", font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#000000")
email_label2.pack(anchor="w", pady=(0,5))

email_entry_row2 = ctk.CTkFrame(email_frame2, fg_color="#FFFFFF")
email_entry_row2.pack(fill="x")

# โหลดไอคอนอีเมล
try:
    pil_mail = Image.open("icon_email2.png")
    pil_mail = pil_mail.resize((20, 20), Image.LANCZOS)
    email_ctkimg = ctk.CTkImage(light_image=pil_mail, dark_image=pil_mail, size=(20, 20))
except Exception as e:
    email_ctkimg = None

if email_ctkimg is not None:
    email_icon2 = ctk.CTkLabel(email_entry_row2, image=email_ctkimg, text="", width=30)
    email_icon2.image = email_ctkimg
else:
    email_icon2 = ctk.CTkLabel(email_entry_row2, text="✉", font=ctk.CTkFont(size=18), width=30)

email_icon2.pack(side="left", padx=(0,6))

email_entry = ctk.CTkEntry(email_entry_row2, placeholder_text="example@gmail.com", font=ctk.CTkFont(family="DB Adman X", size=14), height=36, corner_radius=6)
email_entry.pack(side="left", fill="x", expand=True)

# ----- ช่องชื่อผู้ติดต่อ -----
name_label = ctk.CTkLabel(form_wrapper, text="ชื่อผู้ติดต่อ *", font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#000000")
name_label.pack(anchor="w")

name_entry = ctk.CTkEntry(form_wrapper, placeholder_text="ชื่อ", font=ctk.CTkFont(family="DB Adman X", size=14), height=36, corner_radius=6)
name_entry.pack(fill="x", pady=(5,15))

# ----- ช่องเรื่องที่จะติดต่อ -----
topic_label = ctk.CTkLabel(form_wrapper, text="เรื่องที่จะติดต่อ *", font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#000000")
topic_label.pack(anchor="w")

topic_entry = ctk.CTkEntry(form_wrapper, placeholder_text="เรื่อง", font=ctk.CTkFont(family="DB Adman X", size=14), height=36, corner_radius=6)
topic_entry.pack(fill="x", pady=(5,15))

# ----- ช่องข้อความยาว -----
msg_label = ctk.CTkLabel(form_wrapper, text="ข้อความ *", font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#000000")
msg_label.pack(anchor="w")

# สร้างกรอบรอบกล่องข้อความ
msg_outer = ctk.CTkFrame(form_wrapper, fg_color="#CCCCCC",)
msg_outer.pack(fill="x", pady=(5,20))

# ด้านในเป็นอีกเฟรมสีขาว
msg_inner = ctk.CTkFrame( msg_outer, fg_color="#FFFFFF", corner_radius=6)
msg_inner.pack(fill="both", expand=True, padx=1, pady=1)

# กล่องข้อความจริง
msg_box = ctk.CTkTextbox(msg_inner, font=ctk.CTkFont(family="DB Adman X", size=14), height=150, corner_radius=6,
     fg_color="#FFFFFF",     # พื้นหลังขาว
    text_color="#000000",
    border_width=0)
msg_box.pack(fill="both", expand=True, padx=8, pady=8)

msg_box.pack(fill="both", expand=True, padx=8, pady=8)

# ----- ฟังก์ชันส่งข้อความไปยังฐานข้อมูล -----
def _send_contact_message():
    """
    ส่งข้อความจากหน้า 'ติดต่อเรา' ไปเก็บในตาราง contact_messages
    เงื่อนไขใหม่:
      - บังคับให้กรอก 'ข้อความ' อย่างเดียว
      - เบอร์ / อีเมล ไม่กรอกได้ (จะลองดึงจากโปรไฟล์ให้เอง ถ้ามี)
    """
    global phone_entry, email_entry, name_entry, topic_entry, msg_box

    # ----- เช็คสิทธิ์ก่อน -----
    role_str = str(CURRENT_ROLE or "").strip().lower()
    if (not is_logged_in) or role_str != "user":
        fancy_alert(
            "สำหรับลูกค้าเท่านั้น",
            "กรุณาเข้าสู่ระบบด้วยบัญชีผู้ใช้ (role: user) ก่อนส่งข้อความถึงร้าน",
            "ปิด"
        )
        return

    # ----- อ่านค่าจากฟอร์ม -----
    try:
        phone = (phone_entry.get() if phone_entry is not None else "").strip()
        email = (email_entry.get() if email_entry is not None else "").strip()
        name  = (name_entry.get()  if name_entry  is not None else "").strip()
        topic = (topic_entry.get() if topic_entry is not None else "").strip()
        # ใช้ end-1c เพื่อตัด \n ท้ายสุดออก แล้วค่อย strip
        msg   = msg_box.get("1.0", "end-1c").strip()
    except Exception as e:
        print("[contact] read widgets error:", e)
        fancy_alert("ผิดพลาด", "ไม่สามารถอ่านข้อมูลจากฟอร์มได้", "ปิด")
        return

    print("[contact DEBUG raw]", repr(phone), repr(email), repr(msg))

    # ----- ดึงโปรไฟล์ (ไว้เป็นข้อมูลสำรอง) -----
    try:
        prof = cardplayer.get_user_profile(CURRENT_USERNAME or "") or {}
    except Exception as e:
        print("[contact] get_user_profile error:", e)
        prof = {}

    # ถ้าเว้นเบอร์/อีเมลในฟอร์ม แต่ในโปรไฟล์มี → ใช้จากโปรไฟล์แทน
    if not phone:
        phone = (prof.get("phone") or "").strip()
    if not email:
        email = (prof.get("email") or "").strip()

    # ถ้าชื่อว่าง ใช้ชื่อจากโปรไฟล์ หรือ username หรือคำว่า "ลูกค้า"
    if not name:
        name = (prof.get("full_name")
                or prof.get("name")
                or (CURRENT_USERNAME or "ลูกค้า")).strip() or "ลูกค้า"

    # ถ้าเรื่องว่าง ให้เติมให้เอง
    if not topic:
        topic = "ติดต่อจากหน้าฟอร์ม"

    # ----- เงื่อนไขบังคับ: ต้องมี 'ข้อความ' -----
    if not msg:
        fancy_alert(
            "กรอกข้อความไม่ครบ",
            "กรุณากรอกข้อความที่ต้องการติดต่อร้าน",
            "ปิด"
        )
        return

    # ----- ตรวจสอบเบอร์ (ถ้ามี) -----
    phone_digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if phone and len(phone_digits) < 9:
        fancy_alert(
            "เบอร์ไม่ถูกต้อง",
            "กรุณาใส่เบอร์มือถือให้ถูกต้อง (อย่างน้อย 9 หลัก)\n"
            "หรือปล่อยว่าง ถ้าไม่ต้องการให้ติดต่อกลับทางโทรศัพท์",
            "ปิด"
        )
        return

    # ----- ตรวจสอบความตรงกับโปรไฟล์ (ถ้ามีข้อมูลทั้งสองฝั่ง) -----
    db_phone = (prof.get("phone") or "").strip()
    db_email = (prof.get("email") or "").strip()

    norm_db_phone = "".join(ch for ch in db_phone if ch.isdigit())
    norm_in_phone = phone_digits

    mismatch = False
    # เช็คเฉพาะกรณีที่มีข้อมูลทั้งสองข้างเท่านั้น
    if norm_db_phone and norm_in_phone and norm_db_phone != norm_in_phone:
        mismatch = True
    if db_email and email and db_email.lower() != email.lower():
        mismatch = True

    if mismatch:
        fancy_alert(
            "ข้อมูลไม่ตรงกับโปรไฟล์",
            "เบอร์มือถือหรืออีเมลที่กรอก ไม่ตรงกับข้อมูลลูกค้าในระบบ\n"
            "กรุณาเช็คในหน้าโปรไฟล์ให้ตรงก่อน แล้วลองใหม่อีกครั้ง",
            "ปิด"
        )
        return

    # ----- บันทึกลงฐานข้อมูล contact_messages -----
    try:
        cardplayer.insert_contact_message(
            CURRENT_USERNAME or "",
            name,
            phone or db_phone or "",
            email or db_email or "",
            topic,
            msg,
        )
    except Exception as e:
        print("[contact] insert_contact_message error:", e)
        fancy_alert("ผิดพลาด", f"ไม่สามารถบันทึกข้อความได้\n{e}", "ปิด")
        return

    # ----- เคลียร์ฟอร์มหลังส่งสำเร็จ -----
    try:
        phone_entry.delete(0, "end")
        email_entry.delete(0, "end")
        name_entry.delete(0, "end")
        topic_entry.delete(0, "end")
        msg_box.delete("1.0", "end")
    except Exception as e:
        print("[contact] clear form error:", e)

    fancy_alert(
        "ส่งข้อความเรียบร้อย",
        "ระบบบันทึกข้อความของคุณแล้ว ขอบคุณที่ติดต่อเรา",
        "ปิด"
    )
    
# ----- ปุ่มส่งข้อความ -----
send_btn = ctk.CTkButton(
    form_wrapper,
    text="ส่งข้อความ",
    font=ctk.CTkFont(family="DB Adman X", size=20, weight="bold"),
    fg_color="#1A9F6B",
    hover_color="#147d52",
    text_color="white",
    height=44,
    corner_radius=8,
    command=_send_contact_message,
)
send_btn.pack(pady=(0,10), anchor="center")

# ถ้าไม่ใช่ role user ให้ปิดการแก้ไขฟอร์มทั้งหมด
if str(CURRENT_ROLE or "").strip().lower() != "user":
    try:
        phone_entry.configure(state="disabled")
        email_entry.configure(state="disabled")
        name_entry.configure(state="disabled")
        topic_entry.configure(state="disabled")
        msg_box.configure(state="disabled")
        send_btn.configure(state="disabled", fg_color="#9CA3AF", hover_color="#9CA3AF")
    except Exception as _e:
        print("[contact] disable form for non-user:", _e)

# =====================[ POPUP: ข้อความจากลูกค้า ]=====================
class ContactMessagesPopup(ctk.CTkToplevel):
    def __init__(self, master=None):
        super().__init__(master or app)
        self.title("ข้อความจากลูกค้า")
        self.geometry("900x600")
        self.configure(fg_color="#FFFFFF")

        header = ctk.CTkLabel(
            self,
            text="ข้อความจากลูกค้า",
            font=ctk.CTkFont(family="DB Adman X", size=26, weight="bold"),
            text_color="#BC0003",
        )
        header.pack(anchor="w", padx=24, pady=(16, 4))

        sub = ctk.CTkLabel(
            self,
            text="ข้อความที่ลูกค้าส่งมาจากหน้า 'ติดต่อเรา'",
            font=ctk.CTkFont(family="DB Adman X", size=16),
            text_color="#6B7280",
        )
        sub.pack(anchor="w", padx=24, pady=(0, 8))

        body = ctk.CTkScrollableFrame(self, fg_color="#F3F4F6", corner_radius=0)
        body.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        try:
            msgs = cardplayer.list_contact_messages() or []
        except Exception as e:
            print("[contact_messages] list_contact_messages error:", e)
            ctk.CTkLabel(
                body,
                text=f"ไม่สามารถโหลดข้อความได้\n{e}",
                text_color="#DC2626",
            ).pack(pady=20)
            return

        if not msgs:
            ctk.CTkLabel(
                body,
                text="ยังไม่มีข้อความจากลูกค้า",
                text_color="#6B7280",
                font=ctk.CTkFont(family="DB Adman X", size=16),
            ).pack(pady=20)
            return

        for m in msgs:
            card = ctk.CTkFrame(body, fg_color="#FFFFFF", corner_radius=10)
            card.pack(fill="x", padx=6, pady=6)

            top = ctk.CTkFrame(card, fg_color="#FFFFFF")
            top.pack(fill="x", padx=12, pady=(8, 4))

            title = f"{m.get('name') or '-'} ({m.get('username') or '-'})"
            contact_line = f"โทร: {m.get('phone') or '-'}   อีเมล: {m.get('email') or '-'}"

            ctk.CTkLabel(
                top,
                text=title,
                font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
                text_color="#111827",
            ).pack(anchor="w")
            ctk.CTkLabel(
                top,
                text=contact_line,
                font=ctk.CTkFont(family="DB Adman X", size=14),
                text_color="#4B5563",
            ).pack(anchor="w", pady=(0, 2))
            ctk.CTkLabel(
                top,
                text=f"เรื่อง: {m.get('subject') or '-'}",
                font=ctk.CTkFont(family="DB Adman X", size=14),
                text_color="#111827",
            ).pack(anchor="w")

            ctk.CTkLabel(
                card,
                text=m.get("message") or "-",
                wraplength=820,
                justify="left",
                anchor="w",
                font=ctk.CTkFont(family="DB Adman X", size=14),
                text_color="#374151",
            ).pack(fill="x", padx=12, pady=(4, 6))

            ts = m.get("created_at") or ""
            ctk.CTkLabel(
                card,
                text=f"ส่งเมื่อ: {ts}",
                font=ctk.CTkFont(family="DB Adman X", size=12),
                text_color="#9CA3AF",
            ).pack(anchor="e", padx=12, pady=(0, 8))

# ----- footer สำหรับหน้า CONTACT -----
build_footer(contact_body_scroll)

# =====================[ CLUB PAGE CONTENT (สโมสรลิเวอร์พูล) ]=====================
try:
    import webview  # pywebview (optional)
    _HAS_WEBVIEW = True
except Exception:
    _HAS_WEBVIEW = False

club_scroll = ctk.CTkScrollableFrame(club_frame, fg_color="#FFFFFF", corner_radius=0)
club_scroll.pack(fill="both", expand=True)

club_header = ctk.CTkFrame(club_scroll, fg_color="#FFFFFF")
club_header.pack(fill="x", pady=(20,10))

club_title = ctk.CTkLabel(club_header, text="สโมสรลิเวอร์พูล", font=ctk.CTkFont(family="DB Adman X", size=40, weight="bold"), text_color="#BC0003")
club_title.pack(pady=(0,10))

club_sub = ctk.CTkLabel(club_header, text="ข่าว, ตารางแข่ง, นักเตะ, และความเคลื่อนไหวจาก Liverpool FC", font=ctk.CTkFont(family="DB Adman X", size=20),text_color="#333333")
club_sub.pack(pady=(0,20))

club_embed_box = ctk.CTkFrame(club_scroll, fg_color="#EEEEEE", corner_radius=6)
club_embed_box.pack(fill="x", padx=30, pady=(0,20))

club_embed_label = ctk.CTkLabel(club_embed_box, text="Liverpool FC Official Website", font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"), text_color="#000000")
club_embed_label.pack(padx=20, pady=20, anchor="w")

# กล่องดำ = ที่เราจะฝัง webview ลง
browser_holder = ctk.CTkFrame(club_scroll, fg_color="#000000", corner_radius=6, width=1100,height=650)
browser_holder.pack(fill="both", expand=True, padx=30, pady=(0,30))
browser_holder.pack_propagate(False)

loading_label = ctk.CTkLabel(browser_holder, text="กำลังโหลด Liverpool FC ...", font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#FFFFFF")
loading_label.pack(expand=True)

# footer ด้านล่างหน้า club
build_footer(club_scroll)

# ----- webview logic -----
webview_window = {"w": None}

def start_webview_in_holder():
    if not _HAS_WEBVIEW:
        # ไม่มี pywebview ก็ข้ามไป ใช้เปิดด้วยเบราว์เซอร์แทน
        webbrowser.open("https://www.liverpoolfc.com/th")
        return
    hwnd = browser_holder.winfo_id()
    if webview_window["w"] is None:
        webview_window["w"] = webview.create_window(
            title="Liverpool FC",
            url="https://www.liverpoolfc.com/th",
            width=1100,
            height=650,
            resizable=True,
            frameless=True,
            confirm_close=False,
            easy_drag=False,
            parent=hwnd
        )
        webview.start()

def embed_liverpool_into_frame():
    try:
        loading_label.destroy()
    except:
        pass
    if _HAS_WEBVIEW:
        start_webview_in_holder()
        done_msg = ctk.CTkLabel(
            browser_holder,
            text="ฝังหน้า Liverpool FC ไว้ในกรอบแล้ว (pywebview)",
            font=ctk.CTkFont(family="DB Adman X", size=18),
            text_color="#FFFFFF"
        )
        done_msg.pack(expand=True, pady=10)
    else:
        webbrowser.open("https://www.liverpoolfc.com/th")
        done_msg = ctk.CTkLabel(
            browser_holder,
            text="ได้เปิดเว็บไซต์ Liverpool FC ในเบราว์เซอร์ให้แล้วครับ",
            font=ctk.CTkFont(family="DB Adman X", size=18),
            text_color="#FFFFFF"
        )
        done_msg.pack(expand=True, pady=10)

# =====================[ PROFILE PAGE ]=====================

# ----- แจ้งเตือนแบบโมดัลถ้ามีข้อผิดพลาด -----
def fancy_alert(title_text: str, body_text: str, ok_text: str = "ตกลง", color="#BC0003"):
    win = ctk.CTkToplevel(app)
    win.title(title_text)
    win.geometry("360x200")
    win.resizable(False, False)
    win.grab_set()

    header = ctk.CTkFrame(win, fg_color=color, corner_radius=0, height=60)
    header.pack(fill="x", side="top")
    header.pack_propagate(False)

    ctk.CTkLabel(header, text=title_text, font=ctk.CTkFont(family="DB Adman X", size=24, weight="bold"), text_color="#FFFFFF"
    ).pack(side="left", padx=20, pady=10)

    body = ctk.CTkFrame(win, fg_color="#FFFFFF")
    body.pack(fill="both", expand=True)

    ctk.CTkLabel(body, text=body_text, font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#000000", wraplength=300, justify="left"
    ).pack(padx=20, pady=(20, 10), anchor="w")

    ctk.CTkButton( body, text=ok_text, font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"), fg_color="#1A9F6B", hover_color="#147d52", text_color="#FFFFFF", corner_radius=8, command=win.destroy
    ).pack(pady=(10, 20))


# Theme / State
PROFILE_RED = "#BC0003"
PROFILE_BG  = "#FFFFFF"
PROFILE_TEXT_MAIN = "#000000"
PROFILE_SUB = "#555555"
PROFILE_BORDER = "#DDDDDD"
PROFILE_BTN_SAVE = "#1A9F6B"
PROFILE_BTN_SAVE_H = "#147d52"
PROFILE_BTN_CANCEL = "#9CA3AF"
PROFILE_BTN_CANCEL_H = "#6B7280"

profile_edit_mode = {"on": False}

# ----- Layout หลักของหน้าโปรไฟล์ -----
profile_scroll = ctk.CTkScrollableFrame(profile_frame, fg_color=PROFILE_BG, corner_radius=0)
profile_scroll.pack(fill="both", expand=True)

profile_header = ctk.CTkFrame(profile_scroll, fg_color="#FFFFFF", corner_radius=0, height=88)
profile_header.pack(fill="x")
profile_header.pack_propagate(False)

ctk.CTkLabel(profile_header, text="โปรไฟล์", font=ctk.CTkFont(family="DB Adman X", size=44, weight="bold"), text_color=PROFILE_RED
).pack(anchor="w", padx=30, pady=20)

profile_content = ctk.CTkFrame(profile_scroll, fg_color=PROFILE_BG, corner_radius=0)
profile_content.pack(fill="both", expand=True, padx=30, pady=30)
profile_content.grid_columnconfigure(0, weight=0)   # ซ้าย (avatar card)
profile_content.grid_columnconfigure(1, weight=1)   # ขวา (ฟอร์มข้อมูล)

# ----- ด้านซ้าย Avatar Card -----
AVATAR_BOX = 260
avatar_card = ctk.CTkFrame(profile_content, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color=PROFILE_BORDER)
avatar_card.grid(row=0, column=0, sticky="n", padx=(0, 20), pady=(0, 20))
avatar_card.grid_propagate(True)

avatar_preview_wrap = ctk.CTkFrame(avatar_card, fg_color="#F3F4F6", corner_radius=12, width=AVATAR_BOX, height=AVATAR_BOX)
avatar_preview_wrap.pack(padx=20, pady=(20, 28))
avatar_preview_wrap.pack_propagate(False)

# ที่เก็บรูปปัจจุบัน
try:
    profile_image_data
except NameError:
    profile_image_data = {"img": None}

# placeholder รูปว่าง
_placeholder_ctk = None
try:
    _placeholder_img = Image.new("RGB", (AVATAR_BOX, AVATAR_BOX), "#CCCCCC")
    _placeholder_ctk = ctk.CTkImage(
        light_image=_placeholder_img, dark_image=_placeholder_img, size=(AVATAR_BOX, AVATAR_BOX)
    )
except Exception:
    pass

avatar_img_label = ctk.CTkLabel(avatar_preview_wrap, text="ไม่มีรูป", image=_placeholder_ctk, text_color="#000000", font=ctk.CTkFont(family="DB Adman X", size=16))
avatar_img_label.pack(expand=True)

# ----- แสดงรูปเป็นสี่เหลี่ยมจัตุรัสขนาด AVATAR_BOX และเก็บลง profile_image_data -----
def refresh_avatar_preview(pil_img: Image.Image | None):
    BOX = AVATAR_BOX
    if pil_img is None:
        placeholder = Image.new("RGBA", (BOX, BOX), "#F3F4F6")
        ctkimg = ctk.CTkImage(light_image=placeholder, dark_image=placeholder, size=(BOX, BOX))
        avatar_img_label.configure(image=ctkimg, text="ไม่มีรูป")
        avatar_img_label.image = ctkimg
        profile_image_data["img"] = None
        return

    w, h = pil_img.size
    side = min(w, h)
    left = (w - side) // 2
    top  = (h - side) // 2
    square = pil_img.crop((left, top, left + side, top + side))
    final_img = square.resize((BOX, BOX), Image.LANCZOS)

    ctkimg = ctk.CTkImage(light_image=final_img, dark_image=final_img, size=(BOX, BOX))
    avatar_img_label.configure(image=ctkimg, text="")
    avatar_img_label.image = ctkimg
    profile_image_data["img"] = final_img

# ----- บันทึกรูปลงโฟลเดอร์ avatars/<username>.png และอัปเดตพาธใน DB -----
def persist_avatar_image(pil_img):
    if CURRENT_USERNAME is None:
        fancy_alert("ยังไม่ได้เข้าสู่ระบบ", "กรุณาเข้าสู่ระบบก่อนเปลี่ยนรูปโปรไฟล์", "ปิด", color=PROFILE_RED)
        return False

    try:
        avatars_dir = os.path.join(BASE_DIR, "avatars")
        os.makedirs(avatars_dir, exist_ok=True)
        save_path = os.path.join(avatars_dir, f"{CURRENT_USERNAME}.png")
        pil_img.save(save_path, "PNG")

        ok, msg = cardplayer.update_profile_fields(CURRENT_USERNAME, avatar_path=save_path)
        if not ok:
            fancy_alert("บันทึกพาธรูปไม่สำเร็จ", msg, "ปิด", color=PROFILE_RED)
            return False
        return True
    except Exception as e:
        fancy_alert("บันทึกรูปไม่สำเร็จ", str(e), "ปิด", color=PROFILE_RED)
        return False
    
# ----- Helper จัดกึ่งกลาง Toplevel -----
if "center_modal" not in globals():
    def center_modal(win, width, height):
        # ป้องกัน error ถ้า win ถูกปิดไปแล้วหรือยังไม่พร้อม
        try:
            if not win or not hasattr(win, "winfo_exists") or not win.winfo_exists():
                return
            win.update_idletasks()
            W = int(width); H = int(height)
            win.geometry(f"{W}x{H}")
            sw = win.winfo_screenwidth()
            sh = win.winfo_screenheight()
            x  = max(0, (sw - W) // 2)
            y  = max(0, (sh - H) // 2)
            # ใช้ after(0) เผื่อบางระบบ wm ยัง set geometry ไม่เสร็จ
            try:
                win.geometry(f"{W}x{H}+{x}+{y}")
            except Exception:
                win.after(0, lambda: win.geometry(f"{W}x{H}+{x}+{y}"))
        except Exception:
            # กันเคส TclError: bad window path name ถ้าหน้าต่างถูก destroy พอดี
            pass

# ----- Popup ครอปภาพ (ย้าย ปรับขนาด สี่เหลี่ยมจัตุรัส) -----
def open_cropper(pil_img: Image.Image, source: str = "upload"):
    win = ctk.CTkToplevel(app)
    win.title("ครอปรูปโปรไฟล์")
    win.resizable(False, False)
    win.grab_set()
    win.transient(app)
    win.configure(fg_color="#FFFFFF")

    sh = win.winfo_screenheight()
    MOD_W = 840
    MOD_H = max(620, min(800, sh - 120))
    scale_modal = MOD_H / 800.0
    VIEW_W = 720
    VIEW_H = max(360, int(460 * scale_modal))
    PREVIEW_SIZE = max(160, int(min(AVATAR_BOX, 220 * scale_modal)))
    center_modal(win, MOD_W, MOD_H)

    header = ctk.CTkFrame(win, fg_color="transparent")
    header.pack(fill="x", padx=20, pady=(16, 4))
    ctk.CTkLabel(header, text="รูปโปรไฟล์", text_color=PROFILE_RED, font=ctk.CTkFont(family="DB Adman X", size=28, weight="bold")
    ).pack()
    ctk.CTkLabel(header, text="เลื่อน = ย้าย | Score nouse/+/− = ขยาย/ย่อ | Shift+ลากขึ้น/ลง = ปรับขนาด | Enter = ยืนยัน", text_color=PROFILE_SUB, font=ctk.CTkFont(family="DB Adman X", size=16)
    ).pack(pady=(4, 0))

    canvas = tk.Canvas(win, width=VIEW_W, height=VIEW_H, highlightthickness=0, bg="#0F172A")
    canvas.pack(padx=20, pady=(8, 6))

    img_w, img_h = pil_img.size
    scale_img = min(VIEW_W / img_w, VIEW_H / img_h)
    disp_w, disp_h = max(1, int(img_w * scale_img)), max(1, int(img_h * scale_img))
    img_disp = pil_img.resize((disp_w, disp_h), Image.LANCZOS)
    tk_img = ImageTk.PhotoImage(img_disp)
    off_x, off_y = (VIEW_W - disp_w)//2, (VIEW_H - disp_h)//2
    canvas.create_image(off_x, off_y, anchor="nw", image=tk_img)
    canvas._img = tk_img  # กัน GC

    # เงาพื้นที่นอกกรอบ
    def _shade_rect(*args, **kwargs):
        try:
            return canvas.create_rectangle(*args, **kwargs)
        except tk.TclError:
            kwargs.pop("stipple", None)
            return canvas.create_rectangle(*args, **kwargs)

    # สถานะกรอบครอป
    MAX_SIDE = min(disp_w, disp_h)
    MIN_SIDE = max(80, int(MAX_SIDE * 0.18))
    init_side = int(MAX_SIDE * 0.72)
    state = {
        "cx": off_x + disp_w / 2.0, "cy": off_y + disp_h / 2.0,
        "side": max(MIN_SIDE, min(MAX_SIDE, init_side)),
        "dragging": False, "resizing": False, "ox": 0, "oy": 0, "last_y": 0
    }

    rect_id = canvas.create_rectangle(0, 0, 0, 0, outline="#22C55E", width=3)
    grid_lines = {
        "v1": canvas.create_line(0,0,0,0, fill="#E5E7EB", width=2),
        "v2": canvas.create_line(0,0,0,0, fill="#E5E7EB", width=2),
        "h1": canvas.create_line(0,0,0,0, fill="#E5E7EB", width=2),
        "h2": canvas.create_line(0,0,0,0, fill="#E5E7EB", width=2),
    }
    shade = {
        "top":    _shade_rect(0,0,0,0, fill="#000000", stipple="gray25", outline=""),
        "bottom": _shade_rect(0,0,0,0, fill="#000000", stipple="gray25", outline=""),
        "left":   _shade_rect(0,0,0,0, fill="#000000", stipple="gray25", outline=""),
        "right":  _shade_rect(0,0,0,0, fill="#000000", stipple="gray25", outline=""),
    }

    def apply_rect():
        # อัปเดตพิกัดกรอบจาก (cx, cy, side) พร้อม clamp ไม่ให้ออกนอกภาพ
        s = state["side"]; cx, cy = state["cx"], state["cy"]
        x1, y1 = cx - s/2, cy - s/2
        x2, y2 = cx + s/2, cy + s/2

        if x1 < off_x:          x2 += (off_x - x1); x1 = off_x
        if y1 < off_y:          y2 += (off_y - y1); y1 = off_y
        if x2 > off_x + disp_w: x1 -= (x2 - (off_x + disp_w)); x2 = off_x + disp_w
        if y2 > off_y + disp_h: y1 -= (y2 - (off_y + disp_h)); y2 = off_y + disp_h

        state["cx"], state["cy"] = (x1 + x2)/2.0, (y1 + y2)/2.0
        canvas.coords(rect_id, x1, y1, x2, y2)

        # กริด 3×3
        w, h = x2 - x1, y2 - y1
        vx1, vx2 = x1 + w/3, x1 + 2*w/3
        hy1, hy2 = y1 + h/3, y1 + 2*h/3
        canvas.coords(grid_lines["v1"], vx1, y1, vx1, y2)
        canvas.coords(grid_lines["v2"], vx2, y1, vx2, y2)
        canvas.coords(grid_lines["h1"], x1, hy1, x2, hy1)
        canvas.coords(grid_lines["h2"], x1, hy2, x2, hy2)

        # เงารอบกรอบ
        canvas.coords(shade["top"],    off_x, off_y, off_x+disp_w, y1)
        canvas.coords(shade["bottom"], off_x, y2,    off_x+disp_w, off_y+disp_h)
        canvas.coords(shade["left"],   off_x, y1,    x1,           y2)
        canvas.coords(shade["right"],  x2,    y1,    off_x+disp_w, y2)

    def resize_side(delta):
        ns = max(MIN_SIDE, min(MAX_SIDE, state["side"] + delta))
        if ns != state["side"]:
            state["side"] = ns
            apply_rect()
            update_preview_from_rect()

    apply_rect()

    # พรีวิวสด
    preview_frame = ctk.CTkFrame(win, fg_color="#FFFFFF")
    preview_frame.pack(padx=20, pady=(0, 4))
    ctk.CTkLabel(
        preview_frame, text="พรีวิวผลลัพธ์ (ขนาดจริง)",
        text_color=PROFILE_SUB, font=ctk.CTkFont(family="DB Adman X", size=16)
    ).pack()
    preview_box = ctk.CTkFrame(preview_frame, fg_color="#F3F4F6", corner_radius=12,
                               width=PREVIEW_SIZE, height=PREVIEW_SIZE)
    preview_box.pack(pady=(6, 0))
    preview_box.pack_propagate(False)
    preview_label = ctk.CTkLabel(preview_box, text="")
    preview_label.pack(expand=True)

    def update_preview_from_rect():
        x1, y1, x2, y2 = canvas.coords(rect_id)
        crop_left   = int((x1 - off_x) / scale_img)
        crop_top    = int((y1 - off_y) / scale_img)
        crop_right  = int((x2 - off_x) / scale_img)
        crop_bottom = int((y2 - off_y) / scale_img)
        crop_left   = max(0, min(img_w, crop_left))
        crop_top    = max(0, min(img_h, crop_top))
        crop_right  = max(0, min(img_w, crop_right))
        crop_bottom = max(0, min(img_h, crop_bottom))
        if crop_right - crop_left < 2 or crop_bottom - crop_top < 2:
            return
        cropped = pil_img.crop((crop_left, crop_top, crop_right, crop_bottom))
        thumb = cropped.resize((PREVIEW_SIZE, PREVIEW_SIZE), Image.LANCZOS)
        cimg = ctk.CTkImage(light_image=thumb, dark_image=thumb, size=(PREVIEW_SIZE, PREVIEW_SIZE))
        preview_label.configure(image=cimg, text="")
        preview_label.image = cimg

    update_preview_from_rect()

    # อีเวนต์เมาส์ คีย์บอร์ด
    def inside_rect(x, y):
        x1, y1, x2, y2 = canvas.coords(rect_id)
        return x1 <= x <= x2 and y1 <= y <= y2

    def on_down(e):
        if inside_rect(e.x, e.y):
            state["dragging"] = True
            state["ox"], state["oy"] = e.x, e.y

    def on_move(e):
        if not state["dragging"] or state["resizing"]:
            return
        dx, dy = e.x - state["ox"], e.y - state["oy"]
        state["ox"], state["oy"] = e.x, e.y
        state["cx"] += dx
        state["cy"] += dy
        apply_rect()
        update_preview_from_rect()

    def on_up(e):
        state["dragging"] = False

    # Resize Shift+ลากแนวตั้ง
    def on_resize_down(e):
        if not inside_rect(e.x, e.y):
            return "break"
        state["resizing"] = True
        state["last_y"] = e.y
        return "break"

    def on_resize_move(e):
        if not state["resizing"]:
            return "break"
        dy = e.y - state["last_y"]
        state["last_y"] = e.y
        resize_side(dy * 2)
        return "break"

    def on_resize_up(e):
        state["resizing"] = False
        return "break"

    # Resize ล้อเมาส์ / ปุ่ม + -
    def on_wheel(e):              resize_side( 20 if getattr(e, "delta", 0) > 0 else -20)
    def on_wheel_up_linux(e):     resize_side(+20)
    def on_wheel_down_linux(e):   resize_side(-20)
    def on_key_plus(e):           resize_side(+20)
    def on_key_minus(e):          resize_side(-20)

    canvas.bind("<ButtonPress-1>", on_down)
    canvas.bind("<B1-Motion>", on_move)
    canvas.bind("<ButtonRelease-1>", on_up)
    canvas.bind("<Shift-ButtonPress-1>", on_resize_down)
    canvas.bind("<Shift-B1-Motion>", on_resize_move)
    canvas.bind("<Shift-ButtonRelease-1>", on_resize_up)
    canvas.bind("<MouseWheel>", on_wheel)
    canvas.bind("<Button-4>", on_wheel_up_linux)     # Linux
    canvas.bind("<Button-5>", on_wheel_down_linux)   # Linux
    win.bind("<Key-plus>", on_key_plus)
    win.bind("<Key-equal>", on_key_plus)  # ปุ่ม = ก็ขยาย
    win.bind("<Key-minus>", on_key_minus)

    # ปุ่มล่าง
    btn_row = ctk.CTkFrame(win, fg_color="transparent")
    btn_row.pack(side="bottom", fill="x", padx=20, pady=(10, 12))
    mid = ctk.CTkFrame(btn_row, fg_color="transparent"); mid.pack()

    def do_cancel(*_): win.destroy()

    def do_confirm(*_):
        x1, y1, x2, y2 = canvas.coords(rect_id)
        crop_left   = int((x1 - off_x) / scale_img)
        crop_top    = int((y1 - off_y) / scale_img)
        crop_right  = int((x2 - off_x) / scale_img)
        crop_bottom = int((y2 - off_y) / scale_img)
        cropped = pil_img.crop((crop_left, crop_top, crop_right, crop_bottom))
        refresh_avatar_preview(cropped)
        persist_avatar_image(cropped)
        fancy_alert("สำเร็จ", "อัปโหลดและตั้งค่ารูปโปรไฟล์เรียบร้อย" if source == "upload"
            else "ตั้งค่ารูปโปรไฟล์จากกล้องเรียบร้อย",
            "โอเค", color="#1A9F6B")
        win.after(0, win.destroy)

    ctk.CTkButton(mid, text="ยกเลิก", height=40, fg_color="#FFFFFF", hover_color="#F3F4F6",  border_width=1, border_color="#E5E7EB", text_color="#374151", corner_radius=12, font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"), command=do_cancel
    ).pack(side="left", padx=8)

    ctk.CTkButton(mid, text="✓ ยืนยัน", height=40, fg_color="#1A9F6B", hover_color="#147d52", text_color="#FFFFFF", corner_radius=12, font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"), command=do_confirm
    ).pack(side="left", padx=8)

    win.bind("<Escape>", do_cancel)
    win.bind("<Return>", do_confirm)


# ----- Popup กล้อง (lazy import cv2 + error handling) -----
def open_camera_popup():
    # นำเข้าเฉพาะตอนใช้ เพื่อลด dependency ตอนรันหน้าอื่น
    try:
        import cv2
    except ImportError:
        fancy_alert("ไม่พบโมดูล", "ระบบต้องการ OpenCV (cv2) เพื่อใช้กล้อง", "ปิด", color=PROFILE_RED)
        return

    MOD_W, MOD_H = 840, 690
    VIEW_W, VIEW_H = 720, 460

    win = ctk.CTkToplevel(app)
    win.title("ถ่ายภาพจากกล้อง")
    win.resizable(False, False)
    win.grab_set()
    win.transient(app)
    win.configure(fg_color="#FFFFFF")
    center_modal(win, MOD_W, MOD_H)

    header = ctk.CTkFrame(win, fg_color="transparent")
    header.pack(fill="x", padx=20, pady=(18, 6))
    ctk.CTkLabel(header, text="ถ่ายภาพจากกล้อง", text_color=PROFILE_RED, font=ctk.CTkFont(family="DB Adman X", size=28, weight="bold")
    ).pack()
    ctk.CTkLabel(header, text="โปรดถ่ายรูปโปรไฟล์ให้เห็นหน้าชัดเจน แล้วกด ‘ถ่ายภาพ’ เพื่อตั้งค่ารูปโปรไฟล์", text_color=PROFILE_SUB, font=ctk.CTkFont(family="DB Adman X", size=16)
    ).pack(pady=(4, 0))

    video_wrap = ctk.CTkFrame(win, fg_color="#FFFFFF", corner_radius=12)
    video_wrap.pack(padx=20, pady=(10, 8))
    video_label = tk.Label(video_wrap, bg="#FFFFFF", bd=0, highlightthickness=0)
    video_label.pack(padx=0, pady=0)

    cap = cv2.VideoCapture(0)
    if not cap or not cap.isOpened():
        win.destroy()
        fancy_alert("ไม่พบกล้อง", "ไม่สามารถเข้าถึงกล้องได้\nตรวจสอบกล้องหรือสิทธิ์การใช้งาน", "เข้าใจแล้ว", color=PROFILE_RED)
        return

    running = {"flag": True}

    def update_frame():
        if not running["flag"]:
            return
        ret, frame = cap.read()
        if not ret:
            video_label.config(text="ไม่พบกล้อง"); return
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        disp = Image.fromarray(frame_rgb)
        disp.thumbnail((VIEW_W, VIEW_H), Image.LANCZOS)
        imgtk = ImageTk.PhotoImage(disp)
        video_label.imgtk = imgtk
        video_label.configure(image=imgtk)
        win.after(30, update_frame)

    def shutdown(*_):
        running["flag"] = False
        try: cap.release()
        except: pass
        win.after(0, win.destroy)

    def shoot_then_crop(*_):
        ret, frame = cap.read()
        if not ret:
            fancy_alert("ถ่ายภาพไม่สำเร็จ", "ไม่สามารถถ่ายภาพจากกล้องได้", "ปิด", color=PROFILE_RED)
            return
        running["flag"] = False
        cap.release()
        win.after(0, win.destroy)
        pil_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        open_cropper(pil_img, source="camera")

    # ปุ่มล่าง
    btn_row = ctk.CTkFrame(win, fg_color="transparent")
    btn_row.pack(fill="x", padx=20, pady=(10, 14))
    mid = ctk.CTkFrame(btn_row, fg_color="transparent"); mid.pack()

    ctk.CTkButton(mid, text="ยกเลิก", height=40, fg_color="#FFFFFF", hover_color="#F3F4F6", border_width=1, border_color="#E5E7EB", text_color="#374151", corner_radius=12, font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
        command=shutdown
    ).pack(side="left", padx=8)

    ctk.CTkButton( mid, text="📷 ถ่ายภาพ", height=40, fg_color="#1A9F6B", hover_color="#147d52", text_color="#FFFFFF", corner_radius=12, font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
        command=shoot_then_crop
    ).pack(side="left", padx=8)

    win.protocol("WM_DELETE_WINDOW", shutdown)
    win.bind("<Escape>", shutdown)
    win.bind("<space>", shoot_then_crop)
    update_frame()


# ----- ปุ่มอัปโหลดรูป / ถ่ายรูป -----
avatar_btns = ctk.CTkFrame(avatar_card, fg_color="#FFFFFF")
avatar_btns.pack(padx=20, pady=(0, 24), fill="x")

def choose_avatar_file():
    # lazy import ป้องกัน NameError เมื่อโมดูลนี้ถูกรีใช้ที่อื่น
    from tkinter import filedialog as _fd
    path = _fd.askopenfilename(
        title="เลือกไฟล์รูปโปรไฟล์",
        filetypes=[("Image Files", "*.png *.jpg *.jpeg ")]
    )
    if not path:
        return
    try:
        pil_img = Image.open(path)
        open_cropper(pil_img, source="upload")
    except Exception as e:
        print("โหลดรูปไม่ได้:", e)
        fancy_alert("อัปโหลดไม่สำเร็จ", "ไม่สามารถโหลดรูปนี้ได้\nกรุณาลองไฟล์อื่น", "โอเค", color=PROFILE_RED)

ctk.CTkButton( avatar_btns, text="อัปโหลดรูป", font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"), fg_color=PROFILE_BTN_SAVE, hover_color=PROFILE_BTN_SAVE_H, text_color="#FFFFFF", corner_radius=8,
    command=choose_avatar_file
).pack(fill="x", pady=(0, 10))

ctk.CTkButton(avatar_btns, text="ถ่ายจากกล้อง",font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"), fg_color=PROFILE_BTN_SAVE, hover_color=PROFILE_BTN_SAVE_H, text_color="#FFFFFF", corner_radius=8,
    command=open_camera_popup
).pack(fill="x")


# ----- ด้านขวา ข้อมูลผู้ใช้ -----
info_card = ctk.CTkFrame(profile_content, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color=PROFILE_BORDER)
info_card.grid(row=0, column=1, sticky="nsew", pady=(0, 20))
info_card.grid_columnconfigure(0, weight=1)

ctk.CTkLabel(info_card, text="ข้อมูลผู้ใช้", font=ctk.CTkFont(family="DB Adman X", size=28, weight="bold"),text_color=PROFILE_RED).pack(anchor="w", padx=20, pady=(20, 10))

ctk.CTkLabel(info_card, text="แก้ไขข้อมูลการติดต่อและที่อยู่จัดส่งของคุณ", font=ctk.CTkFont(family="DB Adman X", size=16), text_color=PROFILE_SUB).pack(anchor="w", padx=20, pady=(0, 20))

form_area = ctk.CTkFrame(info_card, fg_color="#FFFFFF")
form_area.pack(fill="x", padx=20, pady=(0, 20))

def make_field(parent, label_text, placeholder):
    row = ctk.CTkFrame(parent, fg_color="#FFFFFF"); row.pack(fill="x", pady=(0, 15))
    ctk.CTkLabel(row, text=label_text, font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"), text_color=PROFILE_TEXT_MAIN, anchor="w").pack(anchor="w")
    ent = ctk.CTkEntry(row, placeholder_text=placeholder,font=ctk.CTkFont(family="DB Adman X", size=14), height=40, corner_radius=8, border_width=1, border_color=PROFILE_BORDER, fg_color="#FFFFFF", text_color="#000000")
    ent.pack(fill="x", pady=(5, 0))
    return ent

username_entry = make_field(form_area, "ชื่อผู้ใช้ (Username)", "tintin_hero17")
email_entry    = make_field(form_area, "อีเมล", "example@gmail.com")
phone_entry_pf = make_field(form_area, "เบอร์โทร", "")

LOCK_GRAY = "#9CA3AF"
def lock_account_fields():
    username_entry.configure(state="disabled", text_color=LOCK_GRAY, border_color="#E5E7EB")
    email_entry.configure(state="disabled", text_color=LOCK_GRAY, border_color="#E5E7EB")

addr_row = ctk.CTkFrame(form_area, fg_color="#FFFFFF"); addr_row.pack(fill="x", pady=(0, 15))
ctk.CTkLabel(addr_row, text="ที่อยู่จัดส่ง", font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),text_color=PROFILE_TEXT_MAIN, anchor="w"
).pack(anchor="w")

addr_outer = ctk.CTkFrame(addr_row, fg_color="#CCCCCC", corner_radius=8); addr_outer.pack(fill="x", pady=(5, 0))
addr_inner = ctk.CTkFrame(addr_outer, fg_color="#FFFFFF", corner_radius=8); addr_inner.pack(fill="both", expand=True, padx=1, pady=1)
addr_box = ctk.CTkTextbox(addr_inner, font=ctk.CTkFont(family="DB Adman X", size=14), height=100, corner_radius=8, fg_color="#FFFFFF", text_color="#000000", border_width=0)
addr_box.pack(fill="both", expand=True, padx=8, pady=8)

action_row = ctk.CTkFrame(info_card, fg_color="#FFFFFF"); action_row.pack(fill="x", padx=20, pady=(0, 20))

def enable_edit_mode():
    profile_edit_mode["on"] = True
    phone_entry_pf.configure(state="normal", text_color=PROFILE_TEXT_MAIN, border_color=PROFILE_BORDER)
    addr_box.configure(state="normal")
    lock_account_fields()
    save_btn.configure(state="normal", fg_color=PROFILE_BTN_SAVE, hover_color=PROFILE_BTN_SAVE_H, text_color="#FFFFFF")
    cancel_btn.configure(state="normal", fg_color=PROFILE_BTN_CANCEL, hover_color=PROFILE_BTN_CANCEL_H, text_color="#FFFFFF")

def disable_edit_mode():
    profile_edit_mode["on"] = False
    phone_entry_pf.configure(state="disabled")
    addr_box.configure(state="disabled")
    lock_account_fields()
    save_btn.configure(state="disabled", fg_color="#9CA3AF", hover_color="#9CA3AF", text_color="#FFFFFF")
    cancel_btn.configure(state="disabled", fg_color="#9CA3AF", hover_color="#9CA3AF", text_color="#FFFFFF")

ctk.CTkButton(action_row, text="แก้ไขข้อมูล", font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"), fg_color=PROFILE_RED, hover_color="#8f0002", text_color="#FFFFFF", corner_radius=8,
    command=enable_edit_mode
).pack(side="left", padx=(0, 10), pady=(10, 0))

def save_profile():
    if CURRENT_USERNAME is None:
        fancy_alert("ยังไม่ได้เข้าสู่ระบบ", "กรุณาเข้าสู่ระบบก่อนบันทึกข้อมูล", "ปิด", color=PROFILE_RED)
        return

    phone = (phone_entry_pf.get() or "").strip()
    address = (addr_box.get("1.0", "end") or "").strip()

    ok, msg = cardplayer.update_profile_fields(
        CURRENT_USERNAME,
        phone=phone,
        address=address
    )

    if ok:
        disable_edit_mode()
        fancy_alert("บันทึกแล้ว", "อัปเดตข้อมูลสำเร็จ", "เยี่ยมเลย", color="#1A9F6B")
    else:
        fancy_alert("บันทึกไม่สำเร็จ", msg, "ปิด", color=PROFILE_RED)


save_btn = ctk.CTkButton(action_row, text="บันทึก", font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"), fg_color=PROFILE_BTN_SAVE, hover_color=PROFILE_BTN_SAVE_H, text_color="#FFFFFF", corner_radius=8,
    command=save_profile
); save_btn.pack(side="left", padx=(0, 10), pady=(10, 0))

def cancel_edit(): disable_edit_mode()

cancel_btn = ctk.CTkButton(action_row, text="ยกเลิก", font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"), fg_color=PROFILE_BTN_CANCEL, hover_color=PROFILE_BTN_CANCEL_H, text_color="#FFFFFF", corner_radius=8,
    command=cancel_edit
); cancel_btn.pack(side="left", pady=(10, 0))

# ===== โหลดข้อมูลจากฐานข้อมูลตาม CURRENT_USERNAME =========================
def load_profile_data():
    if CURRENT_USERNAME is None:
        username_entry.delete(0, "end"); username_entry.insert(0, "guest")
        email_entry.delete(0, "end");    email_entry.insert(0, "ยังไม่ได้เข้าสู่ระบบ")
        phone_entry_pf.delete(0, "end"); phone_entry_pf.insert(0, "")
        addr_box.delete("1.0", "end");   addr_box.insert("1.0", "")
        refresh_avatar_preview(None)
        lock_account_fields()
        return

    data = cardplayer.get_user_profile(CURRENT_USERNAME)
    if data is None:
        username_entry.delete(0, "end"); username_entry.insert(0, CURRENT_USERNAME)
        email_entry.delete(0, "end");    email_entry.insert(0, "(ไม่พบอีเมล)")
        phone_entry_pf.delete(0, "end"); phone_entry_pf.insert(0, "")
        addr_box.delete("1.0", "end");   addr_box.insert("1.0", "")
        refresh_avatar_preview(None)
        fancy_alert("ข้อมูลไม่ครบ", "ไม่พบข้อมูลผู้ใช้ในฐานข้อมูล หรืออาจถูกลบ", "ปิด", color=PROFILE_RED)
        return

    username_entry.delete(0, "end"); username_entry.insert(0, data.get("username",""))
    email_entry.delete(0, "end");    email_entry.insert(0, data.get("email",""))
    phone_entry_pf.delete(0, "end"); phone_entry_pf.insert(0, data.get("phone","") or "")
    addr_box.delete("1.0", "end");   addr_box.insert("1.0", data.get("address","") or "")

    ap = data.get("avatar_path")
    if ap and os.path.exists(ap):
        try:
            pil = Image.open(ap)
            refresh_avatar_preview(pil)
        except Exception:
            refresh_avatar_preview(None)
    else:
        alt = find_user_avatar_path(CURRENT_USERNAME)
        if alt and os.path.exists(alt):
            try:
                pil = Image.open(alt)
                refresh_avatar_preview(pil)
            except Exception:
                refresh_avatar_preview(None)
        else:
            refresh_avatar_preview(None)

    lock_account_fields()

# =====================[ ORDER HISTORY PAGE ]=====================
def _canon_status(s: str) -> str:
    """
    คืนค่าสถานะแบบมาตรฐาน เพื่อรวมคำพ้อง/สะกดต่างกันให้เป็นค่ากลาง
    - 'ส่งสินค้าสำเร็จ', 'จัดส่งสำเร็จ', 'ส่งสำเร็จ', 'ส่งแล้ว' -> 'จัดส่งสำเร็จ'
    - 'กำลังจัดส่ง' -> 'กำลังจัดส่ง'
    - 'จัดส่งสินค้า' -> 'จัดส่งสินค้า'
    - 'รอตรวจสอบ', 'รอการตรวจสอบ' -> 'รอการตรวจสอบ'
    - มีคำว่า 'ยกเลิก' -> 'ยกเลิกสินค้า'
    """
    s0 = (s or "").strip()
    s1 = s0.replace(" ", "").lower()
    if "ยกเลิก" in s1:
        return "ยกเลิกสินค้า"
    if ("สำเร็จ" in s1) or ("ส่งแล้ว" in s1):
        return "จัดส่งสำเร็จ"
    if "จัดส่งสินค้า" in s0:
        return "จัดส่งสินค้า"
    if "จัดส่ง" in s1:
        return "กำลังจัดส่ง"
    if ("รอตรวจ" in s1) or ("รอการตรวจ" in s1):
        return "รอการตรวจสอบ"
    return s0 or "—"

def _status_colors(canon: str):
    """
    คืนค่า (bg, fg) สำหรับป้ายสถานะ
    """
    m = {
        "รอการตรวจสอบ": ("#FEF3C7", "#92400E"),   # เหลืองอ่อน/น้ำตาล
        "กำลังจัดส่ง":   ("#DBEAFE", "#1E40AF"),   # ฟ้าอ่อน/น้ำเงิน
        "จัดส่งสินค้า":   ("#EDE9FE", "#5B21B6"),   # ม่วงอ่อน/ม่วงเข้ม
        "จัดส่งสำเร็จ":  ("#DCFCE7", "#166534"),   # เขียวอ่อน/เขียว
        "ยกเลิกสินค้า":  ("#FEE2E2", "#991B1B"),   # แดงอ่อน/แดงเข้ม
        "—":            ("#E5E7EB", "#374151"),   # เทา
    }
    return m.get(canon, ("#E5E7EB", "#374151"))

def _status_badge(parent, text):
    canon = _canon_status(text)
    bg, fg = _status_colors(canon)
    lbl = ctk.CTkLabel(
        parent, text=canon, fg_color=bg, text_color=fg,
        corner_radius=8, height=24, padx=10,
        font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold")
    )
    return lbl
# ======================================================================
RECEIPTS_DIR = os.path.join(BASE_DIR, "receipts")
os.makedirs(RECEIPTS_DIR, exist_ok=True)

SHOP = {
    "name": "CARD PLAYER PREMIER",
    "title": "ใบเสร็จรับเงิน (RECEIPT)",
    "addr_line_1": "164/161 ถนนอดุลยาราม อำเภอเมืองขอนแก่น จังหวัดขอนแก่น 40000",
    "addr_line_2": "โทร 092-575-5311  •  อีเมล tintintinnapop2548@gmail.com",
    "logo": os.path.join(BASE_DIR, "LOGO.png"),
}

# ฟอนต์ภาษาไทย (รวมศูนย์ไว้ที่เดียว) + alias ให้โค้ดเดิมใช้ได้
def _get_th_font(size=24):
    win_fonts = [
        r"C:\Windows\Fonts\THSarabunNew.ttf",
        r"C:\Windows\Fonts\THSarabun.ttf",
        r"C:\Windows\Fonts\Sarabun-Regular.ttf",
        r"C:\Windows\Fonts\LeelawUI.ttf",
        r"C:\Windows\Fonts\Tahoma.ttf",
        r"C:\Windows\Fonts\arialuni.ttf",
        r"C:\Windows\Fonts\Arial Unicode.ttf",
    ]
    local_fonts = [
        os.path.join(BASE_DIR, "THSarabunNew.ttf"),
        os.path.join(BASE_DIR, "Sarabun-Regular.ttf"),
        os.path.join(BASE_DIR, "DB Adman X.ttf"),
        os.path.join(BASE_DIR, "DB Adum.ttf"),
    ]
    for path in local_fonts + win_fonts:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()

# back-compat: ถ้าโค้ดเดิมเรียก _load_font_try() ให้วิ่งมาที่ตัวนี้
_load_font_try = _get_th_font

def _baht(v):
    try:
        return f"฿ {float(v):,.2f}"
    except:
        return str(v)

def _addr_one_line(addr: dict) -> str:
    if not addr: return "-"
    parts = [
        addr.get("address", ""),
        addr.get("subdistrict",""),
        addr.get("district",""),
        addr.get("province",""),
        addr.get("postcode",""),
    ]
    return " ".join([p for p in parts if str(p).strip()])

def _open_file(filepath: str):
    try:
        if sys.platform.startswith("win"):
            os.startfile(filepath)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", filepath])
        else:
            subprocess.Popen(["xdg-open", filepath])
    except Exception:
        # สำรองด้วย webbrowser
        webbrowser.open("file://" + os.path.abspath(filepath), new=2)

def generate_receipt_pdf(order: dict) -> str:
    """
    order: dict จาก list_user_orders()
      คาดหวัง key: id, username, address, items, subtotal, vat, total, status, created_at
    คืน path ของใบเสร็จ PDF (ถ้าบันทึก PDF ไม่ได้จะ fallback เป็น PNG)
    """
    # ขนาด A4 ที่ 300 DPI
    W, H = 2480, 3508
    margin_x = 140
    y = 120

    # พื้นหลังขาว
    bg = Image.new("RGB", (W, H), "white")
    d  = ImageDraw.Draw(bg)

    # ฟอนต์
    f_h1    = _get_th_font(64)
    f_h2    = _get_th_font(40)
    f_n     = _get_th_font(32)
    f_small = _get_th_font(28)

    # โลโก้
    if os.path.exists(SHOP["logo"]):
        try:
            logo = Image.open(SHOP["logo"]).convert("RGBA")
            nh = 160
            ratio = nh / max(1, logo.height)
            logo = logo.resize((int(logo.width * ratio), nh), Image.Resampling.LANCZOS)
            bg.paste(logo, (margin_x, y), logo)
        except Exception:
            pass

    # ชื่อร้าน + หัวข้อ
    d.text((margin_x + 200, y), SHOP["name"], font=f_h1, fill=(0,0,0))
    y += 90
    d.text((margin_x + 200, y), SHOP["title"], font=f_h2, fill=(0,0,0))
    y += 70

    # ที่อยู่/ติดต่อ
    d.text((margin_x, y), SHOP["addr_line_1"], font=f_n, fill=(15,15,15)); y += 40
    d.text((margin_x, y), SHOP["addr_line_2"], font=f_n, fill=(15,15,15)); y += 50

    # เส้นคั่น
    d.line((margin_x, y, W - margin_x, y), fill=(200,200,200), width=3); y += 30

    # ข้อมูลลูกค้า/ออเดอร์
    oid        = order.get("id")
    created_at = (order.get("created_at") or "").replace("T", " ").replace("Z", "")
    username   = order.get("username") or "-"
    try:
        prof = cardplayer.get_user_profile(username) or {}
    except Exception:
        prof = {}
    email = prof.get("email","-")

    phone   = (order.get("address") or {}).get("phone") or prof.get("phone","-")
    addr_one = _addr_one_line(order.get("address"))

    d.text((margin_x, y), f"หมายเลขออเดอร์: {oid}", font=f_n, fill=(0,0,0)); y += 38
    d.text((margin_x, y), f"วันที่สั่งซื้อและเวลา: {created_at}", font=f_n, fill=(0,0,0)); y += 38
    d.text((margin_x, y), f"ชื่อลูกค้า: {username}", font=f_n, fill=(0,0,0)); y += 38
    d.text((margin_x, y), f"Email: {email}", font=f_n, fill=(0,0,0)); y += 38
    d.text((margin_x, y), f"เบอร์โทร: {phone}", font=f_n, fill=(0,0,0)); y += 38
    d.text((margin_x, y), f"ที่อยู่: {addr_one}", font=f_n, fill=(0,0,0)); y += 52

    # เส้นคั่น
    d.line((margin_x, y, W - margin_x, y), fill=(200,200,200), width=3); y += 24

    # หัวตาราง
    col_x = [margin_x, margin_x+80, margin_x+880, margin_x+1150, margin_x+1430]  # ลำดับ, รายการ, จำนวน, ราคา/ชิ้น, รวม
    heads = ["ลำดับ","รายการสินค้า","จำนวน","ราคาต่อชิ้น","รวม"]
    for i, htxt in enumerate(heads):
        d.text((col_x[i], y), htxt, font=_get_th_font(34), fill=(0,0,0))
    y += 42
    d.line((margin_x, y, W - margin_x, y), fill=(30,30,30), width=2); y += 10

    # รายการสินค้า
    items = order.get("items") or []
    line_h = 40
    for idx, it in enumerate(items, start=1):
        name = it.get("name", f"สินค้า #{it.get('product_id')}")
        qty  = int(it.get("qty", 0) or 0)
        unit = float(it.get("unit_price", 0) or 0.0)
        tot  = qty * unit

        d.text((col_x[0], y), str(idx),    font=f_n, fill=(0,0,0))
        d.text((col_x[1], y), str(name),   font=f_n, fill=(0,0,0))
        d.text((col_x[2], y), str(qty),    font=f_n, fill=(0,0,0))
        d.text((col_x[3], y), _baht(unit), font=f_n, fill=(0,0,0))
        d.text((col_x[4], y), _baht(tot),  font=f_n, fill=(0,0,0))
        y += line_h
        if y > H - 600:  # กันข้อความล้นหน้า (เวอร์ชันง่าย, ไม่แยกหลายหน้า)
            break

    y += 18
    d.line((margin_x, y, W - margin_x, y), fill=(200,200,200), width=2); y += 18

    # สรุปยอด
    subtotal = order.get("subtotal")
    vat      = order.get("vat")
    total    = order.get("total")
    if subtotal is None or vat is None or total is None:
        subtotal = sum((float(it.get("unit_price",0) or 0.0) * int(it.get("qty",0) or 0)) for it in items)
        vat = round(subtotal * 0.07, 2)
        total = subtotal + vat

    sx = W - margin_x - 700
    d.text((sx, y), "ยอดรวมสินค้า:",           font=f_n,          fill=(0,0,0)); d.text((sx+420, y), _baht(subtotal), font=f_n,          fill=(0,0,0)); y += 38
    d.text((sx, y), "ภาษีมูลค่าเพิ่ม 7% (VAT):", font=f_n,        fill=(0,0,0)); d.text((sx+420, y), _baht(vat),      font=f_n,          fill=(0,0,0)); y += 38
    d.text((sx, y), "ยอดชำระรวม:",              font=_get_th_font(40), fill=(0,0,0)); d.text((sx+420, y), _baht(total),   font=_get_th_font(40), fill=(0,0,0))

    # บันทึกไฟล์
    out_path = os.path.join(RECEIPTS_DIR, f"receipt_{oid}.pdf")
    try:
        bg.save(out_path, "PDF", resolution=300.0)
    except Exception:
        # fallback เป็น PNG ถ้าเซฟ PDF ไม่ได้
        out_path = os.path.join(RECEIPTS_DIR, f"receipt_{oid}.png")
        bg.save(out_path, "PNG")
    return out_path

def open_receipt_for_order(order_id: int):
    """โหลดออเดอร์ของผู้ใช้ปัจจุบัน -> สร้างใบเสร็จ -> เปิดไฟล์"""
    try:
        if not is_logged_in:
            fancy_alert("ใบเสร็จ", "กรุณาเข้าสู่ระบบก่อน", "ปิด", color="#BC0003")
            return
        orders = cardplayer.list_user_orders(CURRENT_USERNAME or "") or []
        target = None
        for od in orders:
            if int(od.get("id")) == int(order_id):
                target = od; break
        if not target:
            fancy_alert("ใบเสร็จ", f"ไม่พบออเดอร์ #{order_id}", "ปิด", color="#BC0003")
            return
        pdf_path = generate_receipt_pdf(target)
        _open_file(pdf_path)
    except Exception as e:
        fancy_alert("ใบเสร็จ", f"ผิดพลาด: {e}", "ปิด", color="#BC0003")

# alias ให้ปุ่มเดิมที่เรียก open_receipt_for(...) ใช้งานได้ทันที
def open_receipt_for(order_id: int):
    return open_receipt_for_order(order_id)

def rebuild_order_history():
    # ล้างของเดิม
    for w in list(order_history_frame.winfo_children()):
        w.destroy()

    header = ctk.CTkFrame(order_history_frame, fg_color="#FFFFFF", corner_radius=0, height=80)
    header.pack(fill="x"); header.pack_propagate(False)
    ctk.CTkLabel(header, text="ประวัติการสั่งซื้อ", text_color="#BC0003",
                 font=ctk.CTkFont(family="DB Adman X", size=40, weight="bold")).pack(side="left", padx=30, pady=16)

    body = ctk.CTkScrollableFrame(order_history_frame, fg_color="#FFFFFF", corner_radius=0)
    body.pack(fill="both", expand=True, padx=30, pady=(0,30))

    if not is_logged_in:
        ctk.CTkLabel(body, text="กรุณาเข้าสู่ระบบเพื่อดูประวัติการสั่งซื้อ",
                     font=ctk.CTkFont(family="DB Adman X", size=20), text_color="#6B7280").pack(pady=40)
        return

    try:
        orders = cardplayer.list_user_orders(CURRENT_USERNAME or "") or []
    except Exception:
        orders = []

    if not orders:
        ctk.CTkLabel(body, text="ยังไม่มีรายการสั่งซื้อ",
                     font=ctk.CTkFont(family="DB Adman X", size=20), text_color="#6B7280").pack(pady=40)
        return

    def _status_color(s: str) -> str:
        s2 = (s or "").strip()
        if "ยกเลิก" in s2: return "#DC2626"
        if is_delivery_success(s2): return "#16A34A"
        if "กำลังจัดส่ง" in s2: return "#2563EB"
        return "#111827"

    for od in orders:
        card = ctk.CTkFrame(body, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color="#E5E7EB")
        card.pack(fill="x", pady=8)

        top = ctk.CTkFrame(card, fg_color="#FFFFFF"); top.pack(fill="x", padx=16, pady=12)

        # ซ้าย: หมายเลข + วันที่
        left = ctk.CTkFrame(top, fg_color="#FFFFFF"); left.pack(side="left", padx=6)
        ctk.CTkLabel(left, text=f"คำสั่งซื้อ #{od['id']}",
                     font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(left, text=f"วันที่: {od.get('created_at','')}",
                     font=ctk.CTkFont(family="DB Adman X", size=14), text_color="#6B7280").pack(anchor="w")

        # กลาง: ยอด
        mid = ctk.CTkFrame(top, fg_color="#FFFFFF"); mid.pack(side="left", padx=20)
        ctk.CTkLabel(mid, text=f"รวมสุทธิ: ฿ {float(od.get('total',0) or 0):,.2f}",
                     font=ctk.CTkFont(family="DB Adman X", size=18)).pack(anchor="w")

        # ขวา: สถานะ + ปุ่ม
        # ขวา: สถานะ + ปุ่ม
        right = ctk.CTkFrame(top, fg_color="#FFFFFF")
        right.pack(side="right", padx=6)

        st = str(od.get("status", "")).strip()

        # แสดงสถานะเฉพาะกรณี "ส่งสินค้าสำเร็จ" เท่านั้น
        if is_delivery_success(st):
            ctk.CTkLabel(
                right,
                text=st,
                text_color=_status_color(st),  # จะเป็นสีเขียวตามเดิม
                font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold")
            ).pack(anchor="e")

        btn_row = ctk.CTkFrame(right, fg_color="#FFFFFF")
        btn_row.pack(anchor="e", pady=(6, 0))

        # ปุ่มดูสลิป (ถ้ามี)
        sp = (od.get("slip_path") or "").strip()
        if sp and os.path.exists(sp):
            b1 = ctk.CTkButton(btn_row, text="ดูสลิป", width=90, height=32,
                               fg_color="#E5E7EB", hover_color="#D1D5DB", text_color="#111827",
                               font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
                               corner_radius=8, command=lambda p=sp: _open_image_popup(p, title="สลิปที่อัปโหลด"))
            b1.pack(side="left", padx=4)

        # ปุ่มใบเสร็จ: โชว์เมื่อ “สำเร็จ”
        if is_delivery_success(st):
            b2 = ctk.CTkButton(btn_row, text="ใบเสร็จ", width=100, height=32,
                               fg_color="#1A9F6B", hover_color="#147d52", text_color="#FFFFFF",
                               font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
                               corner_radius=8, command=lambda oid=od['id']: open_receipt_for(oid))
            b2.pack(side="left", padx=4)

        # แสดงรายการย่อ
        items_box = ctk.CTkFrame(card, fg_color="#FAFAFA", corner_radius=8)
        items_box.pack(fill="x", padx=16, pady=(0,12))
        for i, it in enumerate(od.get("items") or [], start=1):
            line = ctk.CTkFrame(items_box, fg_color="transparent")
            line.pack(fill="x", padx=10, pady=4)
            ctk.CTkLabel(line, text=f"{i}. {it.get('name','')}",
                         font=ctk.CTkFont(family="DB Adman X", size=14)).pack(side="left")
            ctk.CTkLabel(line, text=f"x{int(it.get('qty',0))}  ฿ {float(it.get('unit_price',0)):,.2f}",
                         font=ctk.CTkFont(family="DB Adman X", size=14), text_color="#6B7280").pack(side="right")

# =====================[ FOLLOW PAGE (ติดตามสินค้า) ]=====================
follow_scroll = ctk.CTkScrollableFrame(follow_frame, fg_color="#FFFFFF", corner_radius=0)
follow_scroll.pack(fill="both", expand=True)

follow_header = ctk.CTkFrame(follow_scroll, fg_color="#FFFFFF", corner_radius=0, height=88)
follow_header.pack(fill="x")
follow_header.pack_propagate(False)

follow_title = ctk.CTkLabel(
    follow_header,
    text="ติดตามสินค้า",
    font=ctk.CTkFont(family="DB Adman X", size=44, weight="bold"),
    text_color="#BC0003"
)
follow_title.pack(anchor="w", padx=30, pady=20)

# พื้นที่ว่าง (placeholder)
follow_body = ctk.CTkFrame(follow_scroll, fg_color="#FFFFFF", corner_radius=0)
follow_body.pack(fill="both", expand=True, padx=30, pady=(0,30))

def rebuild_follow_page():
    # ล้างของเดิมในหน้า ติดตามสินค้า
    for w in list(follow_body.winfo_children()):
        w.destroy()

    # ถ้ายังไม่ได้ล็อกอิน
    if not is_logged_in:
        ctk.CTkLabel(
            follow_body,
            text="กรุณาเข้าสู่ระบบเพื่อดูการติดตามสินค้า",
            font=ctk.CTkFont(family="DB Adman X", size=20),
            text_color="#6B7280",
        ).pack(pady=40)
        return

    # ดึงคำสั่งซื้อของ user จาก cardplayer
    try:
        orders = cardplayer.list_user_orders(CURRENT_USERNAME or "") or []
    except Exception:
        orders = []

    # เลือกเฉพาะคำสั่งซื้อที่ยังไม่ 'ส่งสินค้าสำเร็จ'
    active_orders = []
    for od in orders:
        st = str(od.get("status", "")).strip()
        if is_delivery_success(st):
            # ถ้าส่งสินค้าสำเร็จแล้ว ไม่ต้องโชว์ในหน้าติดตามสินค้า
            continue
        active_orders.append(od)

    if not active_orders:
        ctk.CTkLabel(
            follow_body,
            text="ยังไม่มีคำสั่งซื้อที่กำลังดำเนินการ",
            font=ctk.CTkFont(family="DB Adman X", size=20),
            text_color="#6B7280",
        ).pack(pady=40)
        return

    # ฟังก์ชันช่วยเลือกสีสถานะ
    def _status_color(s: str) -> str:
        s2 = (s or "").strip()
        if "ยกเลิก" in s2:
            return "#DC2626"   # แดง
        if is_delivery_success(s2):
            return "#16A34A"   # เขียว
        if "กำลังจัดส่ง" in s2:
            return "#2563EB"   # น้ำเงิน
        return "#111827"       # ดำเข้ม

    # วาดการ์ดคำสั่งซื้อทีละอัน
    for od in active_orders:
        card = ctk.CTkFrame(
            follow_body,
            fg_color="#FFFFFF",
            corner_radius=12,
            border_width=1,
            border_color="#E5E7EB"
        )
        card.pack(fill="x", pady=8)

        top = ctk.CTkFrame(card, fg_color="#FFFFFF")
        top.pack(fill="x", padx=16, pady=12)

        # ซ้าย: หมายเลขคำสั่งซื้อ + วันที่
        left = ctk.CTkFrame(top, fg_color="#FFFFFF")
        left.pack(side="left", padx=6)
        ctk.CTkLabel(
            left,
            text=f"คำสั่งซื้อ #{od['id']}",
            font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            left,
            text=f"วันที่: {od.get('created_at','')}",
            font=ctk.CTkFont(family="DB Adman X", size=14),
            text_color="#6B7280",
        ).pack(anchor="w")

        # กลาง: ยอดรวมสุทธิ
        mid = ctk.CTkFrame(top, fg_color="#FFFFFF")
        mid.pack(side="left", padx=20)
        ctk.CTkLabel(
            mid,
            text=f"รวมสุทธิ: ฿ {float(od.get('total',0) or 0):,.2f}",
            font=ctk.CTkFont(family="DB Adman X", size=18),
        ).pack(anchor="w")

        # ขวา: สถานะปัจจุบัน
        right = ctk.CTkFrame(top, fg_color="#FFFFFF")
        right.pack(side="right", padx=6)

        st = str(od.get("status", ""))
        ctk.CTkLabel(
            right,
            text=st,
            text_color=_status_color(st),
            font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
        ).pack(anchor="e")

        # แสดงรายการสินค้าในออเดอร์: ชื่อสินค้า / จำนวน / ราคาต่อชิ้น
        items_box = ctk.CTkFrame(card, fg_color="#FAFAFA", corner_radius=8)
        items_box.pack(fill="x", padx=16, pady=(0, 12))

        for i, it in enumerate(od.get("items") or [], start=1):
            line = ctk.CTkFrame(items_box, fg_color="transparent")
            line.pack(fill="x", padx=10, pady=4)

            ctk.CTkLabel(
                line,
                text=f"{i}. {it.get('name','')}",
                font=ctk.CTkFont(family="DB Adman X", size=14),
            ).pack(side="left")

            ctk.CTkLabel(
                line,
                text=f"x{int(it.get('qty',0))}  ฿ {float(it.get('unit_price',0)):,.2f}",
                font=ctk.CTkFont(family="DB Adman X", size=14),
                text_color="#6B7280",
            ).pack(side="right")

# =====================[ ORDERS ADMIN PAGE ]=====================  ### <<<
orders_admin_scroll = ctk.CTkScrollableFrame(orders_admin_frame, fg_color="#FFFFFF", corner_radius=0)
orders_admin_scroll.pack(fill="both", expand=True)

orders_admin_header = ctk.CTkFrame(orders_admin_scroll, fg_color="#FFFFFF", corner_radius=0, height=88)
orders_admin_header.pack(fill="x")
orders_admin_header.pack_propagate(False)

orders_admin_title = ctk.CTkLabel(orders_admin_header, text="คำสั่งซื้อ", font=ctk.CTkFont(family="DB Adman X", size=44, weight="bold"), text_color="#BC0003")
orders_admin_title.pack(anchor="w", padx=30, pady=20)

# [ADD] ----- สถานะสำหรับ Dropdown + ตัวช่วยตกแต่งแท็กสถานะ -----
ALLOWED_ORDER_STATUS = ["รอตรวจสอบ", "กำลังจัดส่ง", "จัดส่งสินค้า", "ส่งสินค้าสำเร็จ"]
CANCEL_KEYWORDS = ("ยกเลิก", "cancel")
# [ADD] --- ตัวเลือกสถานะที่ให้แอดมินปรับได้ (ไม่รวม "ยกเลิกสินค้า")
ADMIN_STATUS_OPTIONS = ("รอตรวจสอบ", "กำลังจัดส่ง", "จัดส่งสินค้า", "ส่งสินค้าสำเร็จ")
CANCEL_STATUS_NAME   = "ยกเลิกสินค้า"
# [ADD] --- ป็อปอัปแสดงที่อยู่ (อ่านอย่างเดียว)
def _show_address_popup(addr: dict):
    top = ctk.CTkToplevel(app)
    top.title("ที่อยู่คำสั่งซื้อ")
    top.grab_set(); top.transient(app)
    top.resizable(False, False)
    top.configure(fg_color="#FFFFFF")
    try:
        sw, sh = app.winfo_screenwidth(), app.winfo_screenheight()
        W, H = 520, 360
        x = max(0, (sw - W)//2); y = max(0, (sh - H)//2)
        top.geometry(f"{W}x{H}+{x}+{y}")
    except:
        top.geometry("520x360")

    body = ctk.CTkFrame(top, fg_color="#FFFFFF"); body.pack(fill="both", expand=True, padx=16, pady=16)
    def line(label, value):
        row = ctk.CTkFrame(body, fg_color="#FFFFFF"); row.pack(fill="x", pady=(2,2))
        ctk.CTkLabel(row, text=label, font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"), text_color="#111827").pack(side="left")
        ctk.CTkLabel(row, text=str(value or "—"), font=ctk.CTkFont(family="DB Adman X", size=16), text_color="#374151").pack(side="left", padx=(6,0))

    line("ชื่อ-นามสกุล:", addr.get("full_name"))
    line("เบอร์โทร:",   addr.get("phone"))
    line("ที่อยู่:",     addr.get("address"))
    line("ตำบล/แขวง:",   addr.get("subdistrict"))
    line("อำเภอ/เขต:",   addr.get("district"))
    line("จังหวัด:",     addr.get("province"))
    line("รหัสไปรษณีย์:", addr.get("postcode"))

    ctk.CTkButton(body, text="ปิด", width=120, height=36,
                  fg_color="#BC0003", hover_color="#8f0002", text_color="white",
                  font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                  corner_radius=8, command=top.destroy).pack(pady=(12,0))

def _normalize_status(s: str) -> str:
    s = (s or "").strip()
    # map ให้สะกดสม่ำเสมอ
    if s in ("รอการตรวจสอบ", "รอตรวจสอบ"): return "รอตรวจสอบ"
    if s in ("จัดส่งสำเร็จ", "ส่งสินค้าสำเร็จ"): return "ส่งสินค้าสำเร็จ"
    return s

def _is_canceled_status(s: str) -> bool:
    t = (s or "").strip().lower()
    return any(k in t for k in CANCEL_KEYWORDS)

def _status_colors(s: str):
    s = _normalize_status(s)
    if s == "รอตรวจสอบ":   return ("#F59E0B", "#FFFFFF")  # ส้ม
    if s == "กำลังจัดส่ง": return ("#3B82F6", "#FFFFFF")  # น้ำเงิน
    if s == "จัดส่งสินค้า": return ("#10B981", "#FFFFFF")  # เขียวอ่อน
    if s == "ส่งสินค้าสำเร็จ": return ("#0E9F6E", "#FFFFFF") # เขียวเข้ม
    return ("#9CA3AF", "#FFFFFF")  # เทา default

def _status_chip(parent, text: str):
    bg, fg = _status_colors(text)
    return ctk.CTkLabel(parent, text=_normalize_status(text),
                        fg_color=bg, text_color=fg,
                        corner_radius=8, padx=10, pady=4,
                        font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"))

def _format_dt(dt_text: str) -> str:
    # รับ ISO หรือสตริงทั่ว ๆ ไป แล้วโชว์ dd/mm/yyyy HH:MM
    try:
        from datetime import datetime
        dt = datetime.fromisoformat(dt_text.replace("Z","").strip())
        return dt.strftime("%d/%m/%Y %H:%M")
    except Exception:
        return dt_text or "-"

def _open_address_view(address: dict):
    win = ctk.CTkToplevel(app)
    win.title("ที่อยู่ลูกค้า")
    win.configure(fg_color="#FFFFFF")
    win.resizable(False, False)
    win.grab_set()

    try:
        sw, sh = app.winfo_screenwidth(), app.winfo_screenheight()
        W, H = 520, 360
        x = max(0, (sw - W)//2); y = max(0, (sh - H)//2)
        win.geometry(f"{W}x{H}+{x}+{y}")
    except: 
        win.geometry("520x360")

    head = ctk.CTkFrame(win, fg_color="#BC0003", height=56, corner_radius=0)
    head.pack(fill="x"); head.pack_propagate(False)
    ctk.CTkLabel(head, text="ที่อยู่ลูกค้า", text_color="#FFFFFF",
                 font=ctk.CTkFont(family="DB Adman X", size=20, weight="bold")).pack(pady=12)

    body = ctk.CTkFrame(win, fg_color="#FFFFFF"); body.pack(fill="both", expand=True, padx=16, pady=16)

    def row(lbl, val):
        fr = ctk.CTkFrame(body, fg_color="#FFFFFF"); fr.pack(fill="x", pady=(2,2))
        ctk.CTkLabel(fr, text=lbl, width=120, anchor="w",
                     font=ctk.CTkFont(family="DB Adman X", size=16), text_color="#6B7280").pack(side="left")
        ctk.CTkLabel(fr, text=str(val or "-"), anchor="w",
                     font=ctk.CTkFont(family="DB Adman X", size=16), text_color="#111827").pack(side="left")
    a = address or {}
    row("ชื่อ-นามสกุล", a.get("full_name"))
    row("เบอร์โทร",     a.get("phone"))
    row("ที่อยู่",       a.get("address"))
    row("ตำบล/แขวง",    a.get("subdistrict"))
    row("อำเภอ/เขต",    a.get("district"))
    row("จังหวัด",      a.get("province"))
    row("รหัสไปรษณีย์", a.get("postcode"))

    btns = ctk.CTkFrame(body, fg_color="#FFFFFF"); btns.pack(fill="x", pady=(8,0))
    ctk.CTkButton(btns, text="ปิด", width=120, height=40,
                  fg_color="#BC0003", hover_color="#8f0002", text_color="#FFFFFF",
                  font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                  corner_radius=8, command=win.destroy).pack(side="right")

# [REPLACE] --- หน้า "คำสั่งซื้อ (ผู้ดูแล)"
def rebuild_orders_admin():
    # ล้างคอนเทนต์เดิมทั้งหมด
    for w in list(orders_admin_frame.winfo_children()):
        w.destroy()

    # หัวข้อหน้า
    header = ctk.CTkFrame(orders_admin_frame, fg_color="#FFFFFF", corner_radius=0, height=76)
    header.pack(fill="x"); header.pack_propagate(False)
    ctk.CTkLabel(
        header, text="คำสั่งซื้อ (ผู้ดูแล)",
        font=ctk.CTkFont(family="DB Adman X", size=40, weight="bold"),
        text_color="#BC0003"
    ).pack(anchor="w", padx=30, pady=12)

    # พื้นที่เลื่อนรายการ
    body = ctk.CTkScrollableFrame(orders_admin_frame, fg_color="#FFFFFF", corner_radius=0)
    body.pack(fill="both", expand=True, padx=30, pady=12)

    # [REMOVE] ปุ่มรีเฟรชเดิม (หากมี) — ไม่ต้องสร้างอีก

    # โหลดรายการออเดอร์ทั้งหมด
    try:
        orders = cardplayer.list_all_orders() or []
    except Exception as e:
        orders = []
        print("[orders_admin] load error:", e)

    if not orders:
        empty = ctk.CTkFrame(body, fg_color="#FFFFFF")
        empty.pack(fill="both", expand=True, pady=60)
        ctk.CTkLabel(empty, text="ยังไม่มีคำสั่งซื้อ", text_color="#6B7280",
                     font=ctk.CTkFont(family="DB Adman X", size=22, weight="bold")).pack()
        return

    # วาดการ์ดต่อออเดอร์
    for od in orders:
        _render_admin_order_card(body, od)


# [ADD] --- วาดการ์ดคำสั่งซื้อหนึ่งใบ
def _render_admin_order_card(parent, order: dict):
    card = ctk.CTkFrame(parent, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color="#E5E7EB")
    card.pack(fill="x", pady=8)

    # ======= แถวบน: ชื่อออเดอร์ + ปุ่มด้านขวาบน =======
    top = ctk.CTkFrame(card, fg_color="#FFFFFF"); top.pack(fill="x", padx=14, pady=(12,6))
    left = ctk.CTkFrame(top, fg_color="#FFFFFF"); left.pack(side="left", fill="x", expand=True)
    right = ctk.CTkFrame(top, fg_color="#FFFFFF"); right.pack(side="right")

    oid = order.get("id")
    uname = order.get("username", "-")
    ts = order.get("created_at","").replace("T"," ")
    ctk.CTkLabel(left, text=f"ออเดอร์ #{oid}  •  ผู้ใช้: {uname}  •  เวลา: {ts}",
                 font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
                 text_color="#111827").pack(anchor="w")

    # ปุ่ม "ดูสลีป" + "ที่อยู่" อยู่ขวาบน (ข้อ 6)
    slip_path = (order.get("slip_path") or "").strip()
    if slip_path and os.path.exists(slip_path):
        btn_slip = ctk.CTkButton(right, text="ดูสลีป", width=100, height=34,
                                 fg_color="#FFFFFF", hover_color="#F3F4F6",
                                 text_color="#111827",
                                 font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
                                 corner_radius=8,
                                 command=lambda p=slip_path: _open_image_popup(p, title=f"สลิป #{oid}"))
        btn_slip.pack(side="right", padx=(6,0))
    else:
        ctk.CTkButton(right, text="ดูสลีป", width=100, height=34, state="disabled",
                      fg_color="#EEEEEE", text_color="#9CA3AF",
                      font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
                      corner_radius=8).pack(side="right", padx=(6,0))

    addr = order.get("address") or {}
    ctk.CTkButton(right, text="ที่อยู่", width=100, height=34,
                  fg_color="#FFFFFF", hover_color="#F3F4F6",
                  text_color="#111827",
                  font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
                  corner_radius=8,
                  command=lambda a=addr: _show_address_popup(a)).pack(side="right", padx=(6,0))

    # ======= แถวที่สอง: Dropdown สถานะ (ซ้าย) =======
    status_bar = ctk.CTkFrame(card, fg_color="#FFFFFF"); status_bar.pack(fill="x", padx=14, pady=(0,6))
    st_now = (order.get("status") or "").strip()

    def _apply_status(new_val, oid=oid):
        try:
            cardplayer.update_order_status(int(oid), str(new_val))
            fancy_alert("อัปเดตแล้ว", f"อัปเดตสถานะออเดอร์ #{oid} → {new_val}", "ปิด", color="#1A9F6B")
        except Exception as e:
            fancy_alert("ล้มเหลว", f"{e}", "ปิด", color="#BC0003")
        # รีเฟรชเฉพาะหน้า Admin
        rebuild_orders_admin()

    # ถ้าออเดอร์ถูกยกเลิก → ไม่โชว์ Dropdown (ข้อ 2, 4)
    if st_now == CANCEL_STATUS_NAME:
        ctk.CTkLabel(status_bar, text="สถานะ: ยกเลิกสินค้า", text_color="#DC2626",
                     font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold")).pack(anchor="w")
    else:
        # Dropdown ให้เลือกได้เฉพาะ 4 สถานะ (ข้อ 1)
        opt = ctk.CTkOptionMenu(status_bar, values=list(ADMIN_STATUS_OPTIONS),
                                width=220, height=34, corner_radius=6,
                                font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
                                fg_color="#FFFFFF", button_color="#E5E7EB", button_hover_color="#D1D5DB",
                                text_color="#111827",
                                command=_apply_status)
        # ตั้งค่าเริ่มต้นเท่ากับสถานะปัจจุบัน ถ้าไม่อยู่ใน 4 ตัว ให้ตั้งเป็นตัวแรก
        opt.set(st_now if st_now in ADMIN_STATUS_OPTIONS else ADMIN_STATUS_OPTIONS[0])
        opt.pack(anchor="w")

    # ======= โซนรายการสินค้า =======
    items_wrap = ctk.CTkFrame(card, fg_color="#FFFFFF")
    items_wrap.pack(fill="x", padx=14, pady=(8,8))

    # หัวตาราง (นิดเดียว)
    head = ctk.CTkFrame(items_wrap, fg_color="#FFFFFF"); head.pack(fill="x")
    # จัดเป็น grid: col0=รูป col1=ชื่อ/จำนวน col2(ยืด)=spacer col3=ราคา (ขวาสุด)
    for i in (0,1,2,3):
        head.grid_columnconfigure(i, weight=(0 if i in (0,3) else (1 if i==1 else 10)))
    ctk.CTkLabel(head, text="สินค้า", font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
                 text_color="#6B7280").grid(row=0, column=0, sticky="w")
    ctk.CTkLabel(head, text="รายละเอียด", font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
                 text_color="#6B7280").grid(row=0, column=1, sticky="w")
    ctk.CTkLabel(head, text="ราคา/ชิ้น", font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
                 text_color="#6B7280").grid(row=0, column=3, sticky="e")

    items = order.get("items") or []
    for r, it in enumerate(items, start=1):
        row = ctk.CTkFrame(items_wrap, fg_color="#FFFFFF"); row.pack(fill="x", pady=(2,2))
        row.grid_columnconfigure(0, weight=0)   # รูป
        row.grid_columnconfigure(1, weight=1)   # ชื่อ/จำนวน
        row.grid_columnconfigure(2, weight=10)  # spacer
        row.grid_columnconfigure(3, weight=0)   # ราคา (ขวาสุด)

        pid = it.get("product_id")
        # รูปหน้าปกสินค้า (ข้อ 3)
        cover = _lookup_product_for_cart(int(pid)) if pid is not None else {}
        thumb = make_cart_thumb_ctkimage(cover.get("cover_image") or cover.get("image") or "", box_w=50, box_h=70)
        ctk.CTkLabel(row, image=thumb, text="").grid(row=0, column=0, sticky="w", padx=(0,8))

        name  = it.get("name", f"สินค้า #{pid}")
        qty   = int(it.get("qty", 0))
        unit  = float(it.get("unit_price", 0.0))
        infoL = ctk.CTkFrame(row, fg_color="#FFFFFF"); infoL.grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(infoL, text=name, font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                     text_color="#111827").pack(anchor="w")
        ctk.CTkLabel(infoL, text=f"จำนวน: {qty}", font=ctk.CTkFont(family="DB Adman X", size=14),
                     text_color="#6B7280").pack(anchor="w")

        # ราคา/ชิ้น ย้ายไปด้านขวาสุด (ข้อ 5)
        ctk.CTkLabel(row, text=fmt_price(unit), font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                     text_color="#0078FF").grid(row=0, column=3, sticky="e")

    # ======= แถวล่าง: ป้ายยกเลิก/รวมสุทธิ =======
    bottom = ctk.CTkFrame(card, fg_color="#FFFFFF"); bottom.pack(fill="x", padx=14, pady=(6,12))
    bottom.grid_columnconfigure(0, weight=1)   # spacer
    bottom.grid_columnconfigure(1, weight=0)   # ขวาสุด

    # ป้าย "ยกเลิกสินค้า" ถ้าสถานะยกเลิก (ข้อ 2)
    if st_now == CANCEL_STATUS_NAME:
        ctk.CTkLabel(bottom, text="ยกเลิกสินค้า", fg_color="#DC2626", text_color="#FFFFFF",
                     corner_radius=6, width=120, height=30,
                     font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold")
                     ).grid(row=0, column=1, sticky="e", padx=(0,0))

    # ราคารวมสุทธิ (ข้อ 5) — อยู่ขวาล่างเสมอ
    total = float(order.get("total", 0.0) or 0.0)
    total_box = ctk.CTkFrame(bottom, fg_color="#F9FAFB", corner_radius=8, border_width=1, border_color="#E5E7EB")
    total_box.grid(row=1, column=1, sticky="e", pady=(6,0))
    ctk.CTkLabel(total_box, text=f"รวมสุทธิ: {fmt_price(total)}",
                 font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"),
                 text_color="#111827", padx=10, pady=6).pack()

# =====================[ MANAGE PRODUCTS PAGE ]=====================
manage_products_scroll = ctk.CTkScrollableFrame(manage_products_frame, fg_color="#FFFFFF", corner_radius=0)
manage_products_scroll.pack(fill="both", expand=True)

manage_products_header = ctk.CTkFrame(manage_products_scroll, fg_color="#FFFFFF", corner_radius=0, height=88)
manage_products_header.pack(fill="x")
manage_products_header.pack_propagate(False)

manage_products_title = ctk.CTkLabel(manage_products_header, text="จัดการสินค้า", font=ctk.CTkFont(family="DB Adman X", size=44, weight="bold"), text_color="#BC0003")
manage_products_title.pack(anchor="w", padx=30, pady=20)

# ===== ADMIN MANAGE PRODUCTS =====
ADMIN_BTN_FONT = ctk.CTkFont(family="DB Adman X", size=16, weight="bold")

# ------- Layout หลัก -------
mp_body = ctk.CTkFrame(manage_products_scroll, fg_color="#FFFFFF")
mp_body.pack(fill="both", expand=True, padx=30, pady=(0,30))
mp_body.grid_columnconfigure(0, weight=1)  # ฟอร์ม
mp_body.grid_columnconfigure(1, weight=1)  # รายการคลัง

# =========================
# ซ้าย ฟอร์มเพิ่มสินค้า
# =========================
form_card = ctk.CTkFrame(mp_body, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color="#DDDDDD")
form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 16))

ctk.CTkLabel(form_card, text="เพิ่มสินค้า",
             font=ctk.CTkFont(family="DB Adman X", size=24, weight="bold"),
             text_color="#BC0003").pack(anchor="w", padx=16, pady=(16, 6))

frm = ctk.CTkFrame(form_card, fg_color="#FFFFFF"); frm.pack(fill="x", padx=16, pady=(0,16))

def field(parent, label, ph="", pady=(0,12), h=36):
    row = ctk.CTkFrame(parent, fg_color="#FFFFFF"); row.pack(fill="x", pady=pady)
    ctk.CTkLabel(row, text=label, font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold")).pack(anchor="w")
    ent = ctk.CTkEntry(row, placeholder_text=ph, font=ctk.CTkFont(family="DB Adman X", size=14), height=h, corner_radius=6)
    ent.pack(fill="x", pady=(6,0))
    return ent

# ชื่อ / หมวด
f_name = field(frm, "ชื่อสินค้า", "")

row_cat = ctk.CTkFrame(frm, fg_color="#FFFFFF"); row_cat.pack(fill="x", pady=(0,12))
ctk.CTkLabel(row_cat, text="หมวดหมู่", font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold")).pack(anchor="w")
cat_row2 = ctk.CTkFrame(row_cat, fg_color="#FFFFFF"); cat_row2.pack(fill="x", pady=(6,0))
f_category = ctk.CTkEntry(cat_row2, placeholder_text="", font=ctk.CTkFont(family="DB Adman X", size=14), height=36, corner_radius=6)
f_category.pack(side="left", fill="x", expand=True)

btn_cat_dd = ctk.CTkButton(
    cat_row2, text="เลือก ▾", width=90, height=36, fg_color="transparent",
    hover_color=TOPBAR_HOVER, text_color="#111827",
    font=ADMIN_BTN_FONT,
    command=lambda: build_category_dropdown(btn_cat_dd, lambda s: f_category.delete(0,"end") or f_category.insert(0, s))
)
btn_cat_dd.pack(side="left", padx=(12,0))

# -------- ราคา / โปร / สต็อก --------
row_price = ctk.CTkFrame(frm, fg_color="#FFFFFF"); row_price.pack(fill="x", pady=(0,12))
ctk.CTkLabel(row_price, text="ราคา", font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold")).pack(anchor="w")
f_price = ctk.CTkEntry(row_price, placeholder_text="", font=ctk.CTkFont(family="DB Adman X", size=14), height=36, corner_radius=6)
f_price.pack(fill="x", pady=(6,0))
attach_baht_formatter(f_price)  # <<< ใช้ helper เดิมของคุณ

row_promo = ctk.CTkFrame(frm, fg_color="#FFFFFF"); row_promo.pack(fill="x", pady=(0,12))
promo_on = tk.IntVar(value=0)
try:
    sw = ctk.CTkSwitch(row_promo, text="เปิดโปรโมชัน", variable=promo_on, font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold"))
except TypeError:
    sw = ctk.CTkSwitch(row_promo, text="เปิดโปรโมชัน", variable=promo_on)
sw.pack(side="left", padx=(0,10))

f_promo_price = ctk.CTkEntry(row_promo, placeholder_text="", font=ctk.CTkFont(family="DB Adman X", size=14), height=36, corner_radius=6, width=160)
f_promo_price.pack(side="left")
attach_baht_formatter(f_promo_price)

row_stock = ctk.CTkFrame(frm, fg_color="#FFFFFF"); row_stock.pack(fill="x", pady=(0,12))
ctk.CTkLabel(row_stock, text="จำนวนในสต็อก", font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold")).pack(anchor="w")
f_stock = ctk.CTkEntry(row_stock, placeholder_text="", font=ctk.CTkFont(family="DB Adman X", size=14), height=36, corner_radius=6)
f_stock.pack(fill="x", pady=(6,0))

# -------- รายละเอียดสินค้า (admin only) --------
desc_row = ctk.CTkFrame(frm, fg_color="#FFFFFF"); desc_row.pack(fill="x", pady=(0,12))
ctk.CTkLabel(desc_row, text="รายละเอียดสินค้า", font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold")).pack(anchor="w")
desc_box_outer = ctk.CTkFrame(desc_row, fg_color="#CCCCCC", corner_radius=8); desc_box_outer.pack(fill="x", pady=(6,0))
desc_box_inner = ctk.CTkFrame(desc_box_outer, fg_color="#FFFFFF", corner_radius=8); desc_box_inner.pack(fill="both", expand=True, padx=1, pady=1)
f_desc = ctk.CTkTextbox(desc_box_inner, height=90, font=ctk.CTkFont(family="DB Adman X", size=14), fg_color="#FFFFFF", text_color="#000000", border_width=0)
f_desc.pack(fill="both", expand=True, padx=8, pady=8)

# -------- รูปภาพสินค้า --------
row_imgs = ctk.CTkFrame(frm, fg_color="#FFFFFF"); row_imgs.pack(fill="x", pady=(0,12))
ctk.CTkLabel(row_imgs, text="รูปภาพ", font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold")).pack(anchor="w")
btn_row_img = ctk.CTkFrame(row_imgs, fg_color="#FFFFFF"); btn_row_img.pack(fill="x", pady=(6,0))

# เก็บไฟล์หน้าปก + รูปเพิ่มเติม (สะสมได้)
_sel_cover = {"path": None}
_sel_extra = {"paths": []}   # list ของไฟล์ (โลคัลพาธ)

def _clear_cover():
    _sel_cover["path"] = None
    btn_cover.configure(text="เลือกรูปหน้าปก")
    _refresh_cover_preview()

def _clear_extras():
    _sel_extra["paths"] = []
    btn_extra.configure(text="เลือกรูปเพิ่มเติม")
    _refresh_extras_preview()

def choose_cover():
    p = filedialog.askopenfilename(
        title="เลือกรูปหน้าปก",
        filetypes=[("Images","*.png;*.jpg;*.jpeg")]
    )
    if p:
        _sel_cover["path"] = p
        btn_cover.configure(text="หน้าปก")
        _refresh_cover_preview()

def choose_extras():
    ps = filedialog.askopenfilenames(
        title="เลือกรูปเพิ่มเติม (ไม่เกิน 5 รูป)",
        filetypes=[("Images","*.png;*.jpg;*.jpeg")]
    )
    if not ps:
        return
    cur = list(_sel_extra["paths"])
    for p in ps:
        if p not in cur:
            cur.append(p)
    if len(cur) > 5:
        cur = cur[:5]
        fancy_alert("รูปภาพเกิน", "เลือกรูปเพิ่มเติมได้ไม่เกิน 5 รูป", "เข้าใจแล้ว")
    _sel_extra["paths"] = cur
    btn_extra.configure(text=f"รูปเพิ่มเติม ({len(_sel_extra['paths'])})")
    _refresh_extras_preview()

btn_cover = ctk.CTkButton(
    btn_row_img, text="เลือกรูปหน้าปก",
    command=choose_cover, height=36, corner_radius=8, font=ADMIN_BTN_FONT
)
btn_extra = ctk.CTkButton(
    btn_row_img, text="เลือกรูปเพิ่มเติม",
    command=choose_extras, height=36, corner_radius=8, font=ADMIN_BTN_FONT
)
btn_cover.pack(side="left", padx=(0,10)); btn_extra.pack(side="left")

cover_preview_box  = ctk.CTkFrame(row_imgs, fg_color="#FFFFFF"); cover_preview_box.pack(fill="x", pady=(6,0))
extras_preview_box = ctk.CTkFrame(row_imgs, fg_color="#FFFFFF"); extras_preview_box.pack(fill="x", pady=(6,0))
extras_preview_box.pack_propagate(True)
extras_preview_box.configure(height=180)

def _refresh_cover_preview():
    for w in list(cover_preview_box.winfo_children()):
        w.destroy()
    if not _sel_cover["path"]:
        ctk.CTkLabel(cover_preview_box,font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"), text="(ยังไม่ได้เลือกรูปหน้าปก)",
                     text_color="#6B7280").pack(anchor="w")
        return
    tile = ctk.CTkFrame(cover_preview_box, fg_color="#FFFFFF", corner_radius=8,
                        border_width=1, border_color="#E5E7EB")
    tile.pack(anchor="w")
    img = make_cover_ctkimage(_sel_cover["path"], box_w=120, box_h=168, bg="#F5F5F5")
    holder = ctk.CTkLabel(tile, image=img, text=""); holder.image = img
    holder.pack(padx=6, pady=(6,2))
    ctk.CTkButton(
        tile, text="ลบ", width=0, height=28,
        fg_color="transparent", hover_color="#F3F4F6",
        text_color="#DC2626", corner_radius=0,
        command=_clear_cover
    ).pack(pady=(0,6))

def _remove_extra(path):
    _sel_extra["paths"] = [p for p in _sel_extra["paths"] if p != path]
    btn_extra.configure(
        text=f"รูปเพิ่มเติม ({len(_sel_extra['paths'])}) ✓" if _sel_extra["paths"] else "เลือกรูปเพิ่มเติม"
    )
    _refresh_extras_preview()

def _refresh_extras_preview():  # [REPLACE]
    for w in list(extras_preview_box.winfo_children()):
        w.destroy()
    if not _sel_extra["paths"]:
        ctk.CTkLabel(extras_preview_box,font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"), text="(ยังไม่ได้เลือกรูปเพิ่มเติม)", text_color="#6B7280"
        ).pack(anchor="w")
        return
    # แสดงเป็นไทล์เรียงซ้าย -> ขวา
    for pth in _sel_extra["paths"]:
        tile = ctk.CTkFrame(extras_preview_box, fg_color="#FFFFFF",
                            corner_radius=8, border_width=1, border_color="#E5E7EB")
        tile.pack(side="left", padx=6, pady=4)
        img = make_cover_ctkimage(pth, box_w=90, box_h=126, bg="#DC2626")
        holder = ctk.CTkLabel(tile, image=img, text=""); holder.image = img
        holder.pack(padx=6, pady=(6, 6))
        # ปุ่มลบ (ขนาดชัดเจนและอยู่ "ใต้" รูป)
        ctk.CTkButton(
            tile, text="ลบรูป", width=100, height=28,
            fg_color="#DC2626", hover_color="#b61f1f", text_color="#FFFFFF",
            font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
            command=lambda path=pth: _remove_extra(path)
        ).pack(pady=(0, 8))

# ===== แถบปุ่มส่วนล่างของฟอร์ม (Actions Row) =====
form_actions_row = ctk.CTkFrame(frm, fg_color="#FFFFFF")
form_actions_row.pack(fill="x", pady=(12,0))

# ปุ่ม "ล้างรูปภาพทั้งหมด" ใต้พรีวิว (ซ้าย)
def _clear_all_images():
    _clear_cover()
    _clear_extras()
    btn_cover.configure(text="เลือกรูปหน้าปก")
    btn_extra.configure(text="เลือกรูปเพิ่มเติม")

btn_clear_all = ctk.CTkButton(
    form_actions_row, text="ลบรูปภาพทั้งหมด",
    command=_clear_all_images, height=36, corner_radius=8, font=ADMIN_BTN_FONT,
    fg_color="#9CA3AF", hover_color="#6B7280", text_color="#FFFFFF"
)
btn_clear_all.pack(side="left")

# [REPLACE B2] พรีวิวหน้าปก + ปุ่มลบ
def _refresh_cover_preview():
    for w in list(cover_preview_box.winfo_children()): 
        w.destroy()
    if not _sel_cover["path"]:
        ctk.CTkLabel(cover_preview_box,font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"), text="(ยังไม่ได้เลือกรูปหน้าปก)",
                     text_color="#6B7280").pack(anchor="w")
        return
    tile = ctk.CTkFrame(cover_preview_box, fg_color="#FFFFFF", corner_radius=8, border_width=1, border_color="#E5E7EB")
    tile.pack(anchor="w")
    img = make_cover_ctkimage(_sel_cover["path"], box_w=120, box_h=168, bg="#F5F5F5")
    holder = ctk.CTkLabel(tile, image=img, text=""); holder.image = img
    holder.pack(padx=6, pady=(6,2))
    ctk.CTkButton(
        tile, text="ลบรูป", width=100, height=28,
        fg_color="#DC2626", hover_color="#b61f1f", text_color="#FFFFFF",
        font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
        command=_clear_cover
    ).pack(pady=(0,6))

# คัดลอกรูปเข้าโฟลเดอร์ products
def copy_into_products_folder(src_path: str) -> str:
    import shutil, uuid
    ext = os.path.splitext(src_path)[1].lower()
    dst = os.path.join(PRODUCTS_DIR, f"{uuid.uuid4().hex}{ext}")
    shutil.copy2(src_path, dst)
    return dst

# ปุ่มเพิ่มสินค้า
def admin_add_product():
    name = (f_name.get() or "").strip()
    cat  = (f_category.get() or "").strip() or "อื่น ๆ"
    price_txt_raw = (f_price.get() or "").strip()
    promo_txt_raw = (f_promo_price.get() or "").strip()
    stock_txt = (f_stock.get() or "0").strip()
    desc_text = (f_desc.get("1.0", "end") or "").strip()   # <<< อ่านรายละเอียดจริง

    if not name:
        fancy_alert("กรอกไม่ครบ", "กรุณาใส่ชื่อสินค้า", "ปิด"); return
    try:
        price = float(_money_clean(price_txt_raw) or "0")
        stock = int(stock_txt)
    except:
        fancy_alert("รูปแบบไม่ถูกต้อง", "ราคา/สต็อก ต้องเป็นตัวเลข", "ปิด"); return

    if not _sel_cover["path"]:
        fancy_alert("ยังไม่เลือกหน้าปก", "กรุณาเลือกรูปหน้าปกสินค้า", "ปิด"); return

    # คัดลอกรูปลงโฟลเดอร์ products
    cover_stored = copy_into_products_folder(_sel_cover["path"])
    extras_stored = []
    for p in _sel_extra["paths"]:
        try:
            extras_stored.append(copy_into_products_folder(p))
        except:
            pass

    # <<< ส่ง description ให้ DB ด้วย
    ok, pid = cardplayer.add_product(name, cat, price, stock, cover_stored, extras_stored, description=desc_text)
    if not ok:
        fancy_alert("เพิ่มสินค้าไม่สำเร็จ", str(pid), "ปิด"); return

    # โปรโมชัน (ถ้าเปิด)
    if promo_on.get() == 1 and promo_txt_raw.strip():
        try:
            pp = float(_money_clean(promo_txt_raw) or "0")
            cardplayer.set_promotion(pid, pp, True)
        except:
            fancy_alert("รูปแบบไม่ถูกต้อง", "ราคาโปรต้องเป็นตัวเลข", "ปิด")
    else:
        try:
            cardplayer.set_promotion(pid, None, False)
        except:
            pass

    fancy_alert("สำเร็จ", "เพิ่มสินค้าเข้าร้านเรียบร้อย", "โอเค", color="#1A9F6B")
    rebuild_stock_list()
    rebuild_category_products()
    rebuild_home_products()

    # เคลียร์ฟอร์ม + รีเฟรช
    for ent in (f_name, f_category, f_price, f_promo_price, f_stock):
        ent.delete(0,"end")
    f_desc.delete("1.0", "end")
    _sel_cover["path"] = None; btn_cover.configure(text="เลือกรูปหน้าปก")
    _sel_extra["paths"] = [];   btn_extra.configure(text="เลือกรูปเพิ่มเติม")
    promo_on.set(0)
    try:
        rebuild_home_products()
        rebuild_category_products()
    except Exception:
        pass
    for ent in (f_name, f_category, f_price, f_promo_price, f_stock):
        ent.delete(0,"end")
    f_desc.delete("1.0", "end")
    _sel_cover["path"] = None; btn_cover.configure(text="เลือกรูปหน้าปก")
    _sel_extra["paths"] = [];   btn_extra.configure(text="เลือกรูปเพิ่มเติม")
    promo_on.set(0)
    _refresh_cover_preview()
    _refresh_extras_preview()

ctk.CTkButton(form_actions_row, text="เพิ่มสินค้า", height=40, fg_color="#1A9F6B", hover_color="#147d52",
              text_color="#FFFFFF", corner_radius=10, font=ADMIN_BTN_FONT,
              command=admin_add_product).pack(pady=(4, 16), anchor="e")

# =========================
# ขวา: รายการสินค้าในคลัง
# =========================
stock_rows = {}

# ===== [ADD BLOCK] Inventory helpers (สำหรับรายการสินค้าในคลัง) =====
_product_qty_vars: dict[int, tk.IntVar] = {}

def register_stock_row(pid: int, initial: int) -> tk.IntVar:
    v = _product_qty_vars.get(pid)
    if v is None:
        v = tk.IntVar(value=max(0, int(initial or 0)))
        _product_qty_vars[pid] = v
    else:
        v.set(max(0, int(initial or 0)))
    return v

def adjust_stock(pid: int, delta: int):
    v = _product_qty_vars.get(pid)
    if not v:
        return
    new_val = max(0, int(v.get()) + int(delta))
    v.set(new_val)

def save_row_stock(pid: int):
    v = _product_qty_vars.get(pid)
    new_qty = int(v.get()) if v else 0
    ok, msg = False, ""
    conn = None
    try:
        if hasattr(cardplayer, "set_product_stock"):
            ok, msg = cardplayer.set_product_stock(pid, new_qty)
        else:
            # fallback: คำนวณ delta แล้วเรียก update_stock
            current = 0
            try:
                conn = cardplayer.get_connection()
                cur = conn.cursor()
                cur.execute("SELECT stock FROM products WHERE id=?", (pid,))
                row = cur.fetchone()
                current = int(row[0]) if row else 0
            except:
                current = 0
            finally:
                try:
                    if conn: conn.close()
                except: pass

            delta = new_qty - current
            if hasattr(cardplayer, "update_stock"):
                res = cardplayer.update_stock(pid, delta)
                ok = bool(res if not isinstance(res, tuple) else res[0])
                msg = "บันทึกจำนวนสำเร็จ" if ok else "บันทึกจำนวนล้มเหลว"
            else:
                # ยิง SQL ตรง
                conn = cardplayer.get_connection()
                cur = conn.cursor()
                cur.execute("UPDATE products SET stock=? WHERE id=?", (new_qty, pid))
                conn.commit()
                ok, msg = True, "บันทึกจำนวนสำเร็จ"
    except Exception as e:
        msg = f"บันทึกจำนวนล้มเหลว: {e}"
    finally:
        try:
            if conn: conn.close()
        except:
            pass

    fancy_alert("สต็อก", msg, "ปิด", color=("#1A9F6B" if ok else "#BC0003"))
    if ok:
        rebuild_stock_list()


inventory_card = ctk.CTkFrame(mp_body, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color="#DDDDDD")
inventory_card.grid(row=0, column=1, sticky="nsew" , padx=(16, 0))

ctk.CTkLabel(inventory_card, text="รายการสินค้าในคลัง",
             font=ctk.CTkFont(family="DB Adman X", size=24, weight="bold"),
             text_color="#BC0003").pack(anchor="w", padx=16, pady=(16, 6))

stock_area = ctk.CTkScrollableFrame(inventory_card, fg_color="#FFFFFF")
stock_area.pack(fill="both", expand=True, padx=12, pady=(0,12))

# ===== INVENTORY PANEL (promo dialog + delete + direct stock edit, DB font) =====

def _call_set_promotion_price_only(pid, active, price):
    # ยิง SQL ตรงก่อน (ตั้งเฉพาะ promo_active/promo_price)
    try:
        conn = cardplayer.get_connection()
        cur  = conn.cursor()
        if active:
            cur.execute(
                "UPDATE products SET promo_active = 1, promo_price = ? WHERE id = ?",
                (float(price), pid)
            )
        else:
            cur.execute(
                "UPDATE products SET promo_active = 0, promo_price = NULL WHERE id = ?",
                (pid,)
            )
        conn.commit()
        conn.close()
        return True, "OK"
    except Exception as e:
        try: conn.close()
        except: pass

    # fallback ไปเมธอดที่มีใน cardplayer
    if hasattr(cardplayer, "set_promotion"):
        return cardplayer.set_promotion(pid, price if active else None, active)
    if hasattr(cardplayer, "set_product_promo"):
        if active and price is not None:
            return cardplayer.set_product_promo(pid, float(price))
        elif hasattr(cardplayer, "clear_product_promo"):
            return cardplayer.clear_product_promo(pid)
    return False, "ไม่พบเมธอดตั้งโปรโมชันที่รองรับ"

def show_promo_dialog(p: dict):
    win = ctk.CTkToplevel(app)
    win.title("ตั้งโปรโมชัน")
    win.resizable(False, False)
    win.grab_set()
    win.transient(app)
    try: win.configure(fg_color="#FFFFFF")
    except: pass

    H1   = ctk.CTkFont(family="DB Adman X", size=20, weight="bold")
    F16  = ctk.CTkFont(family="DB Adman X", size=16)
    F16B = ctk.CTkFont(family="DB Adman X", size=16, weight="bold")

    ctk.CTkLabel(win, text=f"โปรโมชัน: {p['name']}", font=H1, text_color="#111827"
                 ).pack(padx=16, pady=(16,8), anchor="w")

    on = tk.IntVar(value=1 if truthy(p.get("promo_active")) else 0)
    try:
        sw_local = ctk.CTkSwitch(win, text="เปิดใช้งาน", variable=on, font=F16B)
    except TypeError:
        sw_local = ctk.CTkSwitch(win, text="เปิดใช้งาน", variable=on)
    sw_local.pack(padx=16, pady=(0,10), anchor="w")

    rowp = ctk.CTkFrame(win, fg_color="#FFFFFF"); rowp.pack(fill="x", padx=16, pady=(0,12))
    ctk.CTkLabel(rowp, text="ราคาโปร (บาท):", font=F16B, text_color="#111827").pack(anchor="w")

    ent_price = ctk.CTkEntry(rowp, placeholder_text="เช่น 900", height=36, corner_radius=8, font=F16)
    ent_price.pack(fill="x", pady=(6,0))
    attach_baht_formatter(ent_price)

    if p.get("promo_price") not in (None, ""):
        ent_price.insert(0, _money_format_baht(p.get("promo_price")))
    else:
        ent_price.insert(0, _money_format_baht(p.get("price") or 0))

    btnrow = ctk.CTkFrame(win, fg_color="#FFFFFF"); btnrow.pack(fill="x", padx=16, pady=(4,16))
    mid = ctk.CTkFrame(btnrow, fg_color="#FFFFFF"); mid.pack()

    def do_save(*_):
        active = (on.get() == 1)
        price  = None
        if active:
            cleaned = _money_clean(ent_price.get())
            if not cleaned:
                fancy_alert("กรอกไม่ครบ", "โปรเปิดใช้งานอยู่ กรุณาราคาโปร", "ปิด"); return
            try: price = float(cleaned)
            except: 
                fancy_alert("รูปแบบไม่ถูกต้อง", "ราคาโปรต้องเป็นตัวเลข", "ปิด"); return

        ok, msg = _call_set_promotion_price_only(p["id"], active, price)
        if ok:
            try:
                rebuild_stock_list()
                rebuild_home_products()
                rebuild_category_products()
            except: pass
            win.destroy()
            fancy_alert("สำเร็จ", "อัปเดตโปรโมชันเรียบร้อย", "โอเค", color="#1A9F6B")
        else:
            fancy_alert("บันทึกไม่สำเร็จ", str(msg), "ปิด")

    def do_cancel(*_): win.destroy()

    ctk.CTkButton(mid, text="ยกเลิก", fg_color="transparent", hover=False,
              text_color="#111827", corner_radius=0, font=F16B,
              command=do_cancel).pack(side="left", padx=4)

    ctk.CTkButton(mid, text="บันทึก", fg_color="transparent", hover=False, 
              text_color="#1A9F6B", corner_radius=0, font=F16B,                 
              command=do_save).pack(side="left", padx=4)         

    ent_price.bind("<Return>", do_save)

def center_fixed_window(win, width=1280, height=720, parent=None):
    try:
        win.update_idletasks()

        # หา parent ที่เป็น toplevel ให้แน่ใจ
        p = parent or getattr(win, "master", None)
        try:
            p = p.winfo_toplevel()
        except Exception:
            pass

        px = py = 0
        pw = ph = 0
        if p:
            try:
                px, py = p.winfo_rootx(), p.winfo_rooty()
                pw, ph = p.winfo_width(), p.winfo_height()
            except Exception:
                px = py = 0
                pw = ph = 0

        if pw > 1 and ph > 1:
            x = px + (pw - width)//2
            y = py + (ph - height)//2
        else:
            sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
            x, y = (sw - width)//2, (sh - height)//2

        # ฟิกซ์ขนาด + ตำแหน่ง
        win.geometry(f"{width}x{height}+{x}+{y}")
        win.minsize(width, height)
        win.maxsize(width, height)
        win.resizable(False, False)
    except Exception as e:
        print("[WARN] center_fixed_window:", e)

# ===== [REPLACE] แก้ไขสินค้าแบบ popup กลางจอ ขนาด 1280x720 =====
def show_edit_dialog(p: dict):
    """
    แก้ไขสินค้า: ปก, รูปเพิ่มเติม, ชื่อ, ราคา(ฐาน), หมวดหมู่, รายละเอียด
    - ขนาดหน้าต่าง 1280x720 (fixed)
    - เด้งกลางจอ (อิง parent)
    - ป้องกันแอปค้างด้วย try/except + grab_release()
    """
    pid = int(p["id"])
    full = cardplayer.get_product(pid) or p

    cur_name  = full.get("name", "")
    cur_cat   = full.get("category", "")
    cur_price = float(full.get("price") or 0)
    cur_desc  = full.get("description", "") if "description" in full else ""
    cur_cover = full.get("cover_image") or ""
    try:
        cur_extras = cardplayer.get_product_images(pid)  # list[str]
    except Exception:
        cur_extras = []

    # --- Popup (สร้างแบบซ่อนไว้ก่อน) ---
    win = ctk.CTkToplevel(app)
    win.withdraw()  # ← ซ่อนก่อนกันแฟลชและกัน grab ก่อนเวลา
    win.title(f"แก้ไขสินค้า : {cur_name}")
    win.transient(app)
    try: win.configure(fg_color="#FFFFFF")
    except: pass

    # ฟอนต์
    H1   = ctk.CTkFont(family="DB Adman X", size=20, weight="bold")
    F16  = ctk.CTkFont(family="DB Adman X", size=16)
    F16B = ctk.CTkFont(family="DB Adman X", size=16, weight="bold")

    # ทำทั้งหมดใน try: ถ้า error จะปล่อย grab และปิดหน้าต่าง
    try:
        # Header
        header = ctk.CTkFrame(win, fg_color="#FFFFFF"); header.pack(fill="x", padx=16, pady=(12, 8))
        ctk.CTkLabel(header, text="แก้ไขสินค้า", font=H1, text_color="#111827").pack(side="left")

        # เนื้อหาเลื่อน
        body = ctk.CTkScrollableFrame(win, fg_color="#FFFFFF")
        body.pack(fill="both", expand=True, padx=16, pady=(0,16))

        # รูปหน้าปก
        img_row = ctk.CTkFrame(body, fg_color="#FFFFFF"); img_row.pack(fill="x", pady=(0,6))
        ctk.CTkLabel(img_row, text="รูปหน้าปก", font=F16B, text_color="#111827").pack(anchor="w")
        cover_preview = ctk.CTkLabel(img_row, text=""); cover_preview.pack(anchor="w", pady=(6,4))

        def _refresh_cover_preview(path):
            try:
                thumb = make_cover_ctkimage(path, box_w=96, box_h=96, bg="#F5F5F5")
                cover_preview.configure(image=thumb); cover_preview.image = thumb
            except:
                cover_preview.configure(image=None, text="(ไม่มีรูป)")

        _refresh_cover_preview(cur_cover)
        selected_cover = {"path": cur_cover}

        def pick_cover():
            f = filedialog.askopenfilename(
                title="เลือกไฟล์รูปหน้าปก",
                filetypes=[("Images","*.png;*.jpg;*.jpeg;*.webp;*.bmp")]
            )
            if f:
                selected_cover["path"] = f
                _refresh_cover_preview(f)

        ctk.CTkButton(img_row, text="เปลี่ยนรูปหน้าปก…", fg_color="transparent", hover=False,
                      text_color="#111827", corner_radius=0, font=F16B, command=pick_cover
                      ).pack(anchor="w", pady=(2,10))

        # รูปเพิ่มเติม
        extras_row = ctk.CTkFrame(body, fg_color="#FFFFFF"); extras_row.pack(fill="x", pady=(6,2))
        ctk.CTkLabel(extras_row, text="รูปภาพเพิ่มเติม", font=F16B, text_color="#111827").pack(anchor="w")
        extras_info = ctk.CTkLabel(extras_row, text=f"{len(cur_extras)} รูป", font=F16, text_color="#6B7280")
        extras_info.pack(anchor="w", pady=(4,6))
        picked_extras = {"paths": cur_extras[:]}

        def pick_extras():
            fs = filedialog.askopenfilenames(
                title="เลือกรูปเพิ่มเติม (เลือกได้หลายไฟล์)",
                filetypes=[("Images","*.png;*.jpg;*.jpeg;*.webp;*.bmp")]
            )
            if fs:
                picked_extras["paths"] = list(fs)
                extras_info.configure(text=f"{len(picked_extras['paths'])} รูป")

        ctk.CTkButton(extras_row, text="จัดการรูปเพิ่มเติม…", fg_color="transparent", hover=False,
                      text_color="#111827", corner_radius=0, font=F16B, command=pick_extras
                      ).pack(anchor="w", pady=(0,10))

        # helper สร้าง entry
        def _entry_row(label, initial=""):
            fr = ctk.CTkFrame(body, fg_color="#FFFFFF"); fr.pack(fill="x", pady=(4,0))
            ctk.CTkLabel(fr, text=label, font=F16B, text_color="#111827").pack(anchor="w")
            ent = ctk.CTkEntry(fr, height=36, corner_radius=8, font=F16, fg_color="white")
            ent.pack(fill="x", pady=(6,8))
            if initial not in (None, ""):
                ent.insert(0, str(initial))
            return ent

        name_ent  = _entry_row("ชื่อสินค้า", cur_name)
        price_ent = _entry_row("ราคาสินค้า", f"{cur_price:.2f}")
        try: attach_baht_formatter(price_ent)
        except: pass
        cat_ent   = _entry_row("หมวดหมู่", cur_cat)

        # รายละเอียดเพิ่มเติม
        ctk.CTkLabel(body, text="รายละเอียดเพิ่มเติม", font=F16B, text_color="#111827").pack(anchor="w", pady=(4,0))
        desc_box = ctk.CTkTextbox(body, height=160, font=F16, fg_color="white", text_color="#111827")
        desc_box.pack(fill="both", expand=True, pady=(6,10))
        try:
            desc_box.configure(state="normal")
            if cur_desc:
                desc_box.insert("1.0", str(cur_desc))
            desc_box.focus_set()
        except:
            pass

        # ปุ่มล่าง
        btns = ctk.CTkFrame(body, fg_color="#FFFFFF"); btns.pack(fill="x", pady=(8,0))
        def _close():
            try: win.grab_release()
            except: pass
            win.destroy()

        def do_cancel(*_): _close()

        def do_save(*_):
            new_name = name_ent.get().strip()
            new_cat  = cat_ent.get().strip()
            new_desc = desc_box.get("1.0","end").strip()

            # parse ราคา
            text_price = price_ent.get()
            try:
                cleaner = globals().get("_money_clean")
                cleaned = cleaner(text_price) if callable(cleaner) else text_price
                new_price = float(str(cleaned).replace(",", "").strip())
            except:
                fancy_alert("รูปแบบราคาไม่ถูกต้อง", "กรุณากรอกราคาเป็นตัวเลข", "ปิด")
                return

            cover_path = selected_cover["path"] or None
            extra_paths = picked_extras["paths"] if isinstance(picked_extras["paths"], (list,tuple)) else []

            ok, msg = cardplayer.update_product_fields(
                pid,
                name=new_name, price=new_price, category=new_cat,
                description=new_desc, cover_image=cover_path, extra_images=list(extra_paths)
            )

            if ok:
                try: _refresh_all_views()
                except Exception as e: print("[WARN] refresh failed:", e)
                _close()
                fancy_alert("สำเร็จ", "อัปเดตข้อมูลสินค้าเรียบร้อย", "โอเค", color="#1A9F6B")
            else:
                fancy_alert("บันทึกไม่สำเร็จ", msg or "อัปเดตไม่สำเร็จ", "ปิด")

        ctk.CTkButton(btns, text="ยกเลิก", fg_color="transparent", hover=False,
                      text_color="#111827", corner_radius=0, font=F16B, command=do_cancel
                     ).pack(side="left", padx=4)
        ctk.CTkButton(btns, text="บันทึก", fg_color="transparent", hover=False,
                      text_color="#1A9F6B", corner_radius=0, font=F16B, command=do_save
                     ).pack(side="left", padx=4)

        # จัดกลาง + เปิดแสดง + grab ตอนจบ (ลดโอกาสค้าง)
        center_fixed_window(win, 1280, 720, app)
        win.deiconify()
        win.lift()
        win.focus_force()
        win.grab_set()
        win.protocol("WM_DELETE_WINDOW", do_cancel)  # ปิดด้วย X = cancel

        # คีย์ลัด
        win.bind("<Return>", do_save)
        win.bind("<Escape>", lambda e: do_cancel())

        # ย้ำจัดกลางอีกครั้งหลัง layout เสถียร
        win.after(60, lambda: center_fixed_window(win, 1280, 720, app))

    except Exception as e:
        # ถ้ามี error กลางทาง ให้ปล่อย grab และปิด popup เพื่อไม่ให้แอปค้าง
        try: win.grab_release()
        except: pass
        try: win.destroy()
        except: pass
        fancy_alert("เกิดข้อผิดพลาด", f"{e}", "ปิด", color="#BC0003")
        return


def _safe_call(fname: str, *args, **kwargs):
    fn = globals().get(fname)
    if callable(fn):
        try:
            fn(*args, **kwargs)
        except Exception as e:
            print(f"[WARN] {fname} raised:", e)

def _refresh_all_views():
    """
    เรียกทุกชื่อฟังก์ชันรีเฟรชที่พบเจอบ่อย ๆ
    ใส่เผื่อไว้หลายชื่อเพื่อให้ตรงกับโปรเจ็กต์จริงของคุณ
    """
    for fn in [
        "rebuild_stock_list",
        "rebuild_home_products",
        "rebuild_category_products",
        "reload_home_products",
        "reload_category_view",
        "render_products_home",
        "render_products_by_category",
    ]:
        _safe_call(fn)

# ==== ADD ปุ่มข้อความล้วน (transparent) ====
QTY_COL_W = 140
INDEX_COL_W = 40
ROW_IMG_W, ROW_IMG_H = 64, 64
ROW_XPAD, ROW_YPAD  = 8, 4
BTN_SIZE           = (28, 28)
NUM_LABEL_W        = 36


def rebuild_stock_list():
    # ล้างของเก่า
    for w in list(stock_area.winfo_children()):
        w.destroy()

    # ดึงสินค้าจาก DB
    try:
        items = cardplayer.list_products(order_by="name ASC")
    except Exception as e:
        ctk.CTkLabel(stock_area, text=f"โหลดสินค้าไม่สำเร็จ: {e}", text_color="#DC2626").pack(anchor="w", padx=8, pady=8)
        return

    # ฟอนต์ & สี (ลดขนาด)
    F14   = ctk.CTkFont(family="DB Adman X", size=14)
    F14B  = ctk.CTkFont(family="DB Adman X", size=14, weight="bold")
    NAMEF = ctk.CTkFont(family="DB Adman X", size=16, weight="bold")

    TXT     = "#111827"
    MUTED   = "#6B7280"
    HOVER   = "#F3F4F6"
    GREEN   = "#16A34A"   # สีตัวหนังสือ "บันทึก"
    DANGER  = "#DC2626"   # สีตัวหนังสือ "ลบ"

    # หัวตาราง
    head = ctk.CTkFrame(stock_area, fg_color="#FFFFFF")
    head.pack(fill="x", padx=4, pady=(0,6))
    ctk.CTkLabel(head, text="ลำดับ",        width=32, font=F14B, text_color=TXT).pack(side="left", padx=(4,2))
    ctk.CTkLabel(head, text="สินค้า",             font=F14B, text_color=TXT).pack(side="left", padx=8)
    ctk.CTkLabel(head, text="ราคา",              font=F14B, text_color=TXT).pack(side="left", padx=8)
    ctk.CTkLabel(head, text="สต็อก",             font=F14B, text_color=TXT).pack(side="left", padx=8)
    ctk.CTkLabel(head, text="การจัดการ",          font=F14B, text_color=TXT).pack(side="right", padx=8)

    def _baht(v):
        try: return f"฿ {float(v):,.0f}"
        except: return f"฿ {v}"

    def _call_set_stock(pid, new_stock, old_stock=None):
        """
        ตั้งค่าสต็อกเป็น 'ค่าใหม่' แบบตรงๆ
        - ถ้ามี set_product_stock / set_stock ให้เรียกตัวนั้นก่อน (absolute)
        - ถ้ามีแค่ update_stock(delta) จะคำนวณ delta = new - old แล้วเรียกแทน
        คืนค่าเป็น (ok, msg)
        """
        # absolute first
        for fn in ("set_product_stock", "set_stock"):
            if hasattr(cardplayer, fn):
                res = getattr(cardplayer, fn)(pid, int(new_stock))
                if isinstance(res, tuple): return (bool(res[0]), res[1] if len(res) > 1 else "")
                return (bool(res), "")

        # fallback → only update_stock(delta) is available
        if hasattr(cardplayer, "update_stock"):
            if old_stock is None:
                # พยายามอ่าน current จาก DB
                try:
                    cur = cardplayer.get_connection().cursor()
                    cur.execute("SELECT stock FROM products WHERE id=?", (pid,))
                    row = cur.fetchone()
                    old_stock = int(row[0]) if row else 0
                except:
                    old_stock = 0
            delta = int(new_stock) - int(old_stock or 0)
            res = cardplayer.update_stock(pid, delta)
            if isinstance(res, tuple): return (bool(res[0]), res[1] if len(res) > 1 else "")
            return (bool(res), "")

        return (False, "ไม่พบเมธอดตั้ง STOCK ใน cardplayer.py")

    def _call_delete_product(pid):
        for fn in ("delete_product", "remove_product"):
            if hasattr(cardplayer, fn):
                res = getattr(cardplayer, fn)(pid)
                if isinstance(res, tuple): return (bool(res[0]), res[1] if len(res) > 1 else "")
                return (bool(res), "")
        return (False, "ไม่พบฟังก์ชันลบสินค้าใน cardplayer.py")
    
    def _do_save_qty(pid: int, old_stock: int):
        v = _product_qty_vars.get(pid)
        new_val = int(v.get()) if v else 0
        ok, msg = _call_set_stock(pid, new_val, old_stock)
        if ok:
            rebuild_stock_list()
            fancy_alert("บันทึก STOCK", "อัปเดต STOCK แล้ว", "ปิด", color="#1A9F6B")
        else:
            fancy_alert("บันทึกไม่สำเร็จ", msg or "ปรับ STOCK ไม่สำเร็จ", "ปิด")

    # วาดรายการ
    for idx, p in enumerate(items, start=1):
        row = ctk.CTkFrame(stock_area, fg_color="#FFFFFF", corner_radius=8, border_width=1, border_color="#E5E7EB")
        row.pack(fill="x", padx=ROW_XPAD, pady=ROW_YPAD)

        # ใช้ grid เพื่อบังคับแนวคอลัมน์ให้เท่ากันทุกแถว
        # คอลัมน์: 0=ลำดับ | 1=รูป | 2=ข้อมูล | 3=qty | 4=actions
        row.grid_columnconfigure(0, minsize=INDEX_COL_W)
        row.grid_columnconfigure(1, minsize=ROW_IMG_W + 8)
        row.grid_columnconfigure(2, weight=1)               # ขยายได้
        row.grid_columnconfigure(3, minsize=QTY_COL_W)       # คงที่สำหรับ − [n] +
        row.grid_columnconfigure(4, minsize=150)             # พื้นที่ปุ่มข้อความ
        
        ctk.CTkLabel(
        row, text=f"{idx}.", width=INDEX_COL_W,
        font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"), text_color=TXT, anchor="center"
        ).grid(row=0, column=0, sticky="w", padx=(10,0), pady=ROW_YPAD)

        # รูป (กำหนดความสูงให้การ์ดเตี้ยพอดีรูป)
        left = ctk.CTkFrame(row, fg_color="#FFFFFF")
        left.grid(row=0, column=1, sticky="w", padx=8, pady=ROW_YPAD)
        thumb = make_cover_ctkimage(p.get("cover_image") or "", box_w=ROW_IMG_W, box_h=ROW_IMG_H, bg="#F5F5F5")
        ctk.CTkLabel(left, image=thumb, text="").pack()

        # ชื่อ + ราคา + สต็อกจริง (ข้อมูลกลาง)
        mid = ctk.CTkFrame(row, fg_color="#FFFFFF")
        mid.grid(row=0, column=2, sticky="w", padx=8, pady=ROW_YPAD)

        ctk.CTkLabel(mid, text=p["name"], font=NAMEF, text_color=TXT, anchor="w", justify="left",
                     wraplength=420  # จำกัดความกว้างเพื่อกันขึ้นบรรทัดยาวเกิน
                     ).pack(anchor="w")

        price_line = ctk.CTkFrame(mid, fg_color="#FFFFFF"); price_line.pack(anchor="w")
        has_promo = truthy(p.get("promo_active")) and str(p.get("promo_price") or "").strip() != ""
        if has_promo:
            ctk.CTkLabel(price_line, text=strike_text(_baht(p["price"])), font=F14,  text_color="#9CA3AF").pack(side="left")
            ctk.CTkLabel(price_line, text="  →  ",                     font=F14,  text_color=TXT).pack(side="left")
            ctk.CTkLabel(price_line, text=_baht(p["promo_price"]),     font=F14B, text_color="#E11D2A").pack(side="left")
        else:
            ctk.CTkLabel(price_line, text=_baht(p["price"]),           font=F14B, text_color="#0078FF").pack(side="left")

        ctk.CTkLabel(mid, text=f"Stock : {int(p.get('stock') or 0)} ชิ้น", font=F14, text_color=MUTED
                    ).pack(anchor="w", pady=(2,0))

        # คอลัมน์ปรับสต็อก (− [จำนวน] +) — ให้ “อยู่กลางแนวตั้ง” ตรงทุกแถว
        qty_col = ctk.CTkFrame(row, fg_color="#FFFFFF")
        qty_col.grid(row=0, column=3, sticky="e", padx=(0, 8), pady=ROW_YPAD)

        pid = int(p["id"])
        qty_var = register_stock_row(pid, int(p.get("stock", 0)))

        ctk.CTkButton(
            qty_col, text="−", width=BTN_SIZE[0], height=BTN_SIZE[1],
            fg_color="transparent", hover=False, text_color="#111827",
            command=lambda pid=pid: adjust_stock(pid, -1)
        ).pack(side="left", padx=(0, 6))

        ctk.CTkLabel(
            qty_col, textvariable=qty_var, width=10, anchor="center", font=F14
        ).pack(side="left")

        ctk.CTkButton(
            qty_col, text="+", width=BTN_SIZE[0], height=BTN_SIZE[1],
            fg_color="transparent", hover=False, text_color="#111827",
            command=lambda pid=pid: adjust_stock(pid, +1)
        ).pack(side="left", padx=(6, 0))

        # ปุ่มข้อความ (โปรโมชั่น | แก้ไข | บันทึก | ลบ)
        actions = ctk.CTkFrame(row, fg_color="#FFFFFF")
        actions.grid(row=0, column=4, sticky="e", padx=(0, 10), pady=ROW_YPAD)

        ctk.CTkButton(
            actions, text="โปรโมชั่น", font=F14B,
            fg_color="transparent", hover=False, text_color=TXT, corner_radius=0, width=0,
            command=lambda pp=p: show_promo_dialog(pp)
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            actions, text="แก้ไข", font=F14B,
            fg_color="transparent", hover=False, text_color=TXT, corner_radius=0, width=0,
            command=lambda pp=p: show_edit_dialog(pp)
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            actions, text="บันทึก", font=F14B,
            fg_color="transparent", hover=False, text_color="#16A34A", corner_radius=0, width=0,
            command=lambda pid=pid, old=int(p.get("stock") or 0): _do_save_qty(pid, old)
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            actions, text="ลบ", font=F14B,
            fg_color="transparent", hover=False, text_color="#DC2626", corner_radius=0, width=0,
            command=lambda pid=pid, name=p["name"]: (
                (lambda ok_msg: (rebuild_stock_list(), fancy_alert("ลบแล้ว", f"ลบสินค้า: {name}", "ปิด", color="#1A9F6B"))
            if ok_msg[0] else fancy_alert("ลบไม่สำเร็จ", ok_msg[1] or "", "ปิด"))(_call_delete_product(pid))
            )
        ).pack(side="left", padx=6)

# =====================[ SALES SUMMARY PAGE (ADMIN) ]=====================  # <<< NEW
import datetime as _dt
import json as _json

# ---------------- SALES SUMMARY (UPDATED) ----------------

sales_summary_scroll = ctk.CTkScrollableFrame(sales_summary_frame, fg_color="#FFFFFF", corner_radius=0)
sales_summary_scroll.pack(fill="both", expand=True)

# ---------- Header ----------
sales_summary_header = ctk.CTkFrame(sales_summary_scroll, fg_color="#FFFFFF", corner_radius=0, height=88)
sales_summary_header.pack(fill="x"); sales_summary_header.pack_propagate(False)

sep = ctk.CTkFrame(sales_summary_scroll, height=1, fg_color="#E5E7EB", corner_radius=0)
sep.pack(fill="x", padx=30, pady=(0,12))

ctk.CTkLabel(
    sales_summary_header,
    text="สรุปข้อมูลซื้อขาย",
    font=ctk.CTkFont(family="DB Adman X", size=44, weight="bold"),
    text_color="#BC0003"
).pack(anchor="w", padx=30, pady=20)

filter_wrap = ctk.CTkFrame(sales_summary_scroll, fg_color="#FFFFFF", corner_radius=12)
filter_wrap.pack(fill="x", padx=30, pady=(0,16))
for i in range(7):
    filter_wrap.grid_columnconfigure(i, weight=0)
filter_wrap.grid_columnconfigure(3, weight=1)

def _is_admin():
    return str(CURRENT_ROLE or "").lower() == "admin"

def _parse_dt_safe(s: str) -> _dt.datetime|None:
    if not s: return None
    s = str(s).strip().replace("T"," ").replace("Z","")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d"):
        try: return _dt.datetime.strptime(s, fmt)
        except: pass
    try:
        return _dt.datetime.fromisoformat(s)
    except:
        return None

def _status_success(s: str) -> bool:
    # ใช้ฟังก์ชันเดิมถ้ามี
    try:
        return is_delivery_success(s)
    except:
        s = (s or "").strip()
        return any(k in s for k in ["สำเร็จ","ส่งสินค้าสำเร็จ","เสร็จสิ้น","complete","delivered","success"])

def _daterange_for_mode(mode: str, d: int, m: int, y: int) -> tuple[_dt.datetime,_dt.datetime]:
    # mode: 'day' | 'month' | 'year'
    if mode == "day":
        start = _dt.datetime(y, m, d, 0, 0, 0)
        end   = start + _dt.timedelta(days=1)
    elif mode == "month":
        start = _dt.datetime(y, m, 1, 0, 0, 0)
        if m == 12:
            end = _dt.datetime(y+1, 1, 1, 0, 0, 0)
        else:
            end = _dt.datetime(y, m+1, 1, 0, 0, 0)
    else:  # 'year'
        start = _dt.datetime(y, 1, 1, 0, 0, 0)
        end   = _dt.datetime(y+1, 1, 1, 0, 0, 0)
    return start, end

def _fetch_orders_between(start_dt: _dt.datetime, end_dt: _dt.datetime) -> list[dict]:
    """
    ดึงรายการออเดอร์แล้วคัดกรองตามช่วงเวลา
    รองรับหลายชื่อฟังก์ชันใน cardplayer; ถ้าไม่มี จะลอง list_user_orders ของทุก user จาก list_users()
    NOTE: ฟังก์ชันนี้ *อ่านอย่างระมัดระวัง* เพื่อไม่ไปเปลี่ยน DB
    """
    orders: list[dict] = []

    # 1) ลองหาเมธอดรวมระดับแอดมิน
    candidates = [
        "admin_list_orders", "list_all_orders", "list_orders", "list_orders_range", "get_all_orders"
    ]
    for fn in candidates:
        if hasattr(cardplayer, fn):
            try:
                res = getattr(cardplayer, fn)()  # ให้ได้ list ทั้งหมดก่อน แล้วเราคัดช่วงเวลาเอง
                if isinstance(res, list): 
                    orders = res
                    break
            except Exception:
                pass

    # 2) ถ้ายังไม่ได้ ใช้ราย user
    if not orders:
        users = []
        for fn in ("list_users","get_all_users","list_all_users"):
            if hasattr(cardplayer, fn):
                try:
                    users = getattr(cardplayer, fn)() or []
                    break
                except Exception:
                    pass
        usernames = []
        # ปกติ users อาจเป็น list[str] หรือ list[dict]
        for u in (users or []):
            if isinstance(u, dict): 
                usernames.append(u.get("username") or u.get("name") or "")
            else: 
                usernames.append(str(u))
        usernames = [u for u in usernames if u]

        # ดึงของแต่ละ user
        for uname in usernames or []:
            for fn in ("list_user_orders","get_orders_by_user","get_user_orders"):
                if hasattr(cardplayer, fn):
                    try:
                        res = getattr(cardplayer, fn)(uname) or []
                        if isinstance(res, list): 
                            orders.extend(res)
                        break
                    except Exception:
                        pass

    # 3) กรองช่วงเวลา
    out = []
    for od in orders or []:
        dt = _parse_dt_safe(od.get("created_at",""))
        if not dt: 
            # ถ้าไม่มีวัน ให้ยอมแสดง (กันข้อมูลหาย) แต่ไม่ฟิลเตอร์เวลา
            out.append(od) 
            continue
        if start_dt <= dt < end_dt:
            out.append(od)
    return out

def _extract_total_from_order(od: dict) -> float:
    """
    ดึงยอดรวมแต่ละออเดอร์ให้ฉลาดขึ้น
    เผื่อใช้ชื่อ key ไม่ตรง เช่น grand_total / total_price ฯลฯ
    """
    for key in ("grand_total","total","total_price","final_total","net_total","total_with_vat","amount"):
        v = od.get(key)
        if v in (None, "", 0, 0.0):
            continue
        try:
            return float(v)
        except Exception:
            continue

    # fallback: รวมจาก items
    items = od.get("items")
    if not items:
        raw = od.get("items_json") or od.get("cart_json") or ""
        if isinstance(raw, str) and raw.strip():
            try:
                items = _json.loads(raw)
            except Exception:
                items = []
        else:
            items = []

    total = 0.0
    for it in items or []:
        try:
            qty = float(it.get("qty") or it.get("quantity") or it.get("amount") or 0)
            price = float(it.get("unit_price") or it.get("price") or it.get("unitPrice") or 0)
        except Exception:
            continue
        total += qty * price
    return total

def _aggregate_orders(orders: list[dict]) -> tuple[float,int,dict]:
    """
    return:
      - total_revenue: float (เฉพาะสถานะสำเร็จ)
      - total_qty: int (รวมจำนวนชิ้น เฉพาะสถานะสำเร็จ)
      - products: dict[name] = {'qty':int, 'rev':float}
    """
    total_revenue = 0.0
    total_qty = 0
    products: dict[str,dict] = {}
    for od in orders or []:
        st = str(od.get("status",""))
        if not _status_success(st):
            continue

        # ยอดรวมต่อออเดอร์
        total_revenue += _extract_total_from_order(od)

        # แตกออกเป็นรายสินค้า
        items = od.get("items")
        if not items:
            raw = od.get("items_json") or od.get("cart_json") or ""
            if isinstance(raw, str) and raw.strip():
                try:
                    items = _json.loads(raw)
                except Exception:
                    items = []
            else:
                items = []
        for it in items or []:
            name = it.get("name") or f"สินค้า #{it.get('product_id','')}"
            try:
                qty = int(float(it.get("qty") or it.get("quantity") or it.get("amount") or 0))
            except Exception:
                qty = 0
            try:
                unit = float(it.get("unit_price") or it.get("price") or it.get("unitPrice") or 0)
            except Exception:
                unit = 0.0
            rev = qty * unit
            total_qty += qty
            row = products.setdefault(name, {"qty":0, "rev":0.0})
            row["qty"] += qty
            row["rev"] += rev
    return total_revenue, total_qty, products

def _fmt_baht(v: float) -> str:
    try: 
        return f"฿ {float(v):,.2f}"
    except Exception: 
        return f"฿ {v}"

_TH_MONTHS = ["ม.ค.","ก.พ.","มี.ค.","เม.ย.","พ.ค.","มิ.ย.","ก.ค.","ส.ค.","ก.ย.","ต.ค.","พ.ย.","ธ.ค."]

# ถ้าไม่ใช่แอดมิน ให้ปิดหน้านี้
if not _is_admin():
    block = ctk.CTkFrame(sales_summary_scroll, fg_color="#FFFFFF", corner_radius=0)
    block.pack(fill="both", expand=True, padx=30, pady=(0,30))
    ctk.CTkLabel(
        block, 
        text="* หน้านี้สำหรับผู้ดูแลระบบเท่านั้น", 
        font=ctk.CTkFont(family="DB Adman X", size=20), 
        text_color="#DC2626"
    ).pack(pady=20, anchor="w")

else:
    # ---------- Filter Bar ----------
    mode_var = tk.StringVar(value="day")

    def _make_seg(parent, variable):
        base_kwargs = dict(
            values=["day","month","year"],
            variable=variable,
            font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
            fg_color="#F3F4F6",
            # fallback สำหรับ CTk เก่าที่เปลี่ยนสีตัวอักษรไม่ได้ → ใช้พื้นแดงอ่อนให้อ่านชัด
            selected_color="#FECACA",
            unselected_color="#E5E7EB",
            corner_radius=10,
            width=240, height=36,
        )
        try:
            # ถ้าเป็น CTk เวอร์ชันใหม่ จะเข้า try นี้ได้
            return ctk.CTkSegmentedButton(
                parent, **base_kwargs,
                selected_text_color="white",
                unselected_text_color="#111827",
            )
        except TypeError:
            # เวอร์ชันเก่า: ไม่มี selected_text_color/unselected_text_color
            return ctk.CTkSegmentedButton(
                parent, **base_kwargs,
                text_color="#111827",
            )

    seg = _make_seg(filter_wrap, mode_var)
    seg.set("day")
    #seg.grid(row=0, column=0, padx=(16,10), pady=16, sticky="w")

    # ปุ่มเปิดหน้าดูข้อความจากลูกค้า (เฉพาะแอดมิน)
    msg_btn = ctk.CTkButton(
        filter_wrap,
        text="ข้อความจากลูกค้า",
        font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
        fg_color="#BC0003",
        hover_color="#991B1B",
        text_color="white",
        corner_radius=10,
        height=40,
        command=lambda: ContactMessagesPopup(app),
    )
    msg_btn.grid(row=0, column=0, padx=(16,10), pady=16, sticky="w")

    # ตัวเลือกวัน/เดือน/ปี (ไม่พึ่ง lib ภายนอก)
    today = _dt.datetime.now()

    day_opt   = ctk.CTkOptionMenu(
        filter_wrap, 
        values=[str(i) for i in range(1,32)],
        variable=tk.StringVar(value=str(today.day)),
        width=80, height=36,
        font=ctk.CTkFont(family="DB Adman X", size=14)
    )
    mon_opt   = ctk.CTkOptionMenu(
        filter_wrap, 
        values=[f"{i:02d} - {_TH_MONTHS[i-1]}" for i in range(1,13)],
        variable=tk.StringVar(value=f"{today.month:02d} - {_TH_MONTHS[today.month-1]}"),
        width=160, height=36,
        font=ctk.CTkFont(family="DB Adman X", size=14)
    )
    year_opt  = ctk.CTkOptionMenu(
        filter_wrap, 
        values=[str(y) for y in range(today.year-4, today.year+2)],
        variable=tk.StringVar(value=str(today.year)),
        width=120, height=36,
        font=ctk.CTkFont(family="DB Adman X", size=14)
    )

    # วาง option menus
    #day_opt.grid(row=0, column=1, padx=6)
    #mon_opt.grid(row=0, column=2, padx=6)
    #year_opt.grid(row=0, column=3, padx=6)

    # ปุ่มปฏิทิน (ใช้ได้ถ้ามี tkcalendar)
    has_tkcal = False
    try:
        from tkcalendar import Calendar  # type: ignore
        has_tkcal = True
    except Exception:
        has_tkcal = False

    def _open_calendar():
        if not has_tkcal: 
            fancy_alert("ปฏิทิน", "ไม่ได้ติดตั้ง tkcalendar — ใช้เมนูวัน/เดือน/ปี ด้านบนแทน", "ปิด")
            return
        top = ctk.CTkToplevel(app); top.title("เลือกวันที่"); top.grab_set()
        cal = Calendar(top, selectmode='day', date_pattern='yyyy-mm-dd')
        cal.pack(padx=10, pady=10)
        def _pick():
            v = cal.get_date()  # 'YYYY-MM-DD'
            y, m, d = [int(x) for x in v.split("-")]
            seg.set("day"); mode_var.set("day")
            day_opt.set(str(d))
            mon_opt.set(f"{m:02d} - {_TH_MONTHS[m-1]}")
            year_opt.set(str(y))
            top.destroy()
        tk.Button(top, text="เลือก", command=_pick).pack(pady=8)

    cal_btn = ctk.CTkButton(
        filter_wrap, 
        text=("ปฏิทิน" if has_tkcal else "ปฏิทิน (ต้องติดตั้ง tkcalendar)"),
        width=140, height=36, fg_color="#E5E7EB", hover_color="#D1D5DB",
        text_color="#111827",
        font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
        corner_radius=8, 
        command=_open_calendar
    )
    cal_btn.grid(row=0, column=4, padx=(6,0))

    def _get_inputs():
        mode = mode_var.get()  # 'day'/'month'/'year'
        # แกะค่า
        try: d = int(day_opt.get())
        except Exception: d = today.day
        try: m = int((mon_opt.get() or "1").split()[0])
        except Exception: m = today.month
        try: y = int(year_opt.get())
        except Exception: y = today.year
        return mode, d, m, y

    # ---------- กราฟแนวโน้มยอดขาย ----------
    # ใช้ matplotlib ถ้ามี (ไม่บังคับ)
    try:
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        from matplotlib import rcParams

        # ตั้งฟอนต์เริ่มต้นของ matplotlib ให้รองรับภาษาไทย
        rcParams["font.family"] = "DB Adman X"   # ถ้าไม่มีฟอนต์นี้ ลองเปลี่ยนเป็น "Tahoma" หรือ "TH Sarabun New"
        HAVE_MPL = True
    except Exception:
        HAVE_MPL = False
    trend_ax = None
    trend_canvas = None

    if HAVE_MPL:
        trend_wrap = ctk.CTkFrame(sales_summary_scroll, fg_color="#FFFFFF", corner_radius=12)
        trend_wrap.pack(fill="both", expand=False, padx=30, pady=(0,10))

        head_tr = ctk.CTkFrame(trend_wrap, fg_color="#0EA5E9", corner_radius=12, height=40)
        head_tr.pack(fill="x"); head_tr.pack_propagate(False)
        ctk.CTkLabel(
            head_tr, 
            text="กราฟแนวโน้มรายได้ (ตามช่วงที่เลือก)", 
            text_color="white",
            font=ctk.CTkFont(family="DB Adman X", size=20, weight="bold")
        ).pack(anchor="w", padx=16)

        fig = Figure(figsize=(6, 2.4), dpi=100)
        trend_ax = fig.add_subplot(111)
        trend_ax.set_ylabel("ยอดขาย (บาท)")
        trend_ax.set_xlabel("ช่วงเวลา")
        trend_ax.grid(True, linestyle="--", alpha=0.3)

        trend_canvas = FigureCanvasTkAgg(fig, master=trend_wrap)
        trend_canvas.get_tk_widget().pack(fill="both", expand=True, padx=12, pady=10)
    else:
        trend_wrap = ctk.CTkFrame(sales_summary_scroll, fg_color="#FFFFFF", corner_radius=12)
        trend_wrap.pack(fill="x", expand=False, padx=30, pady=(0,10))
        ctk.CTkLabel(
            trend_wrap, 
            text="* ต้องติดตั้ง matplotlib เพื่อแสดงกราฟแนวโน้ม", 
            font=ctk.CTkFont(family="DB Adman X", size=16), 
            text_color="#6B7280"
        ).pack(padx=16, pady=16, anchor="w")

    def _build_trend_points(orders: list[dict], mode: str):
        tmp = {}
        key_order = {}
        for od in orders or []:
            if not _status_success(od.get("status","")):
                continue
            dt = _parse_dt_safe(od.get("created_at",""))
            if not dt:
                continue
            val = _extract_total_from_order(od)
            if mode == "day":
                label = dt.strftime("%H:%M")
                key = dt
            elif mode == "month":
                label = dt.strftime("%d/%m")
                key = dt.date()
            else:  # year
                label = _TH_MONTHS[dt.month-1]
                key = (dt.year, dt.month)
            tmp[label] = tmp.get(label, 0.0) + val
            key_order[label] = key

        labels_sorted = sorted(tmp.keys(), key=lambda lb: key_order[lb])
        values_sorted = [tmp[lb] for lb in labels_sorted]
        return labels_sorted, values_sorted

    def _update_trend_chart(orders: list[dict], mode: str):
        if not (HAVE_MPL and trend_ax and trend_canvas):
            return
        xs, ys = _build_trend_points(orders, mode)
        trend_ax.clear()
        if xs:
            trend_ax.plot(xs, ys, marker="o")
            trend_ax.set_ylabel("ยอดขาย (บาท)")
            trend_ax.set_xlabel("ช่วงเวลา")
            trend_ax.grid(True, linestyle="--", alpha=0.3)
            trend_ax.tick_params(axis="x", rotation=45)
        else:
            trend_ax.text(
                0.5, 0.5, 
                "ไม่มีข้อมูลในช่วงที่เลือก", 
                ha="center", va="center", 
                transform=trend_ax.transAxes
            )
            trend_ax.set_xticks([])
            trend_ax.set_yticks([])
        trend_canvas.draw_idle()

    # ---------- KPI Cards ----------
    kpi_wrap = ctk.CTkFrame(sales_summary_scroll, fg_color="#FFFFFF", corner_radius=0)
    kpi_wrap.pack(fill="x", padx=30, pady=(0,10))

    kpi1 = ctk.CTkFrame(kpi_wrap, fg_color="#1A9F6B", corner_radius=14, border_width=0)
    kpi2 = ctk.CTkFrame(kpi_wrap, fg_color="#0EA5E9", corner_radius=14, border_width=0)
    kpi1.pack(side="left", fill="x", expand=True, padx=(0,8), pady=6)
    kpi2.pack(side="left", fill="x", expand=True, padx=(8,0), pady=6)

    ctk.CTkFrame(kpi1, height=4, fg_color="#FFFFFF", corner_radius=14).pack(fill="x", side="top", pady=(0,6))
    ctk.CTkFrame(kpi2, height=4, fg_color="#FFFFFF", corner_radius=14).pack(fill="x", side="top", pady=(0,6))

    kpi1_title = ctk.CTkLabel(
        kpi1, text="รายได้ทั้งหมด", text_color="white",
        font=ctk.CTkFont(family="DB Adman X", size=22, weight="bold")
    )
    kpi1_val   = ctk.CTkLabel(
        kpi1, text="฿ 0.00", text_color="white",
        font=ctk.CTkFont(family="DB Adman X", size=36, weight="bold")
    )
    kpi1_title.pack(anchor="w", padx=18, pady=(16,0))
    kpi1_val.pack(anchor="w", padx=18, pady=(2,16))

    kpi2_title = ctk.CTkLabel(
        kpi2, text="ยอดขายทั้งหมด (ชิ้น)", text_color="white",
        font=ctk.CTkFont(family="DB Adman X", size=22, weight="bold")
    )
    kpi2_val   = ctk.CTkLabel(
        kpi2, text="0", text_color="white",
        font=ctk.CTkFont(family="DB Adman X", size=36, weight="bold")
    )
    kpi2_title.pack(anchor="w", padx=18, pady=(16,0))
    kpi2_val.pack(anchor="w", padx=18, pady=(2,16))

    # ---------- ตารางสินค้าที่ขาย ----------
    table_wrap = ctk.CTkFrame(sales_summary_scroll, fg_color="#FFFFFF", corner_radius=12)
    table_wrap.pack(fill="both", expand=True, padx=30, pady=(10,30))

    head = ctk.CTkFrame(table_wrap, fg_color="#BC0003", corner_radius=12, height=52)
    head.pack(fill="x"); head.pack_propagate(False)
    ctk.CTkLabel(
        head, 
        text="จำนวนสินค้าและรายได้ (ตามช่วงที่เลือก)", 
        text_color="white",
        font=ctk.CTkFont(family="DB Adman X", size=20, weight="bold")
    ).pack(anchor="w", padx=16)

    table_body = ctk.CTkScrollableFrame(table_wrap, fg_color="#FFFFFF", corner_radius=0)
    table_body.pack(fill="both", expand=True, padx=12, pady=12)

    # Header row
    row0 = ctk.CTkFrame(table_body, fg_color="#F3F4F6", corner_radius=8)
    row0.pack(fill="x", pady=(0,6))
    ctk.CTkLabel(
        row0, text="สินค้า", width=460,
        font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold")
    ).pack(side="left", padx=10, pady=10)
    ctk.CTkLabel(
        row0, text="จำนวน (ชิ้น)", width=120, anchor="e",
        font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold")
    ).pack(side="left", padx=10, pady=10)
    ctk.CTkLabel(
        row0, text="รายได้", width=200, anchor="e",
        font=ctk.CTkFont(family="DB Adman X", size=16, weight="bold")
    ).pack(side="left", padx=10, pady=10)

    # ปุ่มคำนวณ / รีเฟรช
    def _refresh_summary():
        # อ่านโหมด & วันที่
        mode, d, m, y = _get_inputs()
        # แสดง/ซ่อน option ตามโหมด
        day_opt.configure(state=("normal" if mode=="day" else "disabled"))
        # เดือน/ปีใช้ได้ในทุกโหมด แต่รายปีจะไม่สนวัน/เดือน
        start_dt, end_dt = _daterange_for_mode(mode, d, m, y)

        # ดึงข้อมูล
        orders = _fetch_orders_between(start_dt, end_dt)
        revenue, qty, products = _aggregate_orders(orders)

        # อัปเดต KPI
        kpi1_val.configure(text=_fmt_baht(revenue))
        kpi2_val.configure(text=f"{qty:,}")

        # อัปเดตกกราฟ
        _update_trend_chart(orders, mode)

        # ล้างตารางเดิม
        for w in table_body.winfo_children():
            if w is not row0:
                w.destroy()

        # เรียงสินค้าตามรายได้มาก -> น้อย
        sorted_rows = sorted(
            products.items(), 
            key=lambda kv: (kv[1]["rev"], kv[1]["qty"]), 
            reverse=True
        )

        if not sorted_rows:
            empty = ctk.CTkLabel(
                table_body, 
                text="(ยังไม่มีรายการขายในช่วงที่เลือก)",
                font=ctk.CTkFont(family="DB Adman X", size=16), 
                text_color="#6B7280"
            )
            empty.pack(pady=24)
            return

        for name, data in sorted_rows:
            r = ctk.CTkFrame(
                table_body, fg_color="#FFFFFF", corner_radius=8, 
                border_width=1, border_color="#E5E7EB"
            )
            r.pack(fill="x", pady=4)
            ctk.CTkLabel(
                r, text=name, width=460,
                font=ctk.CTkFont(family="DB Adman X", size=15)
            ).pack(side="left", padx=10, pady=10)
            ctk.CTkLabel(
                r, text=f"{data['qty']:,}", width=120, anchor="e",
                font=ctk.CTkFont(family="DB Adman X", size=15)
            ).pack(side="left", padx=10, pady=10)
            ctk.CTkLabel(
                r, text=_fmt_baht(data["rev"]), width=200, anchor="e",
                font=ctk.CTkFont(family="DB Adman X", size=15, weight="bold"),
                text_color="#1A9F6B"
            ).pack(side="left", padx=10, pady=10)

    # ปุ่มซ้าย: ดูผล
    go_btn = ctk.CTkButton(
        filter_wrap, text="ดูผล", width=120, height=36,
        fg_color="#1A9F6B", hover_color="#147d52", text_color="white",
        font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
        corner_radius=8, command=_refresh_summary
    )
    go_btn.grid(row=0, column=5, padx=10)

    # ปุ่มขวา: ช่วงด่วน (วันนี้ / เดือนนี้ / ปีนี้)
    quick = ctk.CTkFrame(filter_wrap, fg_color="#FFFFFF")
    quick.grid(row=0, column=6, padx=(10,12))
    def _set_today():
        seg.set("day"); mode_var.set("day")
        t = _dt.datetime.now()
        day_opt.set(str(t.day))
        mon_opt.set(f"{t.month:02d} - {_TH_MONTHS[t.month-1]}")
        year_opt.set(str(t.year))
        _refresh_summary()
    def _set_this_month():
        seg.set("month"); mode_var.set("month")
        t = _dt.datetime.now()
        mon_opt.set(f"{t.month:02d} - {_TH_MONTHS[t.month-1]}")
        year_opt.set(str(t.year))
        _refresh_summary()
    def _set_this_year():
        seg.set("year"); mode_var.set("year")
        year_opt.set(str(_dt.datetime.now().year))
        _refresh_summary()

    ctk.CTkButton(
        quick, text="วันนี้", width=70, height=32, 
        fg_color="#E5E7EB", hover_color="#D1D5DB",
        text_color="#111827", 
        font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
        corner_radius=8, command=_set_today
    ).pack(side="left", padx=4)
    ctk.CTkButton(
        quick, text="เดือนนี้", width=90, height=32, 
        fg_color="#E5E7EB", hover_color="#D1D5DB",
        text_color="#111827", 
        font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
        corner_radius=8, command=_set_this_month
    ).pack(side="left", padx=4)
    ctk.CTkButton(
        quick, text="ปีนี้", width=70, height=32, 
        fg_color="#E5E7EB", hover_color="#D1D5DB",
        text_color="#111827", 
        font=ctk.CTkFont(family="DB Adman X", size=14, weight="bold"),
        corner_radius=8, command=_set_this_year
    ).pack(side="left", padx=4)

    # โหลดครั้งแรก
    _refresh_summary()


# ----- GLOBAL INIT -----
def init_ui():
    build_topbar_user_button()
    set_typing_font_only(app, TYPING_FONT)
    rebuild_right_box_order()
    rebuild_home_products()
    _update_cart_badge()
    app.after_idle(lambda: (_update_cart_badge(), position_cart_badge()))

def _start_first_view():
    show_home()

app.after(0, init_ui)
app.after(1, _start_first_view)
try:
    app.mainloop()
except KeyboardInterrupt:
    print("ปิดโปรแกรมแล้ว")