# SignIN.py
#importing requred module 
import os , sys, re, subprocess , webbrowser
import tkinter
import tkinter as tk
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
feedback = customtkinter.CTkLabel(frame, text="", text_color="#DC2626", font=('DB Adman X', 16, 'bold'))
feedback.place(relx=0.5, y=330, anchor="center")

def login():
    user = username_entry.get().strip()
    pwd  = password_entry.get().strip()
    if not user or not pwd:
        feedback.configure(text="กรุณากรอก Username และ Password ให้ครบถ้วน", text_color="#DC2626")
        return
    if len(pwd) < 8:
        feedback.configure(text="รหัสผ่านควรมีอย่างน้อย 8 ตัวอักษร", text_color="#DC2626")
        return
    feedback.configure(text="เข้าสู่ระบบสำเร็จ ✅", text_color="#059669")

def enter_login(event=None):
    login()
app.bind("<Return>", enter_login)

# ----- ปุ่ม Login -----
login_button = customtkinter.CTkButton(master=frame, text="เข้าสู่ระบบ", width=280, height=30, corner_radius=15, fg_color="red", hover_color="#5f0507" ,font=('DB Adman X', 20, 'bold'))
login_button.place(relx=0.5, y=430, anchor="center")

# ----- ปุ่ม LOGO IN ด้วย Google -----
img2 = ImageTk.PhotoImage(Image.open("Google.png").resize((30,30), Image.Resampling.LANCZOS))

Loginbygoogle_button = customtkinter.CTkButton(master=frame, text="สมัครด้วย Google", width=280, height=30, corner_radius=15, fg_color="red", hover_color="#5f0507" , font=('DB Adman X', 20, 'bold'), image = img2, compound = "left")
Loginbygoogle_button.place(relx=0.5, y=465, anchor="center")

# ----- Forgot Password Button -----
forgot_button = customtkinter.CTkButton(master=frame, text="Forgot Password", width=100, height=25, corner_radius=8, font=('DB Adman X', 15, 'bold'), fg_color="transparent", text_color="red", hover="transparent")
forgot_button.place(x=285, y=310)

# ----- หรือ -----
or_label = customtkinter.CTkLabel(master=frame, text="━━━━━━━━หรือ━━━━━━━━", font=('DB Adman X', 15, 'bold'), text_color="black")
or_label.place(relx=0.5, y=510, anchor="center")

# ----- ปุ่ม Register -----
Register_button = customtkinter.CTkButton(master=frame, text="สร้างบัญชี", width=280, height=30, corner_radius=15, fg_color="red", hover_color="#5f0507" , font=('DB Adman X', 20, 'bold'),command=open_Register_window)
Register_button.place(relx=0.5, y=550, anchor="center")

# ----- Deverloop -----
or_label = customtkinter.CTkLabel(master=frame, text="@Deverlop By TINTIN", font=('DB Adman X', 12, 'bold'), text_color="#474545")
or_label.place(relx=0.5, y=610, anchor="center")

app.after(0, lambda: set_typing_font_only(app, TYPING_FONT))

app.mainloop()

# Register_account.py
#importing requred module 
import os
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

cardplayer.setup_database()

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
frame = customtkinter.CTkFrame(master=app, width=500, height=620, fg_color="#f3f6f1", border_width=0, corner_radius=26)
frame.place(relx=0.5, rely=0.5, anchor=tkinter.CENTER, x=260)

#  เก็บค่า input ด้วย StringVar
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
username_label = customtkinter.CTkLabel(master=frame, text="ชื่อ - นามสกุล", font=('DB Adman X', 20, 'bold'), text_color="black")
username_label.place(x=110, y=175)

username_entry = customtkinter.CTkEntry(master=frame, placeholder_text="Enter your name-surname", width=280, height=35, corner_radius=20,textvariable=fullname_var)
username_entry.place(relx=0.5, y=220, anchor="center")

# ----- Username & Entry -----
username_label = customtkinter.CTkLabel(master=frame, text="Username", font=('DB Adman X', 20, 'bold'), text_color="black")
username_label.place(x=110, y=245)

