# SignIN.py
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

# =====================[ฟังก์ชันเปิดหน้า Register_account.py ]=====================
def open_MainMenu_window(role: str, username: str):
    script_path = os.path.join(os.path.dirname(__file__), "MainMenu.py")
    subprocess.Popen([sys.executable, script_path, role, username])
    app.destroy()

# =====================[ฟังก์ชันเปิดหน้า SignIN_account.py ]=====================
def open_Register_window():
    script_path = os.path.join(os.path.dirname(__file__), "Register_account.py")
    subprocess.Popen([sys.executable, script_path])
    app.destroy()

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
frame = customtkinter.CTkFrame(master=app, width=500, height=620, fg_color="#f3f6f1", border_width=0, corner_radius=26)
frame.place(relx=0.5, rely=0.5, anchor=tkinter.CENTER, x=260)

# ----- LOGO ----- 
logo_image = load_image("LOGO.png", size=(300,300))
if logo_image:
    logo_label = customtkinter.CTkLabel(master=frame, image=logo_image, text="")
else:
    logo_label = customtkinter.CTkLabel(master=frame, text="LOGO", font=('Varsity Team', 30, 'bold'))
logo_label.place(relx=0.5, y=60, anchor="center")

# ----- ชื่อหัวข้อ Login -----
title_label = customtkinter.CTkLabel(master=frame, text="LOG IN ACCOUNT", font=('Varsity Team', 30, 'bold'), text_color="red")
title_label.place(relx=0.5, y=140, anchor="center")

# ----- Username & Entry -----
username_label = customtkinter.CTkLabel(master=frame, text="Username", font=('DB Adman X', 20, 'bold'), text_color="black")
username_label.place(x=110, y=175)

username_entry = customtkinter.CTkEntry(master=frame, placeholder_text="Enter your username", width=280, height=35, corner_radius=20)
username_entry.place(relx=0.5, y=220, anchor="center")

username_entry.focus()

# ----- Password & Entry -----
password_label = customtkinter.CTkLabel(master=frame, text="Password", font=('DB Adman X', 20, 'bold'), text_color="black")
password_label.place(x=110, y=245)

password_entry = customtkinter.CTkEntry(master=frame, placeholder_text="Enter your password", show="*", width=280, height=35, corner_radius=20)
password_entry.place(relx=0.5, y=290, anchor="center")

def showpassword():
    if password_entry.cget("show") == "*":
        password_entry.configure(show="")
        toggle_btn.configure(text="👁" , fg_color="#f9f9fa")
    else:
        password_entry.configure(show="*")
        toggle_btn.configure(text="👁" ,fg_color="#f9f9fa")

toggle_btn = customtkinter.CTkButton(master=frame, text="👁", width=20, height=20, command=showpassword, fg_color="#f9f9fa", text_color="black", hover = "transparent")
toggle_btn.place(x=365, y=289, anchor="center")

# ----- กรอกรหัสผิด -----
feedback = customtkinter.CTkLabel(frame, text="", text_color="#DC2626", font=('DB Adman X', 16, 'bold'),justify="left")
feedback.place(x=115, y=320, anchor="w")

# ----- ฟังก์ชัน LOGIN จริง -----
def login():
    user = username_entry.get().strip()
    pwd  = password_entry.get().strip()

    if not user or not pwd:
        feedback.configure(text="กรุณากรอก Username และ Password ให้ครบถ้วน", text_color="#DC2626", font=('DB Adman X', 10), anchor="w",justify="left")
        return

    ok, msg = cardplayer.check_login(user, pwd)

    if ok:
        role = cardplayer.get_role_after_login(user)
        role = str(role).strip().lower() 

        feedback.configure(text="เข้าสู่ระบบสำเร็จ กำลังไปหน้าเมนู...", text_color="#059669", font=('DB Adman X', 14, 'bold'), anchor="w", justify="left")

        # ส่ง role ไป MainMenu.py
        open_MainMenu_window(role, user)

    else:
        feedback.configure(
            text=msg,
            text_color="#DC2626",
            font=('DB Adman X', 14, 'bold'),
            anchor="w",
            justify="left"
        )

def enter_login(event=None):
    # ----- กด Enter เพื่อ login -----
    if reset_state["stage"] == 0:
        login()

app.bind("<Return>", enter_login)

