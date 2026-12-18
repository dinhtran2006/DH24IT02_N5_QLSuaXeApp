from functools import wraps
import math

from flask import render_template, request, redirect, flash, session, url_for

from N5_QLSuaXeApp import app, dao, login

# Login user đóng vai trò ghi nhận user vào session
from flask_login import login_user, logout_user, login_required, current_user

from N5_QLSuaXeApp.model import TaiKhoanRole, TrangThaiTaiKhoan, TrangThaiPhieuTiepNhan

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
    # B2: Truy vấn số lượng phiếu tiếp nhận hợp lệ trong ngày và đối chiếu số xe tối đa
    thong_ke = dao.get_thong_ke_tiep_nhan_hom_nay()

    # Nút "Làm mới" thuần HTML: xóa trắng session form và mở lại modal trống
    if request.args.get('reset') == '1':
        session.pop('ptn_form_errors', None)
        session.pop('ptn_form_data', None)
        session.pop('ptn_lookup_info', None)
        session.pop('ptn_sdt_conflict', None)
        session.pop('kept_customer', None)
        session['ptn_open_modal'] = True
        return redirect(url_for('nhanVienTiepNhan_view'))

    # Lấy dữ liệu lỗi form (B5.1), kết quả tra cứu biển số (B4.1/B4.3), xác nhận đổi SĐT hoặc thông tin KH giữ lại (B4.2)
    form_errors = session.pop('ptn_form_errors', {})
    lookup_info = session.pop('ptn_lookup_info', None)
    sdt_conflict = session.pop('ptn_sdt_conflict', None)
    open_modal_flag = session.pop('ptn_open_modal', False)
    form_data = session.pop('ptn_form_data', None)
    is_kept_customer = False
    if form_data is None:
        kept = session.pop('kept_customer', None)
        if kept:
            form_data = kept
            is_kept_customer = True
        else:
            form_data = {}

    auto_open_modal = bool(
        open_modal_flag or form_errors or sdt_conflict or (is_kept_customer and not thong_ke['da_dat_toi_da'])
    )

    # Tra cứu & phân trang danh sách phiếu tiếp nhận
    kw = request.args.get('kw', '').strip()
    trang_thai = request.args.get('trang_thai', '').strip()
    ngay = request.args.get('ngay', '').strip()
    page = request.args.get('page', 1, type=int)
    if page < 1:
        page = 1

    ds_phieu, total_phieu = dao.tra_cuu_phieu_tiep_nhan(
        kw=kw, trang_thai=trang_thai, ngay=ngay, page=page
    )
    page_size = app.config.get('PAGE_SIZE', 6)
    pages = math.ceil(total_phieu / page_size) if total_phieu > 0 else 1

    return render_template(
        'nguoiDung/nhanVienTiepNhanUI.html',
        thong_ke=thong_ke,
        form_data=form_data,
        form_errors=form_errors,
        lookup_info=lookup_info,
        sdt_conflict=sdt_conflict,
        is_kept_customer=is_kept_customer,
        auto_open_modal=auto_open_modal,
        ds_phieu=ds_phieu,
        total_phieu=total_phieu,
        pages=pages,
        current_page=page,
        trang_thai_list=[t.value for t in TrangThaiPhieuTiepNhan]
    )


