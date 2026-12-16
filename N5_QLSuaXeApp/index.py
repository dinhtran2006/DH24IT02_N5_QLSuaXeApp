from functools import wraps

from flask import render_template, request, redirect, flash, session

from N5_QLSuaXeApp import app, dao, login

# Login user đóng vai trò ghi nhận user vào session
from flask_login import login_user, logout_user, login_required, current_user

from N5_QLSuaXeApp.model import TaiKhoanRole, TrangThaiTaiKhoan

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
# allowed_role không có role admin vì admin thuộc flask-admin và độc lập
def role_required(*allowed_roles):
    # Tham số f chính là route (VD: khachHang_vew,...)
    def decorator(f):
        # Bộc route lại để định tuyến với tên của nó, không gây lỗi (VD: Thay vì 4 decorated_function thì sẽ có tên riêng như khachHang_view,..)
        @wraps(f)
        # Tự động kiểm tra current user có is_authencated chưa, tránh việc gõ địa chỉ trên thanh url để vào trang
        # Nếu chưa authenticated mà gõ link thì sẽ bị chặn và đưa về login.login_view
        @login_required
        def decorated_function(*args, **kwargs):
            if current_user.role not in allowed_roles:
                # Cố tình gõ link thì trả về trang người dùng đó hoặc home "/" nếu lỗi gì đó
                return redirect(ROLE_REDIRECTS.get(current_user.role, '/'))

            # Trả về giao diện HTML
            return f(*args, **kwargs)

        # Trả về cái route đã bọc quyền kiểm tra
        return decorated_function

    # Trả về decorator (bộ bọc) cho role_require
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
    # Cổng admin
    is_admin_portal = bool(request.referrer and '/admin' in request.referrer)

    taiKhoan = dao.authenticate(username, password)
    if taiKhoan:
        # 1. Chặn tài khoản bị ngừng hoạt động
        if taiKhoan.trangThai != TrangThaiTaiKhoan.ACTIVE:
            flash('Tài khoản đã bị ngừng hoạt động!', 'danger')
            return redirect('/admin' if is_admin_portal else '/login')

        # 2. Chặn đăng nhập chéo cổng
        if is_admin_portal and taiKhoan.role != TaiKhoanRole.ADMIN:
            flash('Tài khoản này không có quyền quản trị!', 'danger')
            return redirect('/admin')

        if not is_admin_portal and taiKhoan.role == TaiKhoanRole.ADMIN:
            flash('Tài khoản quản trị vui lòng đăng nhập tại trang /admin!', 'warning')
            return redirect('/login')

        login_user(taiKhoan)

        # Nếu có nhập đường dẫn cho next thì trả về next
        next = request.args.get('next')
        if next:
            return redirect(next)

        # Còn không thì trả về bình thường theo role nếu không vướng các điều kiện trên
        return redirect(ROLE_REDIRECTS.get(taiKhoan.role, '/'))

    else:
        # Lưu tên đăng nhập khi load web login hoặc đăng nhập admin
        session['old_username'] = username
        flash('Đăng nhập thất bại! Vui lòng kiểm tra lại thông tin', 'danger')

        # Nếu không có tài khoản trả về cổng/trang trước khi nhấn đăng nhập
        return redirect('/admin' if is_admin_portal else (request.referrer or '/login'))


@app.route('/logout')
# Gắn login require ở đây chỉ để đúng với nghiệp vụ đã login thì mới có logout (An toàn sau này mở rộng)
@login_required
def logout_process():
    logout_user()
    return redirect('/login')


@app.route('/register')
def register_view():
    # Lấy dữ liệu cũ ra 1 lần rồi khi đăng ký thành công thì xóa luôn khỏi session để load trang sẽ sạch form
    old_data = session.pop('old_register', {})

    return render_template('register.html', old_data=old_data)


