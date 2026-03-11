from PIL import Image, ImageTk
import customtkinter

# สร้างหน้าต่าง
app = customtkinter.CTk()
app.geometry("400x300")
app.title("ทดสอบ PIL")

# สร้างภาพสีแดง 100x100
img = Image.new("RGB", (100, 100), color="red")
tk_img = ImageTk.PhotoImage(img)

# แสดงภาพใน label
label = customtkinter.CTkLabel(app, image=tk_img, text="")
label.pack(pady=20)

app.mainloop()
