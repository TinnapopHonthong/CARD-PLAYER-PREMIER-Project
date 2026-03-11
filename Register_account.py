# Register_account.py
#importing requred module 
import os , sys, re, subprocess , webbrowser
import re  # ต้องใช้เช็ค password
import tkinter
import tkinter as tk
from tkinter import messagebox
import customtkinter 
import customtkinter as ctk
from PIL import Image, ImageTk ,ImageDraw
import cardplayer

customtkinter.set_appearance_mode("light") #เราสามารถ set light or dark ได้ 
customtkinter.set_default_color_theme("dark-blue") #สามารถกำหนด Themes : blue, dark-blue or green

app=customtkinter.CTk() #สร้าง window customtkinter 
app.geometry("1280x720")
app.title('CARD PLAYER PREMIER')
app.iconbitmap("ICONLOGO.ico")

TYPING_FONT = ctk.CTkFont(family="DB Adman X", size=18)
def set_typing_font_only(root, font):
    for w in root.winfo_children():
        if isinstance(w, (ctk.CTkEntry, ctk.CTkTextbox)):
            try: w.configure(font=font)
            except: pass
        set_typing_font_only(w, font)

# ----- Full และ Exit Screen -----
def toggle_fullscreen(event=None):
    app.attributes("-fullscreen", True)

def exit_fullscreen(event=None):
    app.attributes("-fullscreen", False)

app.bind("<F11>", toggle_fullscreen)
app.bind("<Escape>", exit_fullscreen)

# ----- Helpers -----
def load_image(path, size=None):
    if not os.path.exists(path):
        return None
    img = Image.open(path)
    if size:
        try:
            img = img.resize(size, Image.Resampling.LANCZOS)
        except Exception:
            img = img.resize(size, Image.ANTIALIAS)
    return ImageTk.PhotoImage(img)

# ----- Background -----
bg_img = load_image("bgmain.png")
if bg_img is None:
    bg_layer = customtkinter.CTkFrame(app, fg_color="#EEF1F6")
else:
    bg_layer = customtkinter.CTkLabel(master=app, image=bg_img, text="")
bg_layer.pack(fill="both", expand=True)

# ----- Frame กลางจอ -----r
frame = ctk.CTkFrame(master=app, width=500, height=640, fg_color="#f3f6f1", border_width=0, corner_radius=26)
frame.place(relx=0.5, rely=0.5, anchor="center", x=260)

PLACEHOLDER_COLOR = "#8a8a8a"
NORMAL_COLOR      = "#000000"

def make_placeholder_entry(parent, placeholder, textvariable=None, is_password=False, y_pos=0):
    state = {
        "has_user_input": False,
        "is_masked": False
    }

    entry = ctk.CTkEntry(parent, width=280, height=35, corner_radius=20, textvariable=textvariable, font=TYPING_FONT)
    entry.place(relx=0.5, y=y_pos, anchor="center")

    # วาง placeholder เริ่มต้น
    entry.insert(0, placeholder)
    entry.configure(text_color=PLACEHOLDER_COLOR)
    if is_password:
        entry.configure(show="")

    def on_focus_in(event):
        if not state["has_user_input"]:
            entry.delete(0, "end")
            entry.configure(text_color=NORMAL_COLOR)
            state["has_user_input"] = True
            if is_password:
                entry.configure(show="*")
                state["is_masked"] = True

    def on_focus_out(event):
        if entry.get().strip() == "":
            state["has_user_input"] = False
            state["is_masked"] = False
            entry.configure(show="")
            entry.delete(0, "end")
            entry.insert(0, placeholder)
            entry.configure(text_color=PLACEHOLDER_COLOR)
        else:
            state["has_user_input"] = True

    entry.bind("<FocusIn>", on_focus_in)
    entry.bind("<FocusOut>", on_focus_out)

    def get_value():
        if not state["has_user_input"]:
            return ""
        return entry.get()

    def toggle_password_visibility():
        if not is_password:
            return
        if not state["has_user_input"]:
            return
        if state["is_masked"]:
            entry.configure(show="")
            state["is_masked"] = False
        else:
            entry.configure(show="*")
            state["is_masked"] = True

    return {
        "entry": entry,
        "get": get_value,
        "toggle_pw": toggle_password_visibility,
        "state": state,
        "y": y_pos,
    }

# -----  เก็บค่า input ด้วย StringVar ----- 
fullname_var   = tk.StringVar()
username_var   = tk.StringVar()
password_var   = tk.StringVar()
confirm_var    = tk.StringVar()
email_var      = tk.StringVar()