username_entry = customtkinter.CTkEntry(master=frame, placeholder_text="Enter your username",font=('TH Sarabun New ', 14) , width=280, height=35, corner_radius=20,textvariable=username_var)
username_entry.place(relx=0.5, y=290, anchor="center")

# ----- Password -----
password_label = customtkinter.CTkLabel(master=frame, text="Password", font=('DB Adman X', 20, 'bold'), text_color="black")
password_label.place(x=110, y=315)

password_entry2 = customtkinter.CTkEntry(master=frame, placeholder_text="Enter your password", show="*", width=280, height=35, corner_radius=20,textvariable=password_var)
password_entry2.place(relx=0.5, y=360, anchor="center")

def show1password():
    if password_entry2.cget("show") == "*":
        password_entry2.configure(show="")
        toggle2_btn.configure(text="👁" , fg_color="#f9f9fa")
    else:
        password_entry2.configure(show="*")
        toggle2_btn.configure(text="👁" ,fg_color="#f9f9fa")

toggle2_btn = customtkinter.CTkButton(master=frame, text="👁", width=20, height=20, command=show1password, fg_color="#f9f9fa", text_color="black", hover = "transparent")
toggle2_btn.place(x=365, y=358, anchor="center")

# ----- Confirm Password -----
password_label = customtkinter.CTkLabel(master=frame, text="Confirm Password", font=('DB Adman X', 20, 'bold'), text_color="black")
password_label.place(x=110, y=385)

confirmpassword_entry = customtkinter.CTkEntry(master=frame, placeholder_text="Enter your confirm password", show="*", width=280, height=35, corner_radius=20,textvariable=confirm_var)
confirmpassword_entry.place(relx=0.5, y=430, anchor="center")

def showconfirmpassword():
    if confirmpassword_entry.cget("show") == "*":
        confirmpassword_entry.configure(show="")
        confirmtoggle_btn.configure(text="👁" , fg_color="#f9f9fa")
    else:
        confirmpassword_entry.configure(show="*")
        confirmtoggle_btn.configure(text="👁" ,fg_color="#f9f9fa")

confirmtoggle_btn = customtkinter.CTkButton(master=frame, text="👁", width=20, height=20, command=showconfirmpassword, fg_color="#f9f9fa", text_color="black", hover = "transparent")
confirmtoggle_btn.place(x=365, y=428, anchor="center")

# ----- Gmail -----
email_label = customtkinter.CTkLabel(master=frame, text="Gmail", font=('DB Adman X', 20, 'bold'), text_color="black")
email_label.place(x=110, y=455)

email_entry = customtkinter.CTkEntry(master=frame, placeholder_text="Enter your gmail", width=280, height=35, corner_radius=20,textvariable=email_var)
email_entry.place(relx=0.5, y=500, anchor="center")

# ====================== ตรวจสอบข้อมูลและสมัคร ======================

# ====================== ตรวจสอบข้อมูลและสมัคร ======================

def validate_password_rules(pw: str):
    # เพิ่มกฎความปลอดภัยของรหัสผ่าน
    if len(pw) < 8:
        return False, "รหัสผ่านต้องมีอย่างน้อย 8 ตัวอักษร"
    if not re.search(r"[A-Z]", pw):
        return False, "รหัสผ่านต้องมีตัวอักษรภาษาอังกฤษตัวพิมพ์ใหญ่ (A-Z) อย่างน้อย 1 ตัว"
    if not re.search(r"[a-z]", pw):
        return False, "รหัสผ่านต้องมีตัวอักษรภาษาอังกฤษตัวพิมพ์เล็ก (a-z) อย่างน้อย 1 ตัว"
    if not re.search(r"[0-9]", pw):
        return False, "รหัสผ่านต้องมีตัวเลข (0-9) อย่างน้อย 1 ตัว"
    return True, ""

# ----- ฟังก์ชันกดสมัครสมาชิก -----

