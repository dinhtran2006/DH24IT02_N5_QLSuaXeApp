from flask import Flask

from flask_sqlalchemy import SQLAlchemy

from flask_login import LoginManager

app = Flask(__name__)

app.secret_key = 'CHENSDDSHIYGY@YUSDIUHHOUIO*&**^^*&&%&^JSDDSHISDYGSDGYUSDYGUHAO'
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://root:trancongdinh1@localhost:3306/qlsuaxeapp?charset=utf8mb4"
# Thông báo khi có sự cập nhật CSDL
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = True

db = SQLAlchemy(app)
login = LoginManager(app=app)
