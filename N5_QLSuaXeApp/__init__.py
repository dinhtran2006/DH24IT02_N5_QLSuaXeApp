from flask import Flask

from flask_sqlalchemy import SQLAlchemy

from flask_login import LoginManager

import cloudinary

app = Flask(__name__)

app.secret_key = 'CHENSDDSHIYGY@YUSDIUHHOUIO*&**^^*&&%&^JSDDSHISDYGSDGYUSDYGUHAO'
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://root:trancongdinh1@localhost:3306/qlsuaxeapp3?charset=utf8mb4"
# Thông báo khi có sự cập nhật CSDL
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = True
app.config["PAGE_SIZE"] = 6

# Cấu hình thanh toán trực tuyến ('mock': cổng mô phỏng nội bộ, 'vnpay': VNPay Sandbox, 'momo': MoMo Sandbox)
app.config["PAYMENT_MODE"] = "mock"
app.config["BANK_ID"] = "VCB"
app.config["BANK_NAME"] = "Vietcombank"
app.config["BANK_ACCOUNT_NO"] = "1049669842"
app.config["BANK_ACCOUNT_NAME"] = "TRUNG TAM SUA XE CHEN HAO"

# Thông số cổng VNPay / MoMo Sandbox (tự fallback về 'mock' nếu chưa cấu hình khóa)
app.config["VNPAY_TMN_CODE"] = ""
app.config["VNPAY_HASH_SECRET"] = ""
app.config["VNPAY_URL"] = "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html"

app.config["MOMO_PARTNER_CODE"] = ""
app.config["MOMO_ACCESS_KEY"] = ""
app.config["MOMO_SECRET_KEY"] = ""
app.config["MOMO_ENDPOINT"] = "https://test-payment.momo.vn/v2/gateway/api/create"

db = SQLAlchemy(app)
login = LoginManager(app=app)

cloudinary.config(
    cloud_name='qvvspya8',
    api_key='952494741854787',
    api_secret='ZJfN0wI5knJ6OENKB99xfJ2TRGA'
)