def on_register_click():
    fullname = fullname_var.get().strip()
    username = username_var.get().strip()
    password = password_var.get().strip()
    confirm  = confirm_var.get().strip()
    email    = email_var.get().strip()

    # เช็คว่ากรอกครบ
    if not fullname or not username or not password or not confirm or not email:
        messagebox.showerror("เกิดข้อผิดพลาด", "กรุณากรอกข้อมูลให้ครบทุกช่อง")
        return
    
    # เช็คกฎรหัสผ่าน
    ok_pw, pw_msg = validate_password_rules(password)
    if not ok_pw:
        messagebox.showerror("รหัสผ่านไม่ปลอดภัย", pw_msg)
        return

    # เช็ครหัสซ้ำ
    if password != confirm:
        messagebox.showerror("เกิดข้อผิดพลาด", "Password และ Confirm Password ไม่ตรงกัน")
        return

    # เรียกฟังก์ชันบันทึกลงฐานข้อมูล
    ok, msg = cardplayer.register_user(
        fullname=fullname,
        username=username,
        password=password,
        confirm_password=confirm,
        email=email,
        role="user"
    )

    if ok:
        messagebox.showinfo("สำเร็จ", msg)
        # TODO: ไปหน้า Login ก็ได้
        # app.destroy()
        # subprocess.Popen([sys.executable, "SignIN.py"])
    else:
        messagebox.showerror("เกิดข้อผิดพลาด", msg)

# ----- ปุ่ม SignUp -----
Register_button = customtkinter.CTkButton(master=frame, text="สมัครสมาชิก", width=280, height=30, corner_radius=15, fg_color="red", hover_color="#5f0507" , font=('DB Adman X', 20, 'bold'),command=on_register_click)
Register_button.place(relx=0.5, y=550, anchor="center")

# ----- Deverloop -----
or_label = customtkinter.CTkLabel(master=frame, text="@Deverlop By TINTIN", font=('DB Adman X', 15, 'bold'), text_color="#474545")
or_label.place(relx=0.5, y=600, anchor="center")

app.after(0, lambda: set_typing_font_only(app, TYPING_FONT))

app.mainloop()

# MainMenu.py
#importing requred module 
import os , sys, re, subprocess , webbrowser
import tkinter
import tkinter as tk
import customtkinter 
import customtkinter as ctk
from PIL import Image, ImageTk ,ImageDraw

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

# =====================[ฟังก์ชันเปิดหน้า SignIN_account.py ]=====================
def open_signin_window():
    script_path = os.path.join(os.path.dirname(__file__), "SignIN_account.py")
    subprocess.Popen([sys.executable, script_path])
    app.destroy()

# ----- Full และ Exit Screen -----
def toggle_fullscreen(event=None):
    app.attributes("-fullscreen", True)

def exit_fullscreen(event=None):
    app.attributes("-fullscreen", False)

app.bind("<F11>", toggle_fullscreen)
app.bind("<Escape>", exit_fullscreen)

# =====================[ เพจหลัก home_frame / category_frame ]=====================
home_frame     = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
category_frame = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
category_frame.pack(fill="both", expand=True)
contact_frame  = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0)
club_frame     = ctk.CTkFrame(app, fg_color="#FFFFFF", corner_radius=0) 

# =====================[ ฟังก์ชันจัดการการสลับหน้า ]=====================
current_page = {"name": "home"}  # เก็บว่าอยู่หน้าไหน

def hide_all_pages():
    home_frame.pack_forget()
    category_frame.pack_forget()
    contact_frame.pack_forget()
    club_frame.pack_forget()

def show_home(): #โชว์หน้าโฮม (สไลด์ + สินค้าใหม่ + ฟุตเตอร์)
    current_page["name"] = "home"
    hide_all_pages()
    home_frame.pack(fill="both", expand=True)
    category_frame.pack_forget()
    set_active_tab("home")

def show_category(): #โชว์หน้า 'หมวดหมู่สินค้า' (เฉพาะกริดสินค้า ไม่มีสไลด์)
    current_page["name"] = "cats"
    hide_all_pages()
    category_frame.pack(fill="both", expand=True)
    home_frame.pack_forget()
    set_active_tab("cats")