# ----- Forgot Password Button -----
forgot_button = customtkinter.CTkButton(master=frame, text="Forgot Password", width=100, height=25, corner_radius=8, font=('DB Adman X', 15, 'bold'), fg_color="transparent", text_color="#DC2626", hover="transparent")
forgot_button.place(x=285, y=308)

# ----- ลืมรหัสผ่าน -----
reset_state = {
    "stage": 0,
    "user_id": None,
    "username": None,
}

# เก็บ widget ของโหมด login ปกติ เพื่อซ่อนทีเดียว
normal_login_widgets = []

def register_normal_widget(w):
    normal_login_widgets.append(w)

def hide_widget_list(widgets):
    for w in widgets:
        try:
            w.place_forget()
        except:
            try:
                w.pack_forget()
            except:
                pass

def place_normal_login_widgets():
    # ----- "กลับสู่โหมดล็อกอินปกติ" -----
    username_label.place(x=110, y=175)
    username_entry.place(relx=0.5, y=220, anchor="center")
    password_label.place(x=110, y=245)
    password_entry.place(relx=0.5, y=290, anchor="center")
    toggle_btn.place(x=365, y=289, anchor="center")
    feedback.place(x=115, y=320, anchor="w")
    forgot_button.place(x=285, y=308)
    login_button.place(relx=0.5, y=430, anchor="center")
    or_label.place(relx=0.5, y=510, anchor="center")
    Register_button.place(relx=0.5, y=550, anchor="center")
    dev_label.place(relx=0.5, y=610, anchor="center")

# ----- ปุ่ม Login -----
login_button = customtkinter.CTkButton(
    master=frame,
    text="เข้าสู่ระบบ",
    width=280,
    height=30,
    corner_radius=15,
    fg_color="red",
    hover_color="#5f0507",
    font=('DB Adman X', 20, 'bold'),
    command=login
)
# ขยับปุ่มเข้าสู่ระบบ มาอยู่ตำแหน่งเดิมของปุ่ม Google (y=465)
login_button.place(relx=0.5, y=465, anchor="center")

# ----- หรือ -----
or_label = customtkinter.CTkLabel(master=frame, text="━━━━━━━━หรือ━━━━━━━━", font=('DB Adman X', 15, 'bold'), text_color="black")
or_label.place(relx=0.5, y=510, anchor="center")

# ----- ปุ่ม Register -----
Register_button = customtkinter.CTkButton(master=frame, text="สร้างบัญชี", width=280, height=30, corner_radius=15, fg_color="red", hover_color="#5f0507" , font=('DB Adman X', 20, 'bold'),command=open_Register_window)
Register_button.place(relx=0.5, y=550, anchor="center")

# ----- Deverloop -----
dev_label = customtkinter.CTkLabel(master=frame, text="@Deverlop By TINTIN", font=('DB Adman X', 12, 'bold'), text_color="#474545")
dev_label.place(relx=0.5, y=610, anchor="center")

# =====================[ หน้าลืมรหัสผ่าน/และเปลี่ยนรหัส ]=====================
# ----- กรอก username/email -----
fp_title1 = customtkinter.CTkLabel( master=frame, text="ลืมรหัสผ่าน", font=('DB Adman X', 28, 'bold'), text_color="#BC0003")

fp_desc1 = customtkinter.CTkLabel(master=frame, text="Username หรือ Gmail ที่ใช้สมัครสมาชิก", font=('DB Adman X', 20, 'bold'), text_color="black", justify="right")
fp_id_entry = customtkinter.CTkEntry(master=frame, placeholder_text="username หรือ gmail", width=280, height=35,corner_radius=20)

fp_check_btn = customtkinter.CTkButton(master=frame, text="ยืนยันตัวตน", width=280, height=30, corner_radius=15, fg_color="red", hover_color="#147d52", text_color="white", font=('DB Adman X', 20, 'bold'))

fp_back_btn = customtkinter.CTkButton( master=frame, text="ย้อนกลับ", width=280, height=30, corner_radius=15, fg_color="red", hover_color="#5f0507", text_color="white", font=('DB Adman X', 20, 'bold'))

# ----- ตั้งรหัสใหม่ -----
fp_title2 = customtkinter.CTkLabel( master=frame, text="ตั้งรหัสผ่านใหม่", font=('DB Adman X', 28, 'bold'), text_color="#BC0003")