@app.route('/register', methods=['post'])
def register_process():
    username = request.form.get('username')
    password = request.form.get('password')
    confirm_password = request.form.get('confirm_password')
    hoTenND = request.form.get('hoTenND').strip()
    soDT = request.form.get('soDT', '').strip()

    if not password or not confirm_password or password != confirm_password:
        flash("Mật khẩu không hợp lệ!", 'danger')
    elif not soDT.isdigit() or len(soDT) != 10:
        flash("Số điện thoại không hợp lệ! Vui lòng nhập số điện thoại là chữ số và tối đa có 10 số!", 'danger')
    elif dao.check_existing_soDT(soDT):
        flash("Số điện thoại này đã đăng ký tài khoản!", 'danger')
    elif dao.check_existing_username(username):
        flash("Username đã tồn tại!", 'danger')
    else:
        # Không thể dùng del vì form trả về kiểu Immutable
        data = request.form.to_dict()
        data.pop('confirm_password', None)
        avatar = request.files.get('avatar')

        try:
            # Key và value
            dao.add_taiKhoan(**data, avatar=avatar)
        except Exception as ex:
            flash('Hệ thống xảy ra lỗi! Vui lòng thử lại sau', 'danger')
        # Đăng ký thành công thì về trang login
        else:
            return redirect('/login')

    # Nếu rơi vào bất kỳ lỗi nào ở trên thì lưu lại thông tin đã nhập trước khi quay lại trang /register
    session['old_register'] = {
        'hoTenND': hoTenND,
        'soDT': soDT,
        'username': username
    }

    return redirect('/register')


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


@app.route('/profile')
@login_required
def profile_view():
    back_url = ROLE_REDIRECTS.get(current_user.role, '/')
    return render_template('profile.html', back_url=back_url)


@app.route('/profile/edit', methods=['post'])
@login_required
def edit_profile_process():
    soDT = request.form.get('soDT', '').strip()
    avatar = request.files.get('avatar')

    #Thật ra form đã xử lý bắt nhập số điện thoại nhưng kiểm tra đk cho an toàn
    if not soDT:
        flash('Vui lòng nhập số điện thoại!', 'danger')
    elif not soDT.isdigit() or len(soDT) != 10:
        flash("Số điện thoại không hợp lệ! Vui lòng nhập số điện thoại là chữ số và tối đa có 10 số!", 'danger')
    # exclude_id là người dùng đang edit đã có thông tin người dùng
    elif dao.check_existing_soDT(soDT, exclude_id=current_user.nguoiDung.id if current_user.nguoiDung else None):
        flash('Số điện thoại này đã được tài khoản khác sử dụng!', 'danger')
    else:
        try:
            dao.update_profile(current_user, soDT, avatar=avatar)
            flash('Cập nhật thông tin thành công!', 'success')
        except Exception as ex:
            flash('Hệ thống xảy ra lỗi! Vui lòng thử lại sau.', 'danger')

    return redirect('/profile')


@app.route('/profile/change-password', methods=['post'])
@login_required
def change_password_process():
    old_password = request.form.get('old_password', '').strip()
    new_password = request.form.get('new_password', '').strip()
    confirm_password = request.form.get('confirm_password', '').strip()

    #Điều kiện này chỉ kiểm tra cho an toàn vì form đã bắt nhập liệu
    if not old_password or not new_password or not confirm_password:
        flash('Vui lòng nhập đầy đủ thông tin mật khẩu!', 'danger')
    elif not dao.authenticate(current_user.username, old_password):
        flash('Mật khẩu hiện tại không chính xác!', 'danger')
    elif new_password != confirm_password:
        flash('Xác nhận mật khẩu mới không khớp!', 'danger')
    elif new_password == old_password:
        flash('Mật khẩu mới không được trùng với mật khẩu hiện tại!', 'warning')
    else:
        try:
            dao.update_password(current_user, new_password)
            flash('Đổi mật khẩu thành công!', 'success')
        except Exception as ex:
            flash('Hệ thống xảy ra lỗi! Vui lòng thử lại sau.', 'danger')

    return redirect('/profile')

if __name__ == '__main__':
    with app.app_context():
        from N5_QLSuaXeApp import admin

        app.run(debug=True)