def show_contact():
    current_page["name"] = "contact"
    hide_all_pages()
    contact_frame.pack(fill="both", expand=True)
    home_frame.pack_forget()
    category_frame.pack_forget()
    set_active_tab("contact")

def show_club(): #โชว์หน้าเว็บ
    current_page["name"] = "club"
    hide_all_pages()
    club_frame.pack(fill="both", expand=True)
    set_active_tab("club")

# ----- TOP TAB BAR -----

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
def _apply_text_hover(btn, key, normal=TOPBARCOLOR_TEXT, hover=RED_MAIN):
    btn.bind("<Enter>", lambda e: btn.configure(text_color=hover if active_key["k"] != key else ACTIVE_TEXT))
    btn.bind("<Leave>", lambda e: btn.configure(text_color=ACTIVE_TEXT if active_key["k"] == key else normal))

def make_tab(text, key, callback):
    btn = ctk.CTkButton(
        tabs_container, text=text, fg_color="transparent", hover_color=TOPBAR_HOVER, text_color=INACTIVE_TEXT, font=TOPBAR_FONT, corner_radius=BTN_H//2, height=BTN_H, width=1, anchor="center",border_width=0, 
        command=callback
    )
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

# ----- ฝั่งขวา -----
right_box = ctk.CTkFrame(TOPBAR, fg_color="transparent")
right_box.pack(side="right", padx=8, pady=0)

def apply_right_text_hover(btn, normal=TOPBARCOLOR_TEXT, hover=RED_MAIN):
    btn.bind("<Enter>", lambda e: btn.configure(text_color=hover))
    btn.bind("<Leave>", lambda e: btn.configure(text_color=normal))

cart_png   = Image.open("cart_24_white.png")
search_png = Image.open("search_24_white.png")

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

# ----- Mode toggle -----
_mode = tk.IntVar(value=0)  # 0=light, 1=dark
def toggle_mode_switch():
    customtkinter.set_appearance_mode("dark" if _mode.get() else "light")

mode_btn = ctk.CTkSwitch(
    right_box, text="", variable=_mode, command=toggle_mode_switch,
    width=44, height=BTN_H, corner_radius=BTN_H//2,
    progress_color=TOPBAR_HOVER, button_color="#FFFFFF",
    button_hover_color="#FFFFFF",
    fg_color="#717171"
)
mode_btn.pack(side="right", padx=(4,0), pady=V_PAD)

# ----- ปุ่มเข้าสู่ระบบ  -----
login_btn = ctk.CTkButton(
    right_box, text="เข้าสู่ระบบ",width=4, height=BTN_H, corner_radius=6, fg_color="transparent", hover_color=TOPBAR_HOVER,text_color=TOPBARCOLOR_TEXT, font=('DB Adman X', 18, 'bold'),command=open_signin_window)
login_btn.pack(side="right", padx=(8,0), pady=V_PAD)
apply_right_text_hover(login_btn)

# ----- ปุ่มตะกร้า  -----
cart_btn = ctk.CTkButton(
    right_box, image=cart_img, text="", width=36, height=BTN_H, fg_color="transparent", hover_color=TOPBAR_HOVER, text_color=TOPBARCOLOR_TEXT, corner_radius=6)
cart_btn.pack(side="right", padx=(4,0), pady=V_PAD)
apply_right_text_hover(cart_btn)

# ----- animation -----
def _ease_out_cubic(t: float) -> float:
    # โค้งนุ่ม ๆ เริ่มไวแล้วช้าลงท้าย
    # t อยู่ในช่วง 0..1
    return 1 - (1 - t) ** 3