fp_newpw_label = customtkinter.CTkLabel(master=frame, text="รหัสผ่านใหม่", font=('DB Adman X', 20, 'bold'), text_color="#000000")
fp_newpw_entry = customtkinter.CTkEntry( master=frame, placeholder_text="ใส่รหัสผ่านใหม่ (อย่างน้อย 8 ตัวอักษร)", width=280, height=35,corner_radius=20)

fp_conf_label = customtkinter.CTkLabel(master=frame, text="ยืนยันรหัสผ่านใหม่", font=('DB Adman X', 20, 'bold'), text_color="#000000")
fp_conf_entry = customtkinter.CTkEntry(master=frame, placeholder_text="ยืนยันรหัสผ่านใหม่", width=280, height=35, corner_radius=20)

fp_save_btn = customtkinter.CTkButton(master=frame, text="บันทึกรหัสผ่าน", width=280, height=30, corner_radius=15, fg_color="red", hover_color="#147d52", text_color="white",font=('DB Adman X', 20, 'bold'))

fp_cancel_btn = customtkinter.CTkButton(master=frame, text="ยกเลิก", width=280, height=30, corner_radius=15, fg_color="red", hover_color="#5f0507", text_color="white", font=('DB Adman X', 20, 'bold'))

# =====================[ ลืมรหัสผ่าน / reset password ]=====================

# ----- เข้าโหมดลืมรหัสผ่าน -----
def start_forgot_mode():
    reset_state["stage"] = 1
    reset_state["user_id"] = None
    reset_state["username"] = None

    # ----- เปลี่ยนหัวข้อหลักด้านบน ----- 
    title_label.configure(text="RESET PASSWORD")

    # ----- ซ่อน widget โหมด login ปกติ  ----- 
    hide_widget_list(normal_login_widgets)

    feedback.configure(text="", text_color="#DC2626", font=('DB Adman X', 14, 'bold'), anchor="w",justify="left")
    feedback.place(x=115, y=310, anchor="w")

    # -----  วาง widget โหมดกรอก username/email ----- 
    fp_title1.place(relx=0.5, y=170, anchor="center")
    fp_desc1.place(x=110, y=245, anchor="w")
    fp_id_entry.place(relx=0.5, y=280, anchor="center")
    fp_check_btn.place(relx=0.5, y=515, anchor="center")
    fp_back_btn.place(relx=0.5, y=550, anchor="center")
    dev_label.place(relx=0.5, y=610, anchor="center")

# ----- กลับหน้า login ปกติ -----
def back_to_login_mode():
    reset_state["stage"] = 0
    reset_state["user_id"] = None
    reset_state["username"] = None

    title_label.configure(text="LOG IN ACCOUNT")

    hide_widget_list([
        fp_title1, fp_desc1, fp_id_entry, fp_check_btn, fp_back_btn,
        fp_title2, fp_newpw_label, fp_newpw_entry,
        fp_conf_label, fp_conf_entry, fp_save_btn, fp_cancel_btn
    ])

    fp_id_entry.delete(0, "end")
    fp_newpw_entry.delete(0, "end")
    fp_conf_entry.delete(0, "end")

    place_normal_login_widgets()

    #----- feedback -----
    feedback.place(x=115, y=320, anchor="w")
    feedback.configure(text="", text_color="#DC2626")

