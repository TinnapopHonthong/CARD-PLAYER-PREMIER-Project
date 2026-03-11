# slip2go_client.py

from __future__ import annotations
import re, binascii
from typing import Optional, Dict, Any

# ---- (1) สร้าง PromptPay QR Payload (EMVCo) ----

def _tlv(tag: str, value: str) -> str:
    length = f"{len(value):02d}"
    return f"{tag}{length}{value}"

def _crc16_ccitt(data: bytes) -> str:
    # CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF), upper hex 4 ตัว
    crc = 0xFFFF
    for b in data:
        crc ^= (b << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc <<= 1
            crc &= 0xFFFF
    return f"{crc:04X}"

def _normalize_promptpay_id(pp_id: str) -> (str, str):
    # คืนค่า (subtag_id, value) สำหรับใส่ใน Merchant Account (29)
    #  - มือถือไทย 10 หลัก -> subtag "01" และแปลงเป็น "0066" + ตัด 0 ตัวหน้า
    #  - เลขบัตรประชาชน/นิติบุคคล 13 หลัก -> subtag "02"
    s = re.sub(r"\D", "", pp_id or "")
    if len(s) == 10 and s.startswith("0"):
        return "01", "0066" + s[1:]
    if len(s) == 13:
        return "02", s
    # กรณีอื่น ๆ (เช่น e-Wallet) อาจต้องใช้ subtag อื่นตามมาตรฐาน PromptPay
    # ตรงนี้ fallback เป็น "01" ไว้ก่อน
    return "01", s

def build_promptpay_payload(
    pp_id: str,
    amount: Optional[float] = None,
    merchant_name: str = "CARD PLAYER PREMIER",
    merchant_city: str = "KHONKAEN",
    ref1: Optional[str] = None,
    ref2: Optional[str] = None,
    dynamic: bool = True
) -> str:
    """
    คืนค่า EMV payload (สตริง) สำหรับสร้าง QR พร้อมเพย์
    - pp_id: เบอร์มือถือ (เช่น 08xxxxxxxx) หรือ เลข 13 หลัก
    - amount: จำนวนเงิน (ใส่ได้ ถ้าอยาก lock จำนวนเงิน)
    - dynamic: True => Point of Initiation Method = "12" (Dynamic)
               False => "11" (Static)
    """
    # 00: Payload Format Indicator
    p00 = _tlv("00", "01")
    # 01: Point of Initiation Method
    p01 = _tlv("01", "12" if dynamic else "11")

    # 29: Merchant Account Information (PromptPay)
    #     sub(00)=AID, sub(01|02)=ID, ...
    sub_id_tag, sub_id_value = _normalize_promptpay_id(pp_id)
    mai = ""
    mai += _tlv("00", "A000000677010111")   # AID สำหรับ Thai PromptPay
    mai += _tlv(sub_id_tag, sub_id_value)   # เบอร์/เลข 13 หลัก
    p29 = _tlv("29", mai)

    # 53: Currency (764 = THB)
    p53 = _tlv("53", "764")
    # 54: Amount (optional)
    p54 = _tlv("54", f"{amount:.2f}") if amount is not None else ""
    # 58: Country Code
    p58 = _tlv("58", "TH")
    # 59: Merchant Name
    mname = (merchant_name or "MERCHANT")[:25]
    p59 = _tlv("59", mname)
    # 60: Merchant City
    mcity = (merchant_city or "BANGKOK")[:15].upper()
    p60 = _tlv("60", mcity)

    # 62: Additional Data Field Template (optional: Ref1/Ref2)
    addf = ""
    if ref1: addf += _tlv("01", ref1[:25])
    if ref2: addf += _tlv("02", ref2[:25])
    p62 = _tlv("62", addf) if addf else ""

    # 63: CRC (เติมทีหลัง)
    body = p00 + p01 + p29 + p53 + p54 + p58 + p59 + p60 + p62
    without_crc = body + "6304"
    crc = _crc16_ccitt(without_crc.encode("utf-8"))
    p63 = f"63{len('0000'):02d}{crc}"
    return body + p63

# ---- (2) แปลง payload เป็นรูปภาพ QR ----
try:
    import qrcode
    from PIL import Image
except Exception:
    qrcode = None
    Image = None

def save_qr_png(payload: str, out_path: str, box_size: int = 10, border: int = 2) -> str:
    if qrcode is None:
        raise RuntimeError
    img = qrcode.make(payload, box_size=box_size, border=border)
    img.save(out_path)
    return out_path

# ---- (3) เรียก Slip2Go เพื่อตรวจสลิป ----
import requests

class Slip2GoClient:
    def __init__(self, api_key: str, base_url: str = "https://slip2go.com/api", auth_scheme: str = "bearer"):
        """
        auth_scheme:
          - "bearer"  -> ส่ง Authorization: Bearer <KEY>
          - "x-api-key" -> ส่ง x-api-key: <KEY>
        โปรดเลือกให้ตรงกับที่คู่มือ API Connect ของบัญชีคุณระบุ
        """
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})
        if auth_scheme.lower() == "bearer":
            self.session.headers.update({"Authorization": f"Bearer {api_key}"})
        else:
            self.session.headers.update({"x-api-key": api_key})

    def verify_slip_image(self, image_path: str) -> Dict[str, Any]:
        """
        เรียก POST /api/verify-slip/qr-image/info โดยอัปโหลดไฟล์ภาพสลิป
        """
        url = f"{self.base_url}/verify-slip/qr-image/info"
        with open(image_path, "rb") as f:
            files = {"image": (image_path.split("/")[-1], f, "image/*")}
            r = self.session.post(url, files=files, timeout=60)
        r.raise_for_status()
        return r.json()

    def verify_qr_text(self, qr_text: str) -> Dict[str, Any]:
        """
        เรียก POST /api/verify-slip/qr-code/info โดยส่งข้อความ QR (ที่สกัดได้จากสลิป)
        """
        url = f"{self.base_url}/verify-slip/qr-code/info"
        payload = {"qr": qr_text}
        r = self.session.post(url, json=payload, timeout=60)
        r.raise_for_status()
        return r.json()