def _animate_width(widget, start_w: int, end_w: int,
                   dur_ms: int = 400, steps: int = 20, # dur_ms : ระยะเวลารวม (มิลลิวินาที) # steps  : จำนวนเฟรม/สเต็ป (ยิ่งเยอะยิ่งลื่น)
                   on_done=None):


    if steps <= 0:
        widget.configure(width=end_w)
        if on_done:
            on_done()
        return

    delta = end_w - start_w
    frame = {"i": 0}  # state แบบ mutable ให้ inner func เข้าถึง

    def step():
        i = frame["i"]
        t_norm = (i + 1) / steps  # 0..1
        eased = _ease_out_cubic(t_norm)
        new_w = int(start_w + eased * delta)

        widget.configure(width=max(0, new_w))

        frame["i"] += 1
        if frame["i"] < steps:
            widget.after(max(1, dur_ms // steps), step)
        else:
            # last frame ไปทรา set end_w
            widget.configure(width=max(0, end_w))
            if on_done:
                on_done()
    # เริ่มต้นด้วยความกว้าง start_w ก่อน แล้วค่อยเรียก step()
    widget.configure(width=start_w)
    step()

SEARCH_TARGET_W = 220
# ----- แคปซูล กรอบโปร่ง + entry มุมมน + ปุ่มไอคอนค้นหา -----
search_capsule = ctk.CTkFrame(right_box, fg_color="transparent")
search_capsule.pack_propagate(False)

# ----- ปุ่ม "ค้นหา" -----
search_toggle_btn = ctk.CTkButton(
    right_box, text="ค้นหา", width=64, height=BTN_H,fg_color="transparent", font=TOPBAR_FONT,hover_color=TOPBAR_HOVER, text_color=TOPBARCOLOR_TEXT, corner_radius=6)
search_toggle_btn.pack(side="right", padx=(6,0), pady=V_PAD)
apply_right_text_hover(search_toggle_btn)

# ----- กรอบของช่องค้นหา (โปร่ง) -----
search_area = ctk.CTkFrame(right_box, fg_color="transparent")

# ----- entry แบบแคปซูล -----
search_area = ctk.CTkFrame(right_box, fg_color="transparent")
search_entry = ctk.CTkEntry(search_area, width=0, height=BTN_H, corner_radius=BTN_H//2, border_width=0,)
search_entry.pack(side="left")

# ----- รูปไอคอนค้นหา -----
search_go = ctk.CTkButton(search_area, image=search_img, text="", width=30, height=BTN_H, fg_color="transparent", hover_color=TOPBAR_HOVER, text_color=TOPBARCOLOR_TEXT, corner_radius=6)
search_go.pack(side="left", padx=(4,0))

# ----- ไอคอนกาบาท -----
search_close = ctk.CTkButton(search_area, text="✕", width=26, height=24, fg_color="transparent", hover_color=TOPBAR_HOVER, text_color=TOPBARCOLOR_TEXT, corner_radius=6)
search_close.pack(side="left", padx=(2,0), pady=(0,0.1))

# ----- เฟรม intro -----
search_intro_frame = ctk.CTkFrame(right_box, fg_color="transparent")

search_intro_label = ctk.CTkLabel(search_intro_frame, text="ค้นหา", text_color=TOPBARCOLOR_TEXT, font=TOPBAR_FONT, anchor="w")

def open_search():
    # ซ่อนปุ่ม "ค้นหา"
    search_toggle_btn.pack_forget()

    # โชว์เฟรม search_area ที่มี entry ไอคอน
    search_area.pack(side="right", pady=V_PAD)

    # เริ่มจาก width=0 แล้วยืดไป SEARCH_TARGET_W แบบสมูท
    _animate_width(
        widget=search_entry, start_w=0, end_w=SEARCH_TARGET_W, dur_ms=300, steps=20,
        on_done=lambda: search_entry.focus_set())

def close_search():
    def _after_shrink():
        # เคลียร์ข้อความที่อาจพิมพ์ทิ้งไว้
        search_entry.delete(0, "end")

        # เอา search_area ออก แล้วเอาปุ่ม "ค้นหา" กลับมา
        search_area.pack_forget()
        search_toggle_btn.pack(side="right", padx=(6,0), pady=V_PAD)

    _animate_width(
        widget=search_entry, start_w=int(search_entry.cget("width")), end_w=0, dur_ms=400, steps=20, on_done=_after_shrink)
search_toggle_btn.configure(command=open_search)
search_close.configure(command=close_search)
search_entry.bind("<Escape>", lambda e: close_search())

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

        tk_img = ctk.CTkImage(
            light_image=pil_img,
            dark_image=pil_img,
            size=(1600, SLIDER_H)
        )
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
image_label = ctk.CTkLabel(
    master=slider_frame,
    text="",
    image=loaded_slides[current_index["i"]],
    corner_radius=0
)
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

AUTO_DELAY_MS = 5000  # เปลี่ยนรูปถัดไป (มิลลิวินาที) = 3 วินาที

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


# ----- ปุ่มซ้าย / ขวา -----
# arrow_font = ctk.CTkFont(family="DB Adman X", size=20, weight="bold")

# BTN_BG_NORMAL  = "#FFFFFF"   # พื้นปุ่มปกติ
# BTN_HOVER = "#CC0000"        # แดงเข้มตอนชี้
# BTN_BORDER     = "#000000"

# def prev_slide():
#     show_slide(current_index["i"] - 1)

# def next_slide():
#     show_slide(current_index["i"] + 1)

# left_btn = ctk.CTkButton(
#     master=slider_frame, text="◀", width=20, height=20, corner_radius=0,
#     fg_color=BTN_BG_NORMAL, hover_color=BTN_HOVER, text_color=BTN_BORDER, font=arrow_font,
#     command=prev_slide,  border_width=0, border_color=BTN_BG_NORMAL)

# right_btn = ctk.CTkButton(
#     master=slider_frame, text="▶", width=20, height=20, corner_radius=0,
#     fg_color=BTN_BG_NORMAL, hover_color=BTN_HOVER, text_color=BTN_BORDER, font=arrow_font,
#     command=next_slide, border_width=0, border_color=BTN_BG_NORMAL)

# # ----- ตำแหน่งปุ่ม -----
# def refresh_buttons_position(event=None):
#     frame_w = slider_frame.winfo_width()
#     frame_h = slider_frame.winfo_height()

#     if frame_w <= 1 or frame_h <= 1:
#         return

#     margin_x = 20        # ระยะห่างจากขอบซ้าย/ขวาของสไลด์
#     vertical_offset = -60    # ปรับตรงนี้ถ้าปุ่มดูไม่ตรงกลางรูปสินค้า (+ ลง / - ขึ้น)

#     btn_y = (frame_h // 2 ) + vertical_offset

#     print("placing right_btn at x =", frame_w - margin_x, "y =", btn_y)

#     # ปุ่มซ้ายและขวา
#     left_btn.place(x=margin_x, y=btn_y, anchor="w")
#     right_btn.place(x=frame_w - 390, y=btn_y, anchor="e")

#     # ให้ปุ่มลอยอยู่บนสุด ไม่โดนรูปบัง
#     left_btn.lift()
#     right_btn.lift()
#     slider_frame.after(0, lambda: (left_btn.lift(), right_btn.lift()))

# slider_frame.bind("<Configure>", refresh_buttons_position)
# refresh_buttons_position()

# show_slide(0)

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

# ----- โครงตารางสินค้า (Frame รวมทุกช่องสินค้า) -----
grid_frame = ctk.CTkFrame(PRODUCT_SECTION, fg_color="transparent")
grid_frame.pack(padx=30, pady=10)

# ----- ตัวอย่างข้อมูลสินค้า (จำลอง database) -----
# ในอนาคตคุณสามารถดึงจากไฟล์ .json, SQLite, หรือ API ก็ได้
products = [
    {"name": "การ์ดสะสมฟุตบอล FIFA Club World Cup 2025 (12 ซอง)", "price": 720,  "image": "prod1.png"},
    {"name": "การ์ดสะสมฟุตบอล FIFA Club World Cup 2025 (4 ซอง)",  "price": 250,  "image": "prod2.png"},
    {"name": "การ์ดยกกล่อง 24 ซอง",                           "price": 1350, "image": "prod3.png"},
    {"name": "ชุดเริ่มสะสม + ยกกล่อง 24 ซอง",                  "price": 1900, "image": "prod4.png"},
    {"name": "การ์ด Panini Prizm Soccer 2024-25",               "price": 1000, "image": "prod5.png"},
    {"name": "NBA Top Class 2023-24",                            "price": 800,  "image": "prod6.png"},
]

# ----- ฟังก์ชันแสดงสินค้าเป็นช่อง -----
def create_product_card(master, product):
    card = ctk.CTkFrame(master, fg_color="#FFFFFF", border_width=1, border_color="#DDDDDD", corner_radius=10)
    card.pack_propagate(False)
    card.configure(width=220, height=300)

    # โหลดรูปสินค้า (ใช้รูป placeholder ถ้าไม่มี)
    try:
        pil_img = Image.open(product["image"]).resize((200, 180), Image.Resampling.LANCZOS)
    except Exception:
        pil_img = Image.new("RGB", (200, 180), "#CCCCCC")
    img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(200, 180))

    img_label = ctk.CTkLabel(card, image=img, text="")
    img_label.image = img
    img_label.pack(pady=(10, 5))

    name_label = ctk.CTkLabel(
        card, text=product["name"],
        font=ctk.CTkFont(family="DB Adman X", size=16),
        wraplength=200,
        justify="center"
    )
    name_label.pack(padx=5, pady=(0, 5))

    price_label = ctk.CTkLabel(
        card,
        text=f"฿ {product['price']:,}",
        font=ctk.CTkFont(family="DB Adman X", size=18, weight="bold"),
        text_color="#0078FF"
    )
    price_label.pack()

    return card

# ----- วางสินค้าเป็นตาราง (4 ช่องต่อแถว) -----
COLS = 4
for idx, product in enumerate(products):
    row = idx // COLS
    col = idx % COLS
    card = create_product_card(grid_frame, product)
    card.grid(row=row, column=col, padx=15, pady=15)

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
    def load_icon(path, size=(20,20)):
        try:
            pil_icon = Image.open(path).resize(size, Image.Resampling.LANCZOS)
        except Exception:
            pil_icon = Image.new("RGB", size, "#888888")
        return ctk.CTkImage(light_image=pil_icon, dark_image=pil_icon, size=size)

    icon_fb    = load_icon("icon_facebook.png",  size=(20,20))
    icon_line  = load_icon("icon_line.png",      size=(20,20))
    icon_ig    = load_icon("icon_instagram.png", size=(20,20))
    icon_yt    = load_icon("icon_youtube.png",   size=(20,20))
    icon_x     = load_icon("icon_youtube.png",         size=(20,20))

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

    email_label = ctk.CTkLabel(col4, text="อีเมล\ntinnapop1719@gmail.com", font=ctk.CTkFont(family="DB Adman X", size=16), text_color=FOOT_SUBTEXT, justify="left")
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

product_section = ctk.CTkFrame(cat_scroll_all, fg_color="#FFFFFF",corner_radius=0)
product_section.pack(fill="x", padx=30, pady=(0,40))

cat_grid = ctk.CTkFrame(product_section, fg_color="transparent")
cat_grid.pack()

# ----- ใช้ products เดิมมาโชว์อีกครั้งในหน้า category -----
for idx, product in enumerate(products):
    row = idx // COLS
    col = idx % COLS
    card2 = create_product_card(cat_grid, product)
    card2.grid(row=row, column=col, padx=15, pady=15)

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
content_wrapper.pack(fill="both", expand=True, padx=30, pady=30)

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
email_label = ctk.CTkLabel(row_email, text="Tinnapop1719@gmail.com", font=ctk.CTkFont(family="DB Adman X", size=18), text_color="#000000")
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

# ----- ปุ่มส่งข้อความ -----
send_btn = ctk.CTkButton(form_wrapper, text="ส่งข้อความ", font=ctk.CTkFont(family="DB Adman X", size=20, weight="bold"),
    fg_color="#1A9F6B",
    hover_color="#147d52",
    text_color="white", height=44, corner_radius=8)
send_btn.pack(pady=(0,10), anchor="center")

# ----- footer สำหรับหน้า CONTACT -----
build_footer(contact_body_scroll)

# =====================[ CLUB PAGE CONTENT (สโมสรลิเวอร์พูล) ]=====================

import webview
import threading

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

# ====== webview logic ======
webview_window = {"w": None}
has_loaded_club = {"done": False}

def start_webview_in_holder():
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

    t = threading.Thread(target=start_webview_in_holder, daemon=True)
    t.start()

def show_club():
    current_page["name"] = "club"
    hide_all_pages()
    club_frame.pack(fill="both", expand=True)
    set_active_tab("club")

    if not has_loaded_club["done"]:
        app.after(500, embed_liverpool_into_frame)
        has_loaded_club["done"] = True

# ----- GLOBAL INIT -----
app.after(0, lambda: set_typing_font_only(app, TYPING_FONT))

show_home()  # อันนี้จะเรียก set_active_tab("home") ด้วยอยู่แล้วผ่าน show_home()



# ----- ปิดแอพ -----
app.mainloop()

#cardplayer.py
#importing requred module 
import os
import sqlite3
from pathlib import Path
import hashlib

DB_PATH = os.path.join(os.path.dirname(__file__), "cardplayer.db")

def hash_password(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

# ----- ฟังก์ชันเปิด/ปิดการเชื่อมต่อ -----
def get_connection():
    return sqlite3.connect(DB_PATH)

# ----- สร้างตาราง -----
def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fullname TEXT NOT NULL,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            email TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin','user'))
        );
    """)
    conn.commit()
    conn.close()

# ----- สมัครสมาชิก (register) -----
def register_user(fullname, username, password, confirm_password, email, role="user"):
    # ตรวจเช็ครหัสตรงกันไหม
    if password != confirm_password:
        return False, "Password และ Confirm Password ไม่ตรงกัน"

    # เช็คช่องว่างง่ายๆ
    if not fullname or not username or not password or not email:
        return False, "กรุณากรอกข้อมูลให้ครบทุกช่อง"

    # ความยาวอย่างน้อย 8
    if len(password) < 8:
        return False, "รหัสผ่านต้องมีอย่างน้อย 8 ตัวอักษร"

    # แปลงรหัสผ่านเป็น hash ก่อนเก็บ
    pw_hash = hash_password(password)

    # เข้าฐานข้อมูล
    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute(
            "INSERT INTO users (fullname, username, password, email, role) VALUES (?, ?, ?, ?, ?)",
            (fullname, username, pw_hash, email, role)
        )
        conn.commit()
        conn.close()
        return True, "สมัครสมาชิกสำเร็จ"
    except sqlite3.IntegrityError:
        return False, "Username นี้ถูกใช้แล้ว"
    except Exception as e:
        return False, f"เกิดข้อผิดพลาดในระบบ: {e}"
    
# ----- เข้าสู่ระบบ (login) -----
def login_user(username, password):
    pw_hash = hash_password(password)

    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        "SELECT id, fullname, role FROM users WHERE username=? AND password=?",
        (username, pw_hash)
    )
    row = cur.fetchone()
    conn.close()

    if row is None:
        return False, "Username หรือ Password ไม่ถูกต้อง"

    user_id, fullname, role = row
    return True, {
        "id": user_id,
        "fullname": fullname,
        "role": role
    }


# ---------- ฟังก์ชัน helper สร้างแอดมินเริ่มต้นถ้ายังไม่มี ----------
def ensure_default_admin():
    conn = get_connection()
    cur = conn.cursor()

    # admin 
    cur.execute("SELECT id FROM users WHERE role='admin' LIMIT 1;")
    row = cur.fetchone()

    if row is None:
        try:
            cur.execute(
                "INSERT INTO users (fullname, username, password, email, role) VALUES (?, ?, ?, ?, ?)",
                (
                    "System Administrator",
                    "admin",
                    hash_password("admin123"),
                    "admin@example.com",
                    "admin"
                )
            )
            conn.commit()
        except:
            pass

    conn.close()

# เรียกใช้โดยไฟล์อื่นก่อนเริ่มโปรแกรม
def setup_database():
    init_db()
    ensure_default_admin()

if __name__ == "__main__":
    setup_database()
    print("DB READY at:", DB_PATH)