@app.route('/nhanVienTiepNhan/tra-cuu-xe', methods=['post'])
@role_required(TaiKhoanRole.RECEPTIONIST)
def tra_cuu_xe_tiep_nhan_process():
    """B4.1 & B4.3: Tra cứu biển số xe trong CSDL bằng thuần Python/HTML và tự động điền vào form."""
    bien_so_raw = request.form.get('bienSo', '').strip()
    bien_so = dao.normalize_bien_so(bien_so_raw)
    loai_xe = request.form.get('loaiXe', '').strip()
    ho_ten_nd = request.form.get('hoTenND', '').strip()
    so_dt = request.form.get('soDT', '').strip()
    loi_mo_ta = request.form.get('loiMoTa', '').strip()
    giu_thong_tin_kh = bool(request.form.get('giuThongTinKH'))

    form_data = {
        'bienSo': bien_so or bien_so_raw,
        'loaiXe': loai_xe,
        'hoTenND': ho_ten_nd,
        'soDT': so_dt,
        'loiMoTa': loi_mo_ta,
        'giuThongTinKH': giu_thong_tin_kh
    }
    errors = {}
    lookup_info = None

    if bien_so:
        xe = dao.get_xe_by_bien_so(bien_so)
        if xe:
            # B4.1: Tự động điền tên khách hàng, số điện thoại và loại xe từ dữ liệu lịch sử
            form_data['bienSo'] = xe.bienSo
            form_data['loaiXe'] = xe.loaiXe
            if xe.khachHang:
                form_data['hoTenND'] = xe.khachHang.hoTenND
                form_data['soDT'] = xe.khachHang.soDT

            # B4.3: Kiểm tra xe đang ở trạng thái Phiếu chờ hoặc Đang xử lý
            phieu_active = dao.get_phieu_dang_xu_ly_cua_xe(xe.id)
            if phieu_active:
                msg = (
                    f"Xe đang trong quá trình sửa chữa, không thể tạo phiếu mới! "
                    f"(Phiếu #{phieu_active.id} - {phieu_active.trangThai})"
                )
                errors['bienSo'] = 'Xe đang trong quá trình sửa chữa, không thể tạo phiếu mới!'
                lookup_info = {'type': 'warning', 'msg': msg, 'dang_sua_chua': True}
            else:
                lookup_info = {
                    'type': 'info',
                    'msg': f"Đã tìm thấy xe {xe.bienSo} trong lịch sử — tự động điền thông tin khách hàng và loại xe.",
                    'dang_sua_chua': False
                }
        elif not dao.is_valid_bien_so(bien_so):
            errors['bienSo'] = 'Biển số xe sai định dạng! (VD: 59-X1 123.45 hoặc 51A-123.45)'

    session['ptn_form_data'] = form_data
    session['ptn_form_errors'] = errors
    if lookup_info:
        session['ptn_lookup_info'] = lookup_info
    session['ptn_open_modal'] = True

    return redirect(url_for('nhanVienTiepNhan_view'))


