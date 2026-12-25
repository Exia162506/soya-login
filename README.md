# Soya Town - Discord Login

หน้า login สำหรับแอดมิน (Flask) เช็กจากยศในเซิร์ฟ Discord

## วิธีรัน

1. ก๊อป `.env.example` เป็น `.env` แล้วใส่ค่าจาก Discord Developer Portal
2. `pip install -r requirements.txt`
3. `python app.py` แล้วเข้า http://localhost:5000/login

Redirect URI ในหน้า Discord ต้องตรงกับใน `.env`

## เอาไปใส่เว็บอื่น

ก๊อป `auth.py`, `templates`, `static` ไป แล้ว register blueprint ตามใน `app.py`
(ต้องมี `SECRET_KEY`, ค่า `DISCORD_*` และ `check_csrf` ด้วย)

แก้ `AFTER_LOGIN` / `AFTER_LOGOUT` ใน `auth.py` ให้เป็นหน้าของเว็บนั้น
หน้าไหนต้อง login ก่อนให้ใส่ `@auth.admin_required`

อย่าส่ง `.env` กับ `secret_key` ให้ใคร