# ----- LOGO ----- 
logo_image = load_image("LOGO.png", size=(300,300))
if logo_image:
    logo_label = customtkinter.CTkLabel(master=frame, image=logo_image, text="")
else:
    logo_label = customtkinter.CTkLabel(master=frame, text="LOGO", font=('Varsity Team', 30, 'bold'))
logo_label.place(relx=0.5, y=60, anchor="center")

# ----- หัวข้อ -----
title_label = customtkinter.CTkLabel(master=frame, text="CREATE AN ACCOUNT", font=('Varsity Team', 30, 'bold'), text_color="red")
title_label.place(relx=0.5, y=140, anchor="center")

# ----- ชื่อ - นามสกุล -----
fullname_label = customtkinter.CTkLabel(master=frame, text="ชื่อ - นามสกุล", font=('DB Adman X', 20, 'bold'), text_color="black")
fullname_label.place(x=110, y=175)

fullname_entry = make_placeholder_entry(parent=frame, placeholder="Enter your name-surname", textvariable=fullname_var, is_password=False, y_pos=220)

fullname_error = ctk.CTkLabel(frame, text="", font=('DB Adman X', 10, 'bold'),text_color="#DC2626",justify="right")
fullname_error.place(x=295, y=236, anchor="nw")

# ----- Username & Entry -----
username_label = customtkinter.CTkLabel(master=frame, text="Username", font=('DB Adman X', 20, 'bold'), text_color="black")
username_label.place(x=110, y=245)

username_entry = make_placeholder_entry(parent=frame, placeholder="Enter your username", textvariable=username_var, is_password=False, y_pos=290)


username_error = ctk.CTkLabel(frame, text="", font=('DB Adman X', 10, 'bold'), text_color="#DC2626",justify="right")
username_error.place(x=297, y=306, anchor="nw")

# ----- Password -----
password_label = customtkinter.CTkLabel(master=frame, text="Password", font=('DB Adman X', 20, 'bold'), text_color="black")
password_label.place(x=110, y=315)

password_entry2 = make_placeholder_entry(parent=frame, placeholder="Enter your password", textvariable=password_var, is_password=True, y_pos=360)

toggle_pw_btn = ctk.CTkButton(master=frame, text="👁", width=20, height=20, fg_color="#f9f9fa", text_color="black", hover="transparent", command=password_entry2["toggle_pw"])
toggle_pw_btn.place(x=365, y=358, anchor="center")

password_error = ctk.CTkLabel(frame, text="", font=('DB Adman X', 10, 'bold'), text_color="#DC2626",justify="right")
password_error.place(x=305, y=376, anchor="nw")

# ----- Confirm Password -----
password_label = customtkinter.CTkLabel(master=frame, text="Confirm Password", font=('DB Adman X', 20, 'bold'), text_color="black")
password_label.place(x=110, y=385)

confirmpassword_entry = make_placeholder_entry(parent=frame, placeholder="Enter your confirm password", textvariable=confirm_var, is_password=True, y_pos=430)

toggle_confirm_btn = ctk.CTkButton(master=frame, text="👁", width=20, height=20, fg_color="#f9f9fa", text_color="black", hover="transparent", command=confirmpassword_entry["toggle_pw"])
toggle_confirm_btn.place(x=365, y=428, anchor="center")

confirm_error = ctk.CTkLabel(frame, text="", font=('DB Adman X', 10, 'bold'), text_color="#DC2626",justify="right")
confirm_error.place(x=310, y=446, anchor="nw")

# ----- Gmail -----
email_label = customtkinter.CTkLabel(master=frame, text="Gmail", font=('DB Adman X', 20, 'bold'), text_color="black")
email_label.place(x=110, y=455)

email_entry = make_placeholder_entry(parent=frame, placeholder="Enter your gmail", textvariable=email_var, is_password=False,y_pos=500)

email_error = ctk.CTkLabel(frame, text="", font=('DB Adman X', 10, 'bold'), text_color="#DC2626",justify="right")
email_error.place(x=315, y=516, anchor="nw")

# ====================== ตรวจสอบข้อมูลและสมัคร ======================

def validate_username_rules(un: str):
    if not un:
        return False, "กรุณากรอก Username"

    if not re.fullmatch(r"[A-Za-z0-9]+", un):
        return False, "Username ใช้ได้แค่ a-z A-Z 0-9"

    return True, ""

