from functools import wraps

from flask import render_template, request, redirect, flash, session

from N5_QLSuaXeApp import app, dao, login

# Login user đóng vai trò ghi nhận user vào session
from flask_login import login_user, logout_user, login_required, current_user

from N5_QLSuaXeApp.model import TaiKhoanRole

# Khai báo trang đăng nhập mặc định khi dùng @login_required
login.login_view = 'login_view'

# Directory
ROLE_REDIRECTS = {
    TaiKhoanRole.ADMIN: '/admin',
    TaiKhoanRole.RECEPTIONIST: '/nhanVienTiepNhan',
    TaiKhoanRole.TECHNICIAN: '/kyThuatVien',
    TaiKhoanRole.CASHIER: '/thuNgan',
    TaiKhoanRole.CUSTOMER: '/khachHang'
}


# Decorator kiểm tra đúng vai trò mới cho vào, tránh người dùng trang này đã xác nhận tài khoản mà gõ url vào trang ngkhac
#allowed_role không có role admin vì admin thuộc flask-admin và độc lập
def role_required(*allowed_roles):
    #Tham số f chính là route (VD: khachHang_vew,...)
    def decorator(f):
        #Bộc route lại để định tuyến với tên của nó, không gây lỗi (VD: Thay vì 4 decorated_function thì sẽ có tên riêng như khachHang_view,..)
        @wraps(f)

        # Tự động kiểm tra current user có is_authencated chưa, tránh việc gõ địa chỉ trên thanh url để vào trang
        # Nếu chưa authenticated mà gõ link thì sẽ bị chặn và đưa về login.login_view
        @login_required
        def decorated_function(*args, **kwargs):
            if current_user.role not in allowed_roles:
                flash('Bạn không có quyền truy cập vào trang này!', 'warning')

                #Cố tình gõ link thì trả về trang người dùng đó hoặc home "/" nếu lỗi gì đó
                return redirect(ROLE_REDIRECTS.get(current_user.role, '/'))

            #Trả về giao diện HTML
            return f(*args, **kwargs)

        #Trả về cái route đã bọc quyền kiểm tra
        return decorated_function

    #Trả về decorator (bộ bọc) cho role_require
    return decorator


@app.route('/')
def index():
    hangMucs = dao.load_hangMucs(kw_hm=request.args.get('kw_hm'))
    linhKiens = dao.load_linhKiens(kw_lk=request.args.get('kw_lk'))

    return render_template('index.html', hangMucs=hangMucs, linhKiens=linhKiens)


@app.route('/login')
def login_view():
    return render_template('login.html')


# Xử lý load page khi nhập sai mk hoặc tk. Và xử lý cả việc đăng nhập dẫn về đâu
@app.route('/login', methods=['post'])
def login_process():
    username = request.form.get('username')
    password = request.form.get('password')

    taiKhoan = dao.authenticate(username, password)
    if taiKhoan:
        login_user(taiKhoan)

        # Ưu tiên 1: Nếu có tham số next trên URL thì chuyển tới trang đó (Mở rộng sau này nếu cho ng dùng bấm chức năng trước khi đăng nhập)
        next = request.args.get('next')
        if next:
            return redirect(next)

        # Ưu tiên 2: Nếu không có next thì điều hướng theo vai trò (role)
        # Phải "/" là đưa về lại trang chủ (defaut)
        return redirect(ROLE_REDIRECTS.get(taiKhoan.role, '/'))

    else:
        # Lưu tạm vào session để phục vụ value của admin bên đăng nhập do redirect làm mất
        session['old_username'] = username
        flash('Đăng nhập thất bại! Vui lòng kiểm tra lại thông tin', 'danger')

        # Sai ở cổng nào thì quay lại đúng cổng đó (/admin hoặc /login)
        # referer chứa url trên thanh địa chỉ trước khi bấm Đăng nhập
        if request.referrer and '/admin' in request.referrer:
            return redirect('/admin')

        # Trả về trang đang đứng trước đăng nhập (Có thể là login hoặc trang khác)
        return redirect(request.referrer or '/login')


@app.route('/logout')
#Gắn login require ở đây chỉ để đúng với nghiệp vụ đã login thì mới có logout (An toàn sau này mở rộng)
@login_required
def logout_process():
    logout_user()
    return redirect('/login')


@app.route('/register')
def register_view():
    return render_template('register.html')


@login.user_loader
def load_taiKhoan(taiKhoan_id):
    # Lưu id cho current user nhìn vào để biết trạng thái đăng nhập
    return dao.get_taiKhoan_by_taiKhoan_id(taiKhoan_id)


@app.route('/nhanVienTiepNhan')
@role_required(TaiKhoanRole.RECEPTIONIST)
def nhanVienTiepNhan_view():
    return render_template('nguoiDung/nhanVienTiepNhanUI.html')


@app.route('/khachHang')
@role_required(TaiKhoanRole.CUSTOMER)
def khachHang_view():
    return render_template('nguoiDung/khachHangUI.html')


@app.route('/kyThuatVien')
@role_required(TaiKhoanRole.TECHNICIAN)
def kyThuatVien_view():
    return render_template('nguoiDung/kyThuatVienUI.html')


@app.route('/thuNgan')
@role_required(TaiKhoanRole.CASHIER)
def thuNgan_view():
    return render_template('nguoiDung/thuNganUI.html')


if __name__ == '__main__':
    with app.app_context():
        from N5_QLSuaXeApp import admin

        app.run(debug=True)