# ----- กดปุ่ม 'ยืนยันตัวตน' -----
def handle_check_identity():
    ident = fp_id_entry.get().strip()
    print("[DEBUG] handle_check_identity ident=", ident)

    if not ident:
        feedback.configure(text="กรุณากรอก username หรือ email", text_color="#DC2626", font=('DB Adman X', 14, 'bold'), anchor="w", justify="left")
        return

    try:
        userinfo = cardplayer.get_user_by_username_or_email(ident)
        print("[DEBUG] userinfo =", userinfo)
    except Exception as e:
        feedback.configure(text=f"เกิดข้อผิดพลาดฐานข้อมูล: {e}",  text_color="#DC2626", font=('DB Adman X', 14, 'bold'), anchor="w", justify="left")
        return

    if userinfo is None:
        feedback.configure(text="ไม่พบบัญชีผู้ใช้นี้ในระบบ", text_color="#DC2626", font=('DB Adman X', 14, 'bold'), anchor="w",justify="left")
        return

    # ----- ถ้าเจอ user ไป (ตั้งรหัสใหม่)
    reset_state["stage"] = 2
    reset_state["user_id"] = userinfo["id"]
    reset_state["username"] = userinfo["username"]

    title_label.configure(text="RESET PASSWORD")

    # ซ่อนหน้า stage1
    hide_widget_list([fp_title1, fp_desc1, fp_id_entry, fp_check_btn, fp_back_btn])

    # เคลียร์ช่องรหัสใหม่
    fp_newpw_entry.delete(0, "end")
    fp_conf_entry.delete(0, "end")

    # วางหน้า stage2 (ตั้งรหัสใหม่)
    fp_title2.place(relx=0.5, y=170, anchor="center")
    fp_newpw_label.place(x=110, y=235)
    fp_newpw_entry.place(relx=0.5, y=280, anchor="center")
    fp_conf_label.place(x=110, y=305)
    fp_conf_entry.place(relx=0.5, y=350, anchor="center")
    fp_save_btn.place(relx=0.5, y=515, anchor="center")
    fp_cancel_btn.place(relx=0.5, y=550, anchor="center")
    dev_label.place(relx=0.5, y=610, anchor="center")

    # feedback ย้ายลงไปใต้ช่องรหัสใหม่
    feedback.configure(text="", text_color="#DC2626", font=('DB Adman X', 14, 'bold'), anchor="w",justify="left")
    feedback.place(x=115, y=380, anchor="w")

# ----- กดปุ่ม 'บันทึกรหัสผ่าน' -----
def handle_save_new_password():
    print("DEBUG: handle_save_new_password called, stage =", reset_state["stage"], "user_id =", reset_state["user_id"])
    # ----- ต้องอยู่ หน้าตั้งรหัสผ่าน และมี user_id -----
    if reset_state["stage"] != 2 or reset_state["user_id"] is None:
        feedback.configure( text="ขั้นตอนไม่ถูกต้อง กรุณาทำใหม่อีกครั้ง", text_color="#DC2626", font=('DB Adman X', 12, 'bold'), anchor="w", justify="left")
        return

    new_pw  = fp_newpw_entry.get().strip()
    new_cf  = fp_conf_entry.get().strip()

    # ----- validate -----
    if not new_pw or not new_cf:
        feedback.configure(text="กรุณากรอกให้ครบถ้วน", text_color="#DC2626", font=('DB Adman X', 12, 'bold'), anchor="w", justify="left")
        return

    if len(new_pw) < 8:
        feedback.configure(text="รหัสผ่านต้องมีอย่างน้อย 8 ตัวอักษร", text_color="#DC2626", font=('DB Adman X', 12, 'bold'), anchor="w", justify="left")
        return

    if new_pw != new_cf:
        feedback.configure(text="รหัสผ่านไม่ตรงกัน", text_color="#DC2626", font=('DB Adman X', 12, 'bold'), anchor="w", justify="left")
        return

    # ----- อัปเดตรหัสผ่านใน DB -----
    ok, msg = cardplayer.update_user_password(reset_state["user_id"], new_pw)
    if ok:
        feedback.configure( text="เปลี่ยนรหัสผ่านสำเร็จ! กรุณาเข้าสู่ระบบด้วยรหัสใหม่", text_color="#059669", font=('DB Adman X', 12, 'bold'), anchor="w", justify="left")
        # ----- กลับไปหน้า login ปกติ -----
        back_to_login_mode()
    else:
        feedback.configure(text=msg, text_color="#DC2626", font=('DB Adman X', 12, 'bold'), anchor="w", justify="left")

# ----- bind ปุ่มในโหมด forgot -----
fp_check_btn.configure(command=handle_check_identity)
fp_back_btn.configure(command=back_to_login_mode)
fp_save_btn.configure(command=handle_save_new_password)
fp_cancel_btn.configure(command=back_to_login_mode)

# ----- ปรับปุ่ม forgot_button ให้เปิดโหมดลืมรหัสผ่าน -----
forgot_button.configure(command=lambda: start_forgot_mode())

# =====================[ ลืลงทะเบียน widget ปกติไว้ใน normal_login_widgets ]=====================
# -----  เรียกหลังจากเราสร้าง widget ปกติทั้งหมดแล้ว ----- 
for w in [
    username_label, username_entry,
    password_label, password_entry, toggle_btn,
    forgot_button,
    login_button,
    or_label,
    Register_button,
    dev_label,
]:
    normal_login_widgets.append(w)


app.after(0, lambda: set_typing_font_only(app, TYPING_FONT))

cardplayer.setup_database()

app.mainloop()