def validate_password_rules(pw: str):

    if len(pw) < 8:
        return False, "รหัสผ่านต้องมีอย่างน้อย 8 ตัวอักษร"
    
    # เฉพาะ [A-Za-z0-9] เท่านั้น
    if not re.fullmatch(r"[A-Za-z0-9]+", pw):
        return False, "ห้ามใช้ภาษาไทยหรือสัญลักษณ์พิเศษ"
    
    # มีตัวใหญ่?
    if not re.search(r"[A-Z]", pw):
        return False, "ต้องมีตัวอักษรพิมพ์ใหญ่ (A-Z) อย่างน้อย 1 ตัว"

    # มีตัวเล็ก?
    if not re.search(r"[a-z]", pw):
        return False, "ต้องมีตัวอักษรพิมพ์เล็ก (a-z) อย่างน้อย 1 ตัว"

    # มีตัวเลข?
    if not re.search(r"[0-9]", pw):
        return False, "ต้องมีตัวเลข (0-9) อย่างน้อย 1 ตัว"

    return True, ""

# ----- ฟังก์ชันกดสมัครสมาชิก -----

def on_register_click():
    # เคลียร์ข้อความ error เก่าก่อน
    fullname_error.configure(text="")
    username_error.configure(text="")
    password_error.configure(text="")
    confirm_error.configure(text="")
    email_error.configure(text="")

    fullname = fullname_var.get().strip()
    username = username_var.get().strip()
    password = password_var.get().strip()
    confirm  = confirm_var.get().strip()
    email    = email_var.get().strip()

    any_error = False  ### ใช้เช็คว่าผ่านทุกช่องไหม

    # ---- เช็คกรอกครบไหม ----
    if not fullname:
        fullname_error.configure(text="กรุณากรอกชื่อ-นามสกุล")
        any_error = True

    if not username:
        username_error.configure(text="กรุณากรอก Username")
        any_error = True

    if not password:
        password_error.configure(text="กรุณากรอกรหัสผ่าน")
        any_error = True

    if not confirm:
        confirm_error.configure(text="กรุณายืนยันรหัสผ่าน")
        any_error = True

    if not email:
        email_error.configure(text="กรุณากรอก Gmail")
        any_error = True

    # ถ้ายังมีช่องว่างให้ return ไปก่อนเลย
    if any_error:
        return

    # ---- เช็คกฎ Username (no TH / no symbol / no space) ----
    ok_user, user_msg = validate_username_rules(username)
    if not ok_user:
        username_error.configure(text=user_msg)
        any_error = True

    # ---- เช็คความปลอดภัยรหัสผ่าน (รวม no TH, no symbol) ----
    ok_pw, pw_msg = validate_password_rules(password)
    if not ok_pw:
        password_error.configure(text=pw_msg)
        any_error = True

    # ---- รหัสผ่านต้องตรงกัน ----
    if password != confirm:
        confirm_error.configure(text="รหัสผ่านไม่ตรงกัน")
        any_error = True

    # ---- email ฟอร์แมต ----
    if not re.fullmatch(r"[^@]+@[^@]+\.[^@]+", email):
        email_error.configure(text="อีเมลไม่ถูกต้อง")
        any_error = True

    if any_error:
        return

    # ---- ผ่าน validation ฝั่ง UI แล้ว → เรียก stage_registration เพื่อส่ง OTP ----
    ok_stage, msg_stage = cardplayer.stage_registration(
        fullname=fullname,
        username=username,
        password=password,
        confirm_password=confirm,
        email=email,
        role="user"
    )

    if ok_stage:
        show_otp_stage(email)   ### ไปหน้า OTP
    else:
        # ถ้า DB/username ซ้ำ ให้โชว์ใต้ช่องที่เกี่ยวข้อง
        if "Username" in msg_stage or "ชื่อผู้ใช้" in msg_stage:
            username_error.configure(text=msg_stage)
        elif "อีเมล" in msg_stage or "email" in msg_stage:
            email_error.configure(text=msg_stage)
        else:
            # error ทั่วไป
            email_error.configure(text=msg_stage)

# ----- เคลียร์หน้าเก่าและสร้างหน้า OTP -----
def clear_frame_widgets(f):
    for w in f.winfo_children():
        w.destroy()

def go_signin_and_close():
    """เปิด SignIN.py แล้วปิดหน้านี้"""
    script_path = os.path.join(os.path.dirname(__file__), "SignIN_account.py")
    subprocess.Popen([sys.executable, script_path])
    app.destroy()

# ----- เปิด OTP แล้วปิดหน้านี้ -----
def open_signin_and_close():
    script_path = os.path.join(os.path.dirname(__file__), "OTP.py")
    subprocess.Popen([sys.executable, script_path])
    app.destroy()

