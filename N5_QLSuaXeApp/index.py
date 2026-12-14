from flask import render_template, request, redirect, flash, session

from N5_QLSuaXeApp import app, dao, login

#Login user đóng vai trò ghi nhận user vào session
from flask_login import login_user

@app.route('/')
def index():
    hangMucs = dao.load_hangMucs(kw_hm=request.args.get('kw_hm'))
    linhKiens = dao.load_linhKiens(kw_lk=request.args.get('kw_lk'))

    return render_template('index.html', hangMucs=hangMucs, linhKiens=linhKiens)

@app.route('/login')
def login_view():
    return render_template('login.html')

@app.route('/login', methods=['post'])
def login_process():
    username = request.form.get('username')
    password = request.form.get('password')

    taiKhoan = dao.authenticate(username, password)
    if taiKhoan:
        login_user(taiKhoan)
    else:
        #Lưu tạm vào session để phục vụ value của admin bên đăng nhập do request.form làm mất
        session['old_username'] = username
        flash('Đăng nhập thất bại! Vui lòng kiểm tra lại thông tin', 'danger')

    return redirect('/admin')

@app.route('/register')
def register_view():
    return render_template('register.html')

@login.user_loader
def load_taiKhoan(taiKhoan_id):
    return dao.get_taiKhoan_by_taiKhoan_id(taiKhoan_id)


#Test tạm
@app.route('/nhanVienTiepNhan')
def nhanVienTiepNhan_view():
    return render_template('nguoiDung/nhanVienTiepNhanUI.html')

@app.route('/khachHang')
def khachHang_view():
    return render_template('nguoiDung/khachHangUI.html')

if __name__ == '__main__':
    with app.app_context():
        from N5_QLSuaXeApp import admin
        app.run(debug=True)