@app.route('/nhanVienTiepNhan/lap-phieu', methods=['post'])
@role_required(TaiKhoanRole.RECEPTIONIST)
def lap_phieu_tiep_nhan_process():
    # B2 & B2.1: Kiểm tra hạn mức số xe tối đa trong ngày
    if not dao.kiem_tra_so_xe_toi_da():
        flash('Đã vượt quá số xe tối đa trong ngày!', 'danger')
        return redirect(url_for('nhanVienTiepNhan_view'))

    ho_ten_nd = request.form.get('hoTenND', '').strip()
    so_dt = request.form.get('soDT', '').strip()
    bien_so_raw = request.form.get('bienSo', '').strip()
    bien_so = dao.normalize_bien_so(bien_so_raw)
    loai_xe = request.form.get('loaiXe', '').strip()
    loi_mo_ta = request.form.get('loiMoTa', '').strip()
    giu_thong_tin_kh = bool(request.form.get('giuThongTinKH'))
    hanh_dong_sdt = request.form.get('hanhDongSDT', '').strip()

    errors = {}
    flashed_specific = False
    sdt_conflict = None

    # B5.1: Kiểm tra trường bắt buộc và định dạng biển số / số điện thoại
    if not bien_so:
        errors['bienSo'] = 'Vui lòng nhập biển số xe!'
    elif not dao.is_valid_bien_so(bien_so):
        errors['bienSo'] = 'Biển số xe sai định dạng! (VD: 59-X1 123.45 hoặc 51A-123.45)'

    if not loai_xe or loai_xe not in ('Xe máy', 'Ô tô'):
        errors['loaiXe'] = 'Vui lòng chọn loại xe (Ô tô / Xe máy)!'

    if not ho_ten_nd:
        errors['hoTenND'] = 'Vui lòng nhập tên khách hàng!'

    if not so_dt:
        errors['soDT'] = 'Vui lòng nhập số điện thoại!'
    elif not dao.is_valid_so_dt(so_dt):
        errors['soDT'] = 'Số điện thoại sai định dạng (phải gồm 10 chữ số và bắt đầu bằng số 0)!'

    if not loi_mo_ta:
        errors['loiMoTa'] = 'Vui lòng nhập mô tả lỗi / tình trạng xe!'

    # B4.3: Kiểm tra biển số xe đang gắn với phiếu ở trạng thái Phiếu chờ hoặc Đang xử lý
    xe = None
    if 'bienSo' not in errors:
        xe = dao.get_xe_by_bien_so(bien_so)
        if xe and dao.get_phieu_dang_xu_ly_cua_xe(xe.id):
            msg_b43 = 'Xe đang trong quá trình sửa chữa, không thể tạo phiếu mới!'
            errors['bienSo'] = msg_b43
            flash(msg_b43, 'warning')
            flashed_specific = True

    # Kiểm tra ràng buộc SĐT duy nhất & trường hợp khách cũ dùng SĐT mới
    if 'soDT' not in errors and 'hoTenND' not in errors and 'bienSo' not in errors:
        nd_existing = dao.get_nguoi_dung_by_so_dt(so_dt)

        if nd_existing and nd_existing.loaiND != 'Khách hàng':
            errors['soDT'] = 'Số điện thoại này đang thuộc tài khoản nhân viên/quản trị trong hệ thống!'
        elif xe and xe.khachHang and xe.khachHang.soDT != so_dt:
            chu_cu = xe.khachHang
            co_tai_khoan = chu_cu.taiKhoan is not None
            sdt_da_ton_tai_nguoi_khac = bool(nd_existing and nd_existing.id != chu_cu.id)

            if co_tai_khoan:
                # Chủ xe cũ đã có tài khoản: không tự sửa SĐT tài khoản tại form tiếp nhận
                if hanh_dong_sdt != 'doi_chu_xe':
                    sdt_conflict = {
                        'co_tai_khoan': True,
                        'bien_so': xe.bienSo,
                        'old_name': chu_cu.hoTenND,
                        'old_sdt': chu_cu.soDT,
                        'new_sdt': so_dt,
                        'sdt_da_ton_tai': sdt_da_ton_tai_nguoi_khac
                    }
                    errors['soDT'] = (
                        f"Chủ xe '{chu_cu.hoTenND}' đã có tài khoản ({chu_cu.soDT}). "
                        f"Không thể sửa SĐT tài khoản tại đây — chỉ có thể xác nhận đổi sang chủ mới bên dưới."
                    )
                    flashed_specific = True
                elif nd_existing and nd_existing.hoTenND.strip().lower() != ho_ten_nd.lower():
                    errors['soDT'] = (
                        f"Số điện thoại này đã thuộc khách hàng '{nd_existing.hoTenND}'. Vui lòng kiểm tra lại!"
                    )
            else:
                # Trường hợp 2: Chủ xe cũ là khách vãng lai chưa có tài khoản
                if hanh_dong_sdt not in ('cap_nhat_sdt', 'doi_chu_xe'):
                    sdt_conflict = {
                        'co_tai_khoan': False,
                        'bien_so': xe.bienSo,
                        'old_name': chu_cu.hoTenND,
                        'old_sdt': chu_cu.soDT,
                        'new_sdt': so_dt,
                        'sdt_da_ton_tai': sdt_da_ton_tai_nguoi_khac
                    }
                    errors['soDT'] = (
                        f"Xe {xe.bienSo} đang lưu SĐT cũ {chu_cu.soDT} ({chu_cu.hoTenND}). "
                        f"Vui lòng chọn phương án xử lý SĐT mới bên dưới rồi bấm Lưu phiếu lại!"
                    )
                    flashed_specific = True
                elif hanh_dong_sdt == 'cap_nhat_sdt':
                    if sdt_da_ton_tai_nguoi_khac:
                        sdt_conflict = {
                            'co_tai_khoan': False,
                            'bien_so': xe.bienSo,
                            'old_name': chu_cu.hoTenND,
                            'old_sdt': chu_cu.soDT,
                            'new_sdt': so_dt,
                            'sdt_da_ton_tai': True
                        }
                        errors['soDT'] = (
                            f"Số điện thoại {so_dt} đã thuộc khách hàng '{nd_existing.hoTenND}', "
                            f"không thể cập nhật trùng! Hãy chọn 'Xe đã đổi sang chủ mới' nếu đúng là khách này."
                        )
                        flashed_specific = True
                elif hanh_dong_sdt == 'doi_chu_xe':
                    if nd_existing and nd_existing.hoTenND.strip().lower() != ho_ten_nd.lower():
                        sdt_conflict = {
                            'co_tai_khoan': False,
                            'bien_so': xe.bienSo,
                            'old_name': chu_cu.hoTenND,
                            'old_sdt': chu_cu.soDT,
                            'new_sdt': so_dt,
                            'sdt_da_ton_tai': True
                        }
                        errors['soDT'] = (
                            f"Số điện thoại {so_dt} đã đăng ký cho khách hàng '{nd_existing.hoTenND}'. "
                            f"Vui lòng nhập đúng tên khách hàng này hoặc kiểm tra lại SĐT!"
                        )
                        flashed_specific = True
        elif nd_existing and nd_existing.hoTenND.strip().lower() != ho_ten_nd.lower():
            errors['soDT'] = (
                f"Số điện thoại này đã được đăng ký cho khách hàng '{nd_existing.hoTenND}'. "
                f"Vui lòng kiểm tra lại!"
            )

    if errors:
        if not flashed_specific:
            flash('Thông tin nhập chưa hợp lệ! Vui lòng kiểm tra lại các trường được đánh dấu đỏ.', 'danger')
        session['ptn_form_errors'] = errors
        if sdt_conflict:
            session['ptn_sdt_conflict'] = sdt_conflict
        session['ptn_form_data'] = {
            'hoTenND': ho_ten_nd,
            'soDT': so_dt,
            'bienSo': bien_so or bien_so_raw,
            'loaiXe': loai_xe,
            'loiMoTa': loi_mo_ta,
            'giuThongTinKH': giu_thong_tin_kh,
            'hanhDongSDT': hanh_dong_sdt
        }
        return redirect(url_for('nhanVienTiepNhan_view'))

    # B6: Lưu phiếu tiếp nhận với ngày nhận hiện tại và trạng thái Phiếu chờ
    try:
        ptn = dao.lap_phieu_tiep_nhan(
            ho_ten_kh=ho_ten_nd,
            so_dt=so_dt,
            bien_so=bien_so,
            loai_xe=loai_xe,
            loi_mo_ta=loi_mo_ta,
            nhan_vien_id=current_user.nguoiDung_id,
            hanh_dong_sdt=hanh_dong_sdt
        )
        flash(
            f'Lập phiếu tiếp nhận #{ptn.id} cho xe {ptn.xe.bienSo} thành công! Trạng thái: Phiếu chờ.',
            'success'
        )
        # B4.2: Giữ nguyên tên khách hàng và SĐT nếu nhân viên tích chọn
        if giu_thong_tin_kh:
            session['kept_customer'] = {
                'hoTenND': ho_ten_nd,
                'soDT': so_dt,
                'giuThongTinKH': True
            }
    except ValueError as ve:
        flash(str(ve), 'warning')
    except Exception:
        flash('Hệ thống xảy ra lỗi khi lưu phiếu tiếp nhận! Vui lòng thử lại.', 'danger')

    return redirect(url_for('nhanVienTiepNhan_view'))


@app.route('/nhanVienTiepNhan/huy-phieu/<int:ptn_id>', methods=['post'])
@role_required(TaiKhoanRole.RECEPTIONIST)
def huy_phieu_tiep_nhan_process(ptn_id):
    try:
        ok, msg = dao.huy_phieu_tiep_nhan(ptn_id)
        flash(msg, 'success' if ok else 'warning')
    except Exception:
        flash('Hệ thống xảy ra lỗi khi hủy phiếu tiếp nhận!', 'danger')

    kw = request.form.get('kw', '').strip()
    trang_thai = request.form.get('trang_thai', '').strip()
    ngay = request.form.get('ngay', '').strip()
    page = request.form.get('page', 1, type=int)

    params = {}
    if kw:
        params['kw'] = kw
    if trang_thai:
        params['trang_thai'] = trang_thai
    if ngay:
        params['ngay'] = ngay
    if page and page > 1:
        params['page'] = page

    return redirect(url_for('nhanVienTiepNhan_view', **params))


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