# ----- ล้างทุกอย่างใน frame แล้วสร้างหน้า OTP -----
def show_otp_stage(user_email):
    clear_frame_widgets(frame)

    # ----- LOGO ----- 
    logo_image2 = load_image("LOGO.png", size=(300,300))
    if logo_image2:
        logo_label2 = customtkinter.CTkLabel(master=frame, image=logo_image, text="")
    else:
        logo_label2 = customtkinter.CTkLabel(master=frame, text="LOGO", font=('Varsity Team', 30, 'bold'))
    logo_label2.place(relx=0.5, y=60, anchor="center")

    # ----- หัวข้อ -----
    title_label2 = customtkinter.CTkLabel(master=frame, text="VERIFY YOUR EMAIL", font=('Varsity Team', 30, 'bold'), text_color="red")
    title_label2.place(relx=0.5, y=140, anchor="center")

    # ----- ชี้แจง -----
    info_label = ctk.CTkLabel(frame,
        text=f"เราได้ส่งรหัสยืนยัน (OTP) ไปที่\n{user_email}\nกรุณากรอกภายใน 5 นาที",
        font=('DB Adman X', 18, 'bold'),
        text_color="black", justify="center")
    info_label.place(relx=0.5, y=220, anchor="center")

    # ----- OTP Code -----
    otp_var = tk.StringVar()

    otp_label = ctk.CTkLabel(frame, text="OTP Code",font=('DB Adman X', 20, 'bold'),text_color="black")
    otp_label.place(x=110, y=270)

    otp_entry = ctk.CTkEntry(frame, textvariable=otp_var, width=280, height=50, corner_radius=20, font=('DB Adman X', 24, 'bold'), justify="center", placeholder_text="------")
    otp_entry.place(relx=0.5, y=320, anchor="center")
    otp_entry.focus()

    # ----- ชี้แจ้ง OTP ผิด -----
    otp_error_label = ctk.CTkLabel(frame, text="", font=('DB Adman X', 10, 'bold'), text_color="#DC2626",justify="right")
    otp_error_label.place(x=315, y=516, anchor="nw")


    # ----- feedback -----
    def confirm_otp_click():
        otp_val = otp_var.get().strip()
        ok_final, msg_final = cardplayer.confirm_registration(user_email, otp_val)

        if ok_final:
            # สมัครเสร็จ เปิด SignIN.py แล้วปิดหน้านี้ทันที
            go_signin_and_close()
        else:
            # OTP ผิด / หมดอายุ
            otp_error_label.configure(text=msg_final, text_color="#DC2626")

    confirm_btn = ctk.CTkButton(frame, text="ยืนยัน OTP", width=280, height=40, corner_radius=15, fg_color="red", hover_color="#5f0507", font=('DB Adman X', 20, 'bold'), command=confirm_otp_click)
    confirm_btn.place(relx=0.5, y=420, anchor="center")

    # ปุ่มยกเลิก / กลับเข้าสู่ระบบ
    cancel_btn = ctk.CTkButton(frame, text="ยกเลิก / กลับไปหน้าเข้าสู่ระบบ", width=280, height=32, corner_radius=15, fg_color="#f3f6f1", text_color="red", hover_color="#e5e5e5", font=('DB Adman X', 16, 'bold'), command=go_signin_and_close)
    cancel_btn.place(relx=0.5, y=470, anchor="center")

    # ----- เครดิต -----
    dev_label2 = customtkinter.CTkLabel(master=frame, text="@Deverlop By TINTIN", font=('DB Adman X', 15, 'bold'), text_color="#474545")
    dev_label2.place(relx=0.5, y=600, anchor="center")

    dev_label2.place(relx=0.5, y=600, anchor="center")

# ----- ปุ่ม SignUp -----
Register_button = customtkinter.CTkButton(master=frame, text="สมัครสมาชิก", width=280, height=30, corner_radius=15, fg_color="red", hover_color="#5f0507" , font=('DB Adman X', 20, 'bold'),command=on_register_click)
Register_button.place(relx=0.5, y=550, anchor="center")

# ----- Deverloop -----
dev_label = customtkinter.CTkLabel(master=frame, text="@Deverlop By TINTIN", font=('DB Adman X', 15, 'bold'), text_color="#474545")
dev_label.place(relx=0.5, y=600, anchor="center")

dev_label.place(relx=0.5, y=600, anchor="center")

if __name__ == "__main__":
    cardplayer.setup_database()


app.mainloop()
