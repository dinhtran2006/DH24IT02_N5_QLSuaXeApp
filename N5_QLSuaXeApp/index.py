from functools import wraps
from datetime import datetime
import math

from flask import render_template, request, redirect, flash, session, url_for

from N5_QLSuaXeApp import app, dao, login

# Login user đóng vai trò ghi nhận user vào session
from flask_login import login_user, logout_user, login_required, current_user

from N5_QLSuaXeApp.model import (
    TaiKhoanRole, TrangThaiTaiKhoan, TrangThaiPhieuTiepNhan,
    TrangThaiPhieuSuaChua, PhuongThucThanhToan
)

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
    is_admin_portal = (
            current_user.role == TaiKhoanRole.ADMIN
            or bool(request.referrer and '/admin' in request.referrer)
    )
    logout_user()
    return redirect('/admin' if is_admin_portal else '/login')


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

    if hoTenND is None or not hoTenND.strip():
        flash("Vui lòng nhập họ tên người dùng!", 'danger')
    elif username is None or not username.strip():
        flash("Vui lòng nhập username!", 'danger')
    elif password is None or not password.strip():
        flash("Vui lòng nhập password!", 'danger')
    elif not dao.is_valid_username(username):
        flash("Vui lòng không nhập khoảng trắng trong username!", 'danger')
    elif not password or not confirm_password or password != confirm_password:
        flash("Mật khẩu không hợp lệ!", 'danger')
    elif not dao.is_valid_so_dt(soDT):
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
    thongKe = dao.get_thong_ke_tiep_nhan_hom_nay()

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
    formErrors = session.pop('ptn_form_errors', {})
    lookupInfo = session.pop('ptn_lookup_info', None)
    sdtConflict = session.pop('ptn_sdt_conflict', None)
    moModalTuSession = session.pop('ptn_open_modal', False)
    formData = session.pop('ptn_form_data', None)
    isKeptCustomer = False
    if formData is None:
        khachHangGiuLai = session.pop('kept_customer', None)
        if khachHangGiuLai:
            formData = khachHangGiuLai
            isKeptCustomer = True
        else:
            formData = {}

    autoOpenModal = bool(
        moModalTuSession or formErrors or sdtConflict or (isKeptCustomer and not thongKe['nhan_du_so_xe_trong_ngay'])
    )

    # Tra cứu & phân trang danh sách phiếu tiếp nhận
    tuKhoa = request.args.get('kw', '').strip()
    trangThai = request.args.get('trang_thai', '').strip()
    ngay = request.args.get('ngay', '').strip()
    trang = request.args.get('page', 1, type=int)
    if trang < 1:
        trang = 1

    danhSachPhieu, tongSoPhieu = dao.tra_cuu_phieu_tiep_nhan(
        tuKhoa=tuKhoa, trangThai=trangThai, ngay=ngay, trang=trang
    )
    soDongMoiTrang = app.config.get('PAGE_SIZE', 6)
    tongSoTrang = math.ceil(tongSoPhieu / soDongMoiTrang) if tongSoPhieu > 0 else 1

    return render_template(
        'nguoiDung/nhanVienTiepNhanUI.html',
        thong_ke=thongKe,
        form_data=formData,
        form_errors=formErrors,
        lookup_info=lookupInfo,
        sdt_conflict=sdtConflict,
        is_kept_customer=isKeptCustomer,
        auto_open_modal=autoOpenModal,
        ds_phieu=danhSachPhieu,
        total_phieu=tongSoPhieu,
        pages=tongSoTrang,
        current_page=trang,
        trang_thai_list=[trangThaiItem.value for trangThaiItem in TrangThaiPhieuTiepNhan]
    )


@app.route('/nhanVienTiepNhan/tra-cuu-xe', methods=['post'])
@role_required(TaiKhoanRole.RECEPTIONIST)
def tra_cuu_xe_tiep_nhan_process():
    # B4.1 & B4.3: Tra cứu biển số xe trong CSDL và chuẩn hóa theo loại xe đã chọn
    bienSoNhap = request.form.get('bienSo', '').strip()
    loaiXe = request.form.get('loaiXe', '').strip()
    hoTenKhachHang = request.form.get('hoTenND', '').strip()
    soDienThoai = request.form.get('soDT', '').strip()
    loiMoTa = request.form.get('loiMoTa', '').strip()
    giuThongTinKhachHang = bool(request.form.get('giuThongTinKH'))

    formData = {
        'bienSo': bienSoNhap.upper(),
        'loaiXe': loaiXe,
        'hoTenND': hoTenKhachHang,
        'soDT': soDienThoai,
        'loiMoTa': loiMoTa,
        'giuThongTinKH': giuThongTinKhachHang
    }
    formErrors = {}
    lookupInfo = None

    if bienSoNhap:
        xe = dao.get_xe_by_bien_so(bienSoNhap)
        if xe:
            # B4.1: Tự động điền tên khách hàng, số điện thoại và loại xe từ dữ liệu lịch sử
            formData['bienSo'] = xe.bienSo
            formData['loaiXe'] = xe.loaiXe
            if xe.khachHang:
                formData['hoTenND'] = xe.khachHang.hoTenND
                formData['soDT'] = xe.khachHang.soDT

            # B4.3: Kiểm tra xe đang ở trạng thái Phiếu chờ hoặc Đang xử lý
            phieuDangXuLy = dao.get_phieu_dang_xu_ly_cua_xe(xe.id)
            if phieuDangXuLy:
                thongBaoCanhBao = (
                    f"Xe đang trong quá trình sửa chữa, không thể tạo phiếu mới! "
                    f"(Phiếu #{phieuDangXuLy.id} - {phieuDangXuLy.trangThai})"
                )
                formErrors['bienSo'] = 'Xe đang trong quá trình sửa chữa, không thể tạo phiếu mới!'
                lookupInfo = {'type': 'warning', 'msg': thongBaoCanhBao, 'dang_sua_chua': True}
            else:
                lookupInfo = {
                    'type': 'info',
                    'msg': f"Đã tìm thấy xe {xe.bienSo} trong lịch sử — tự động điền thông tin khách hàng và loại xe.",
                    'dang_sua_chua': False
                }
        elif loaiXe in ('Xe máy', 'Ô tô'):
            # Xe mới và đã chọn loại xe -> chuẩn hóa và kiểm tra định dạng theo đúng loại xe
            bienSoChuan, loiBienSo = dao.chuan_hoa_va_kiem_tra_bien_so(bienSoNhap, loaiXe=loaiXe)
            formData['bienSo'] = bienSoChuan
            if loiBienSo:
                formErrors['bienSo'] = loiBienSo

    session['ptn_form_data'] = formData
    session['ptn_form_errors'] = formErrors
    if lookupInfo:
        session['ptn_lookup_info'] = lookupInfo
    session['ptn_open_modal'] = True

    return redirect(url_for('nhanVienTiepNhan_view'))


@app.route('/nhanVienTiepNhan/lap-phieu', methods=['post'])
@role_required(TaiKhoanRole.RECEPTIONIST)
def lap_phieu_tiep_nhan_process():
    # B2 & B2.1: Kiểm tra hạn mức số xe tối đa trong ngày
    if not dao.kiem_tra_so_xe_toi_da():
        flash('Đã nhận đủ số xe trong ngày!', 'warning')
        return redirect(url_for('nhanVienTiepNhan_view'))

    hoTenKhachHang = request.form.get('hoTenND', '').strip()
    soDienThoai = request.form.get('soDT', '').strip()
    bienSoNhap = request.form.get('bienSo', '').strip()
    loaiXe = request.form.get('loaiXe', '').strip()
    loiMoTa = request.form.get('loiMoTa', '').strip()
    giuThongTinKhachHang = bool(request.form.get('giuThongTinKH'))
    hanhDongSDT = request.form.get('hanhDongSDT', '').strip()

    formErrors = {}
    daThongBaoRieng = False
    sdtConflict = None

    # B5.1: Kiểm tra trường bắt buộc và định dạng biển số theo loại xe / số điện thoại
    if not loaiXe or loaiXe not in ('Xe máy', 'Ô tô'):
        formErrors['loaiXe'] = 'Vui lòng chọn loại xe (Ô tô / Xe máy)!'

    bienSo = bienSoNhap.upper()
    if not bienSoNhap:
        formErrors['bienSo'] = 'Vui lòng nhập biển số xe!'
    elif 'loaiXe' not in formErrors:
        bienSo, loiBienSo = dao.chuan_hoa_va_kiem_tra_bien_so(bienSoNhap, loaiXe=loaiXe)
        if loiBienSo:
            formErrors['bienSo'] = loiBienSo

    if not hoTenKhachHang:
        formErrors['hoTenND'] = 'Vui lòng nhập tên khách hàng!'

    if not soDienThoai:
        formErrors['soDT'] = 'Vui lòng nhập số điện thoại!'
    elif not dao.is_valid_so_dt(soDienThoai):
        formErrors['soDT'] = 'Số điện thoại sai định dạng (phải gồm 10 chữ số và bắt đầu bằng số 0)!'

    if not loiMoTa:
        formErrors['loiMoTa'] = 'Vui lòng nhập mô tả lỗi / tình trạng xe!'

    # B4.3: Kiểm tra biển số xe đang gắn với phiếu ở trạng thái Phiếu chờ hoặc Đang xử lý
    xe = None
    if 'bienSo' not in formErrors:
        xe = dao.get_xe_by_bien_so(bienSo)
        if xe and dao.get_phieu_dang_xu_ly_cua_xe(xe.id):
            thongBaoDangSua = 'Xe đang trong quá trình sửa chữa, không thể tạo phiếu mới!'
            formErrors['bienSo'] = thongBaoDangSua
            flash(thongBaoDangSua, 'warning')
            daThongBaoRieng = True

    # Kiểm tra ràng buộc SĐT duy nhất & trường hợp khách cũ dùng SĐT mới
    if 'soDT' not in formErrors and 'hoTenND' not in formErrors and 'bienSo' not in formErrors:
        nguoiDungHienTai = dao.get_nguoi_dung_by_so_dt(soDienThoai)

        if nguoiDungHienTai and nguoiDungHienTai.loaiND != 'Khách hàng':
            formErrors['soDT'] = 'Số điện thoại này đang thuộc tài khoản nhân viên/quản trị trong hệ thống!'
        elif xe and xe.khachHang and xe.khachHang.soDT != soDienThoai:
            chuXeCu = xe.khachHang
            coTaiKhoan = chuXeCu.taiKhoan is not None
            sdtDaTonTaiNguoiKhac = bool(nguoiDungHienTai and nguoiDungHienTai.id != chuXeCu.id)

            if coTaiKhoan:
                # Chủ xe cũ đã có tài khoản: không tự sửa SĐT tài khoản tại form tiếp nhận
                if hanhDongSDT != 'doi_chu_xe':
                    sdtConflict = {
                        'co_tai_khoan': True,
                        'bien_so': xe.bienSo,
                        'old_name': chuXeCu.hoTenND,
                        'old_sdt': chuXeCu.soDT,
                        'new_sdt': soDienThoai,
                        'sdt_da_ton_tai': sdtDaTonTaiNguoiKhac
                    }
                    formErrors['soDT'] = (
                        f"Chủ xe '{chuXeCu.hoTenND}' đã có tài khoản ({chuXeCu.soDT}). "
                        f"Không thể sửa SĐT tài khoản tại đây — chỉ có thể xác nhận đổi sang chủ mới bên dưới."
                    )
                    daThongBaoRieng = True
                elif nguoiDungHienTai and nguoiDungHienTai.hoTenND.strip().lower() != hoTenKhachHang.lower():
                    formErrors['soDT'] = (
                        f"Số điện thoại này đã thuộc khách hàng '{nguoiDungHienTai.hoTenND}'. Vui lòng kiểm tra lại!"
                    )
            else:
                # Trường hợp 2: Chủ xe cũ là khách vãng lai chưa có tài khoản
                if hanhDongSDT not in ('cap_nhat_sdt', 'doi_chu_xe'):
                    sdtConflict = {
                        'co_tai_khoan': False,
                        'bien_so': xe.bienSo,
                        'old_name': chuXeCu.hoTenND,
                        'old_sdt': chuXeCu.soDT,
                        'new_sdt': soDienThoai,
                        'sdt_da_ton_tai': sdtDaTonTaiNguoiKhac
                    }
                    formErrors['soDT'] = (
                        f"Xe {xe.bienSo} đang lưu SĐT cũ {chuXeCu.soDT} ({chuXeCu.hoTenND}). "
                        f"Vui lòng chọn phương án xử lý SĐT mới bên dưới rồi bấm Lưu phiếu lại!"
                    )
                    daThongBaoRieng = True
                elif hanhDongSDT == 'cap_nhat_sdt':
                    if sdtDaTonTaiNguoiKhac:
                        sdtConflict = {
                            'co_tai_khoan': False,
                            'bien_so': xe.bienSo,
                            'old_name': chuXeCu.hoTenND,
                            'old_sdt': chuXeCu.soDT,
                            'new_sdt': soDienThoai,
                            'sdt_da_ton_tai': True
                        }
                        formErrors['soDT'] = (
                            f"Số điện thoại {soDienThoai} đã thuộc khách hàng '{nguoiDungHienTai.hoTenND}', "
                            f"không thể cập nhật trùng! Hãy chọn 'Xe đã đổi sang chủ mới' nếu đúng là khách này."
                        )
                        daThongBaoRieng = True
                elif hanhDongSDT == 'doi_chu_xe':
                    if nguoiDungHienTai and nguoiDungHienTai.hoTenND.strip().lower() != hoTenKhachHang.lower():
                        sdtConflict = {
                            'co_tai_khoan': False,
                            'bien_so': xe.bienSo,
                            'old_name': chuXeCu.hoTenND,
                            'old_sdt': chuXeCu.soDT,
                            'new_sdt': soDienThoai,
                            'sdt_da_ton_tai': True
                        }
                        formErrors['soDT'] = (
                            f"Số điện thoại {soDienThoai} đã đăng ký cho khách hàng '{nguoiDungHienTai.hoTenND}'. "
                            f"Vui lòng nhập đúng tên khách hàng này hoặc kiểm tra lại SĐT!"
                        )
                        daThongBaoRieng = True
        elif nguoiDungHienTai and nguoiDungHienTai.hoTenND.strip().lower() != hoTenKhachHang.lower():
            formErrors['soDT'] = (
                f"Số điện thoại này đã được đăng ký cho khách hàng '{nguoiDungHienTai.hoTenND}'. "
                f"Vui lòng kiểm tra lại!"
            )

    if formErrors:
        if not daThongBaoRieng:
            flash('Thông tin nhập chưa hợp lệ! Vui lòng kiểm tra lại các trường được đánh dấu đỏ.', 'danger')
        session['ptn_form_errors'] = formErrors
        if sdtConflict:
            session['ptn_sdt_conflict'] = sdtConflict
        session['ptn_form_data'] = {
            'hoTenND': hoTenKhachHang,
            'soDT': soDienThoai,
            'bienSo': bienSo or bienSoNhap,
            'loaiXe': loaiXe,
            'loiMoTa': loiMoTa,
            'giuThongTinKH': giuThongTinKhachHang,
            'hanhDongSDT': hanhDongSDT
        }
        return redirect(url_for('nhanVienTiepNhan_view'))

    # B6: Lưu phiếu tiếp nhận với ngày nhận hiện tại và trạng thái Phiếu chờ
    try:
        phieuTiepNhan = dao.lap_phieu_tiep_nhan(
            hoTenKhachHang=hoTenKhachHang,
            soDienThoai=soDienThoai,
            bienSo=bienSo,
            loaiXe=loaiXe,
            loiMoTa=loiMoTa,
            nhanVienId=current_user.nguoiDung_id,
            hanhDongSDT=hanhDongSDT
        )
        flash(
            f'Lập phiếu tiếp nhận #{phieuTiepNhan.id} cho xe {phieuTiepNhan.xe.bienSo} thành công! Trạng thái: Phiếu chờ.',
            'success'
        )
        # B4.2: Giữ nguyên tên khách hàng và SĐT nếu nhân viên tích chọn
        if giuThongTinKhachHang:
            session['kept_customer'] = {
                'hoTenND': hoTenKhachHang,
                'soDT': soDienThoai,
                'giuThongTinKH': True
            }
    except ValueError as loiNghiepVu:
        flash(str(loiNghiepVu), 'warning')
    except Exception:
        flash('Hệ thống xảy ra lỗi khi lưu phiếu tiếp nhận! Vui lòng thử lại.', 'danger')

    return redirect(url_for('nhanVienTiepNhan_view'))


@app.route('/nhanVienTiepNhan/huy-phieu/<int:maPhieuTiepNhan>', methods=['post'])
@role_required(TaiKhoanRole.RECEPTIONIST)
def huy_phieu_tiep_nhan_process(maPhieuTiepNhan):
    try:
        thanhCong, thongBao = dao.huy_phieu_tiep_nhan(maPhieuTiepNhan)
        flash(thongBao, 'success' if thanhCong else 'warning')
    except Exception:
        flash('Hệ thống xảy ra lỗi khi hủy phiếu tiếp nhận!', 'danger')

    tuKhoa = request.form.get('kw', '').strip()
    trangThai = request.form.get('trang_thai', '').strip()
    ngay = request.form.get('ngay', '').strip()
    trang = request.form.get('page', 1, type=int)

    thamSoUrl = {}
    if tuKhoa:
        thamSoUrl['kw'] = tuKhoa
    if trangThai:
        thamSoUrl['trang_thai'] = trangThai
    if ngay:
        thamSoUrl['ngay'] = ngay
    if trang and trang > 1:
        thamSoUrl['page'] = trang

    return redirect(url_for('nhanVienTiepNhan_view', **thamSoUrl))


def _redirect_ky_thuat_vien(psc_id=None, anchor=False):
    tham_so = {}
    kw = request.form.get('kw', '').strip()
    trang_thai = request.form.get('trang_thai', '').strip()
    ngay = request.form.get('ngay', '').strip()
    page_ptn = request.form.get('page_ptn', type=int) or 1
    page_psc = request.form.get('page_psc', type=int) or 1

    if psc_id:
        tham_so['psc_id'] = psc_id
    if kw:
        tham_so['kw'] = kw
    if trang_thai:
        tham_so['trang_thai'] = trang_thai
    if ngay:
        tham_so['ngay'] = ngay
    if page_ptn > 1:
        tham_so['page_ptn'] = page_ptn
    if page_psc > 1:
        tham_so['page_psc'] = page_psc

    url = url_for('kyThuatVien_view', **tham_so)
    return redirect(f'{url}#khung-sua-chua' if (anchor and psc_id) else url)


@app.route('/kyThuatVien')
@role_required(TaiKhoanRole.TECHNICIAN)
def kyThuatVien_view():
    page_size = app.config.get('PAGE_SIZE', 6)

    current_page_ptn = max(1, request.args.get('page_ptn', 1, type=int) or 1)
    current_page_psc = max(1, request.args.get('page_psc', 1, type=int) or 1)
    kw = request.args.get('kw', '').strip()
    trang_thai = request.args.get('trang_thai', '').strip()
    ngay = request.args.get('ngay', '').strip()
    psc_id = request.args.get('psc_id', type=int)

    ds_phieu_cho, total_ptn = dao.get_ds_phieu_tiep_nhan_by_trang_thai(
        TrangThaiPhieuTiepNhan.PHIEU_CHO.value,
        trang=current_page_ptn,
        so_dong_moi_trang=page_size
    )
    pages_ptn = math.ceil(total_ptn / page_size) if total_ptn > 0 else 1
    current_page_ptn = min(current_page_ptn, pages_ptn)

    ds_phieu_sua_chua, total_psc = dao.get_ds_phieu_sua_chua(
        kw=kw,
        trang_thai=trang_thai,
        ngay=ngay,
        trang=current_page_psc,
        so_dong_moi_trang=page_size
    )
    pages_psc = math.ceil(total_psc / page_size) if total_psc > 0 else 1
    current_page_psc = min(current_page_psc, pages_psc)

    psc_dang_chon = dao.get_phieu_sua_chua_by_id(psc_id) if psc_id else None
    la_ktv_chinh = False
    ds_ktv_phu = []
    ds_ktv_kha_dung = []
    ds_hang_muc = []
    ds_linh_kien = []
    ds_chi_tiet = []
    tong_du_kien = 0

    if psc_dang_chon:
        la_ktv_chinh = dao.la_ktv_chinh(psc_dang_chon, current_user.nguoiDung_id)
        ds_ktv_phu = dao.get_ds_ktv_phu(psc_dang_chon.id)
        ds_chi_tiet = dao.get_ds_chi_tiet_sua_chua(psc_dang_chon.id)
        tong_du_kien = sum(ct.thanhTien for ct in ds_chi_tiet)

        if la_ktv_chinh and psc_dang_chon.trangThai in dao.TRANG_THAI_PSC_DUOC_SUA:
            ds_ktv_kha_dung = dao.get_ds_ktv_kha_dung(psc_dang_chon.id)
            ds_hang_muc = dao.load_hangMucs()
            ds_linh_kien = dao.load_linhKiens()

    return render_template(
        'nguoiDung/kyThuatVienUI.html',
        ds_phieu_cho=ds_phieu_cho,
        total_ptn=total_ptn,
        pages_ptn=pages_ptn,
        current_page_ptn=current_page_ptn,
        ds_phieu_sua_chua=ds_phieu_sua_chua,
        total_psc=total_psc,
        pages_psc=pages_psc,
        current_page_psc=current_page_psc,
        psc_dang_chon=psc_dang_chon,
        la_ktv_chinh=la_ktv_chinh,
        ds_ktv_phu=ds_ktv_phu,
        ds_ktv_kha_dung=ds_ktv_kha_dung,
        ds_hang_muc=ds_hang_muc,
        ds_linh_kien=ds_linh_kien,
        ds_chi_tiet=ds_chi_tiet,
        tong_du_kien=tong_du_kien
    )


@app.route('/kyThuatVien/nhan-sua-chua/<int:ptn_id>', methods=['post'])
@role_required(TaiKhoanRole.TECHNICIAN)
def nhan_sua_chua_process(ptn_id):
    try:
        psc, thong_bao = dao.nhan_sua_chua(ptn_id, current_user.nguoiDung_id)
        if psc:
            flash(thong_bao, 'success')
            return _redirect_ky_thuat_vien(psc_id=psc.id, anchor=True)
        flash(thong_bao, 'warning')
    except Exception:
        flash('Hệ thống xảy ra lỗi khi nhận sửa chữa!', 'danger')

    return _redirect_ky_thuat_vien(psc_id=request.form.get('psc_id', type=int))


@app.route('/kyThuatVien/them-ktv/<int:psc_id>', methods=['post'])
@role_required(TaiKhoanRole.TECHNICIAN)
def them_ktv_ho_tro_process(psc_id):
    ktv_id = request.form.get('ktv_id', '').strip()
    try:
        thanh_cong, thong_bao = dao.them_ktv_ho_tro(psc_id, ktv_id, current_user.nguoiDung_id)
        flash(thong_bao, 'success' if thanh_cong else 'warning')
    except Exception:
        flash('Hệ thống xảy ra lỗi khi thêm kỹ thuật viên hỗ trợ!', 'danger')

    return _redirect_ky_thuat_vien(psc_id=psc_id, anchor=True)


@app.route('/kyThuatVien/xoa-ktv/<int:psc_id>/<int:ktv_id>', methods=['post'])
@role_required(TaiKhoanRole.TECHNICIAN)
def xoa_ktv_ho_tro_process(psc_id, ktv_id):
    try:
        thanh_cong, thong_bao = dao.xoa_ktv_ho_tro(psc_id, ktv_id, current_user.nguoiDung_id)
        flash(thong_bao, 'success' if thanh_cong else 'warning')
    except Exception:
        flash('Hệ thống xảy ra lỗi khi gỡ kỹ thuật viên hỗ trợ!', 'danger')

    return _redirect_ky_thuat_vien(psc_id=psc_id, anchor=True)


@app.route('/kyThuatVien/them-chi-tiet/<int:psc_id>', methods=['post'])
@role_required(TaiKhoanRole.TECHNICIAN)
def them_chi_tiet_sua_chua_process(psc_id):
    hang_muc_id = request.form.get('hang_muc_id', '').strip()
    linh_kien_id = request.form.get('linh_kien_id', '').strip() or None
    so_luong = request.form.get('so_luong', '0').strip() or '0'
    try:
        thanh_cong, thong_bao = dao.them_chi_tiet_sua_chua(
            psc_id=psc_id,
            hang_muc_id=hang_muc_id,
            linh_kien_id=linh_kien_id,
            so_luong=so_luong,
            nguoi_thao_tac_id=current_user.nguoiDung_id
        )
        flash(thong_bao, 'success' if thanh_cong else 'warning')
    except Exception:
        flash('Hệ thống xảy ra lỗi khi thêm hạng mục sửa chữa!', 'danger')

    return _redirect_ky_thuat_vien(psc_id=psc_id, anchor=True)


@app.route('/kyThuatVien/xoa-chi-tiet/<int:psc_id>/<int:ct_id>', methods=['post'])
@role_required(TaiKhoanRole.TECHNICIAN)
def xoa_chi_tiet_sua_chua_process(psc_id, ct_id):
    try:
        thanh_cong, thong_bao = dao.xoa_chi_tiet_sua_chua(psc_id, ct_id, current_user.nguoiDung_id)
        flash(thong_bao, 'success' if thanh_cong else 'warning')
    except Exception:
        flash('Hệ thống xảy ra lỗi khi xóa dòng chi tiết!', 'danger')

    return _redirect_ky_thuat_vien(psc_id=psc_id, anchor=True)


@app.route('/kyThuatVien/bat-dau-sua/<int:psc_id>', methods=['post'])
@role_required(TaiKhoanRole.TECHNICIAN)
def bat_dau_sua_chua_process(psc_id):
    try:
        thanh_cong, thong_bao = dao.bat_dau_sua_chua(psc_id, current_user.nguoiDung_id)
        flash(thong_bao, 'success' if thanh_cong else 'warning')
    except Exception:
        flash('Hệ thống xảy ra lỗi khi bắt đầu sửa chữa!', 'danger')

    return _redirect_ky_thuat_vien(psc_id=psc_id, anchor=True)


@app.route('/kyThuatVien/huy-sua-chua/<int:psc_id>', methods=['post'])
@role_required(TaiKhoanRole.TECHNICIAN)
def huy_sua_chua_process(psc_id):
    try:
        thanh_cong, thong_bao = dao.huy_sua_chua(psc_id, current_user.nguoiDung_id)
        flash(thong_bao, 'success' if thanh_cong else 'warning')
    except Exception:
        flash('Hệ thống xảy ra lỗi khi hủy phiếu sửa chữa!', 'danger')

    return _redirect_ky_thuat_vien(psc_id=psc_id, anchor=True)


@app.route('/kyThuatVien/hoan-thanh/<int:psc_id>', methods=['post'])
@role_required(TaiKhoanRole.TECHNICIAN)
def hoan_thanh_sua_chua_process(psc_id):
    try:
        thanh_cong, thong_bao = dao.hoan_thanh_sua_chua(psc_id, current_user.nguoiDung_id)
        flash(thong_bao, 'success' if thanh_cong else 'warning')
    except Exception:
        flash('Hệ thống xảy ra lỗi khi xác nhận hoàn thành sửa chữa!', 'danger')

    return _redirect_ky_thuat_vien(psc_id=psc_id, anchor=True)


@app.route('/thuNgan')
@role_required(TaiKhoanRole.CASHIER)
def thuNgan_view():
    page_size = app.config.get('PAGE_SIZE', 6)

    tuKhoa = request.args.get('kw', '').strip()
    tuKhoaPsc = request.args.get('kw_psc', '').strip()
    pscId = request.args.get('psc_id', type=int)
    hdId = request.args.get('hd_id', type=int)
    moiThanhToan = request.args.get('moi_thanh_toan') == '1'

    current_page_psc = max(1, request.args.get('page_psc', 1, type=int) or 1)
    current_page_hd = max(1, request.args.get('page_hd', 1, type=int) or 1)

    dsPscChoTT, total_psc_cho_tt = dao.get_ds_psc_cho_thanh_toan(
        tuKhoa=tuKhoaPsc, trang=current_page_psc, so_dong_moi_trang=page_size
    )
    pages_psc = math.ceil(total_psc_cho_tt / page_size) if total_psc_cho_tt > 0 else 1
    current_page_psc = min(current_page_psc, pages_psc)

    dsHoaDon, total_hd = dao.get_ds_hoa_don(
        tuKhoa=tuKhoa, trang=current_page_hd, so_dong_moi_trang=page_size
    )
    pages_hd = math.ceil(total_hd / page_size) if total_hd > 0 else 1
    current_page_hd = min(current_page_hd, pages_hd)

    pscDangChon = None
    hdDangChon = None
    dsChiTiet = []
    tamTinh = 0
    thueVat = 0
    tienVat = 0
    tongThanhToan = 0
    qrUrl = None

    if hdId:
        hdDangChon = dao.get_hoa_don_by_id(hdId)
        if not hdDangChon:
            flash('Không tìm thấy hóa đơn thanh toán!', 'warning')
        else:
            pscLienQuan = hdDangChon.phieuSuaChua
            dsChiTiet = dao.get_ds_chi_tiet_sua_chua(pscLienQuan.id) if pscLienQuan else []
            tamTinh = (hdDangChon.tongTienCong or 0) + (hdDangChon.tongTienLinhKien or 0)
            tyLe = hdDangChon.thueVAT or 0
            thueVat = round((tyLe * 100) if tyLe <= 1 else tyLe, 2)
            if isinstance(thueVat, float) and thueVat.is_integer():
                thueVat = int(thueVat)
            tienVat = hdDangChon.tienVAT or 0
            tongThanhToan = hdDangChon.tongTien or 0
    elif pscId:
        pscTim = dao.get_phieu_sua_chua_by_id(pscId)
        if not pscTim:
            flash('Không tìm thấy phiếu sửa chữa!', 'warning')
        elif pscTim.hoaDonThanhToan is not None:
            return redirect(url_for('thuNgan_view', hd_id=pscTim.hoaDonThanhToan.id, kw=tuKhoa or None))
        elif pscTim.trangThai != TrangThaiPhieuSuaChua.DA_SUA_XONG.value:
            # B1.1: Phiếu chưa ở trạng thái Đã sửa xong
            flash(f'Phiếu PSC{pscTim.id} chưa ở trạng thái Đã sửa xong, không thể lập hóa đơn!', 'warning')
        else:
            pscDangChon = pscTim
            dsChiTiet = dao.get_ds_chi_tiet_sua_chua(pscDangChon.id)
            chiPhi = dao.tinh_chi_phi_phieu_sua_chua(pscDangChon)
            tamTinh = chiPhi['tam_tinh']
            thueVat = chiPhi['thue_vat_phan_tram']
            tienVat = chiPhi['tien_vat']
            tongThanhToan = chiPhi['tong_thanh_toan']
            noiDungCk = f"TT PSC{pscDangChon.id} {pscDangChon.phieuTiepNhan.xe.bienSo}"
            qrUrl = dao.tao_url_vietqr(tongThanhToan, noiDungCk)

    return render_template(
        'nguoiDung/thuNganUI.html',
        ds_psc_cho_tt=dsPscChoTT,
        total_psc_cho_tt=total_psc_cho_tt,
        pages_psc=pages_psc,
        current_page_psc=current_page_psc,
        ds_hoa_don=dsHoaDon,
        total_hd=total_hd,
        pages_hd=pages_hd,
        current_page_hd=current_page_hd,
        psc_dang_chon=pscDangChon,
        hd_dang_chon=hdDangChon,
        ds_chi_tiet=dsChiTiet,
        tam_tinh=tamTinh,
        thue_vat=thueVat,
        tien_vat=tienVat,
        tong_thanh_toan=tongThanhToan,
        qr_url=qrUrl,
        ten_ngan_hang=app.config.get('BANK_NAME', 'Vietcombank'),
        so_tai_khoan=app.config.get('BANK_ACCOUNT_NO', '1029384756'),
        payment_mode=app.config.get('PAYMENT_MODE', 'mock'),
        moi_thanh_toan=moiThanhToan
    )


@app.route('/thuNgan/thanh-toan/<int:psc_id>', methods=['post'])
@role_required(TaiKhoanRole.CASHIER)
def thuNgan_thanh_toan_process(psc_id):
    phuongThuc = request.form.get('phuong_thuc', PhuongThucThanhToan.TIEN_MAT.value).strip()
    cheDoOnline = request.form.get('che_do_online', 'cong_thanh_toan').strip()

    # 1. Thanh toán trực tiếp bằng tiền mặt (Offline - B4, B5)
    if phuongThuc == PhuongThucThanhToan.TIEN_MAT.value:
        tienKhachDuaRaw = request.form.get('tien_khach_dua', '').strip()
        try:
            tienKhachDua = float(tienKhachDuaRaw)
        except ValueError:
            flash('Số tiền khách đưa không hợp lệ!', 'danger')
            return redirect(url_for('thuNgan_view', psc_id=psc_id) + '#khung-thanh-toan')

        thanhCong, hoaDon, thongBao = dao.lap_hoa_don_thanh_toan(
            phieuSuaChuaId=psc_id,
            phuongThuc=PhuongThucThanhToan.TIEN_MAT.value,
            thuNganId=current_user.nguoiDung_id,
            tienKhachDua=tienKhachDua
        )
        flash(thongBao, 'success' if thanhCong else 'warning')
        if thanhCong and hoaDon:
            return redirect(url_for('thuNgan_view', hd_id=hoaDon.id, moi_thanh_toan=1) + '#khung-thanh-toan')
        return redirect(url_for('thuNgan_view', psc_id=psc_id) + '#khung-thanh-toan')

    # 2. Thanh toán trực tuyến (Chuyển khoản / MoMo / VNPay - B4.1 & B4.2)
    phieuSuaChua = dao.get_phieu_sua_chua_by_id(psc_id)
    if not phieuSuaChua or phieuSuaChua.trangThai != TrangThaiPhieuSuaChua.DA_SUA_XONG.value or phieuSuaChua.hoaDonThanhToan:
        flash('Phiếu sửa chữa không tồn tại hoặc không ở trạng thái Đã sửa xong!', 'warning')
        return redirect(url_for('thuNgan_view'))

    # Nếu thu ngân xác nhận đã nhận tiền chuyển khoản qua mã QR trực tiếp tại quầy
    if cheDoOnline == 'xac_nhan_qr':
        maGdNhap = request.form.get('ma_gd', '').strip()
        if not maGdNhap:
            maGdNhap = f"CK{datetime.now().strftime('%Y%m%d%H%M%S')}P{psc_id}"
        thanhCong, hoaDon, thongBao = dao.lap_hoa_don_thanh_toan(
            phieuSuaChuaId=psc_id,
            phuongThuc=phuongThuc,
            thuNganId=current_user.nguoiDung_id,
            maGiaoDich=maGdNhap
        )
        flash(thongBao, 'success' if thanhCong else 'warning')
        if thanhCong and hoaDon:
            return redirect(url_for('thuNgan_view', hd_id=hoaDon.id, moi_thanh_toan=1) + '#khung-thanh-toan')
        return redirect(url_for('thuNgan_view', psc_id=psc_id) + '#khung-thanh-toan')

    # Gửi yêu cầu sang Cổng thanh toán (VNPay/MoMo Sandbox hoặc Mock Gateway fallback)
    chiPhi = dao.tinh_chi_phi_phieu_sua_chua(phieuSuaChua)
    returnUrl = url_for('thanh_toan_callback', _external=True)
    session['pending_payment'] = {
        'psc_id': phieuSuaChua.id,
        'phuong_thuc': phuongThuc,
        'thu_ngan_id': current_user.nguoiDung_id,
        'return_page': '/thuNgan'
    }

    loaiCong, paymentUrl = dao.tao_yeu_cau_cong_thanh_toan(
        phieuSuaChua=phieuSuaChua,
        tongThanhToan=chiPhi['tong_thanh_toan'],
        phuongThuc=phuongThuc,
        returnUrl=returnUrl,
        clientIp=request.remote_addr or '127.0.0.1'
    )
    if loaiCong in ('vnpay', 'momo') and paymentUrl:
        return redirect(paymentUrl)

    return redirect(url_for('cong_thanh_toan_mock_view', psc_id=phieuSuaChua.id, phuong_thuc=phuongThuc))


@app.route('/thanh-toan/cong-mo-phong/<int:psc_id>')
@role_required(TaiKhoanRole.CASHIER, TaiKhoanRole.CUSTOMER)
def cong_thanh_toan_mock_view(psc_id):
    # Cổng thanh toán mô phỏng nội bộ (PA 3) dùng chung cho cả Thu ngân và Khách hàng online sau này
    phieuSuaChua = dao.get_phieu_sua_chua_by_id(psc_id)
    if not phieuSuaChua or phieuSuaChua.trangThai != TrangThaiPhieuSuaChua.DA_SUA_XONG.value or phieuSuaChua.hoaDonThanhToan:
        flash('Phiếu sửa chữa không hợp lệ để thanh toán!', 'warning')
        return redirect(ROLE_REDIRECTS.get(current_user.role, '/'))

    # Nếu khách hàng truy cập trực tiếp, đảm bảo chỉ được xem phiếu của chính xe mình
    if current_user.role == TaiKhoanRole.CUSTOMER:
        if phieuSuaChua.phieuTiepNhan.xe.khachHang_id != current_user.nguoiDung_id:
            return redirect('/khachHang')

    pending = session.get('pending_payment') or {}
    phuongThuc = request.args.get('phuong_thuc') or pending.get('phuong_thuc') or PhuongThucThanhToan.MOMO.value
    chiPhi = dao.tinh_chi_phi_phieu_sua_chua(phieuSuaChua)
    noiDungCk = f"TT PSC{phieuSuaChua.id} {phieuSuaChua.phieuTiepNhan.xe.bienSo}"
    qrUrl = dao.tao_url_vietqr(chiPhi['tong_thanh_toan'], noiDungCk)
    maGdDeXuat = f"{'MOMO' if phuongThuc == 'MoMo' else 'VNP'}{datetime.now().strftime('%Y%m%d%H%M%S')}{psc_id}"

    return render_template(
        'thanhToan/congThanhToanMock.html',
        psc=phieuSuaChua,
        chi_phi=chiPhi,
        phuong_thuc=phuongThuc,
        qr_url=qrUrl,
        noi_dung_ck=noiDungCk,
        ma_gd_de_xuat=maGdDeXuat
    )


@app.route('/thanh-toan/callback')
@login_required
def thanh_toan_callback():
    # Xử lý phản hồi từ VNPay Sandbox, MoMo Sandbox hoặc Mock Gateway (B4.1 & B4.2)
    pending = session.pop('pending_payment', None) or {}
    returnPage = pending.get('return_page') or ROLE_REDIRECTS.get(current_user.role, '/')
    thuNganId = pending.get('thu_ngan_id') if current_user.role == TaiKhoanRole.CASHIER else None
    pscId = pending.get('psc_id') or request.args.get('psc_id', type=int)
    phuongThuc = pending.get('phuong_thuc') or request.args.get('phuong_thuc') or PhuongThucThanhToan.CHUYEN_KHOAN.value

    gateway = request.args.get('gateway', '').strip().lower()
    if not gateway:
        if 'vnp_ResponseCode' in request.args:
            gateway = 'vnpay'
        elif 'resultCode' in request.args:
            gateway = 'momo'
        else:
            gateway = 'mock'

    thanhCongCong = False
    lyDoLoi = 'Giao dịch thanh toán trực tuyến thất bại! Không lưu hóa đơn. Vui lòng thử lại hoặc chuyển sang thanh toán trực tiếp.'
    maGiaoDich = None

    if gateway == 'vnpay':
        if dao.xac_thuc_chu_ky_vnpay(request.args) and request.args.get('vnp_ResponseCode') == '00':
            thanhCongCong = True
            maGiaoDich = request.args.get('vnp_TransactionNo') or request.args.get('vnp_TxnRef')
            phuongThuc = PhuongThucThanhToan.VNPAY.value
        else:
            lyDoLoi = 'Cổng VNPay trả về giao dịch không thành công hoặc bị hủy! Không lưu hóa đơn. Vui lòng thử lại hoặc thanh toán tiền mặt.'
    elif gateway == 'momo':
        if request.args.get('resultCode') == '0':
            thanhCongCong = True
            maGiaoDich = request.args.get('transId') or request.args.get('orderId')
            phuongThuc = PhuongThucThanhToan.MOMO.value
        else:
            lyDoLoi = 'Cổng MoMo trả về giao dịch thất bại hoặc bị hủy! Không lưu hóa đơn. Vui lòng thử lại hoặc thanh toán tiền mặt.'
    else:
        status = request.args.get('status', 'failed').strip().lower()
        if status == 'success':
            thanhCongCong = True
            maGiaoDich = request.args.get('ma_gd') or f"GD{datetime.now().strftime('%Y%m%d%H%M%S')}"
        elif status == 'timeout':
            lyDoLoi = 'Giao dịch hết thời gian chờ (timeout)! Không lưu hóa đơn. Vui lòng thử lại hoặc chuyển sang thanh toán trực tiếp bằng tiền mặt.'

    # B4.2: Cổng thanh toán báo lỗi / timeout -> không lưu hóa đơn
    if not thanhCongCong or not pscId:
        flash(lyDoLoi, 'danger')
        if returnPage == '/thuNgan' and pscId:
            return redirect(url_for('thuNgan_view', psc_id=pscId) + '#khung-thanh-toan')
        return redirect(returnPage)

    # B4.1: Giao dịch thành công kèm mã giao dịch -> lưu hóa đơn & cập nhật trạng thái phiếu
    thanhCong, hoaDon, thongBao = dao.lap_hoa_don_thanh_toan(
        phieuSuaChuaId=pscId,
        phuongThuc=phuongThuc,
        thuNganId=thuNganId,
        maGiaoDich=maGiaoDich
    )
    if thanhCong and hoaDon:
        flash(f'{thongBao} (Mã giao dịch: {maGiaoDich})', 'success')
        if returnPage == '/thuNgan':
            return redirect(url_for('thuNgan_view', hd_id=hoaDon.id, moi_thanh_toan=1) + '#khung-thanh-toan')
        return redirect(returnPage)

    flash(thongBao, 'warning')
    return redirect(returnPage)


@app.route('/thuNgan/in-hoa-don/<int:hd_id>')
@role_required(TaiKhoanRole.CASHIER, TaiKhoanRole.ADMIN, TaiKhoanRole.CUSTOMER)
def thuNgan_in_hoa_don_view(hd_id):
    hoaDon = dao.get_hoa_don_by_id(hd_id)
    if not hoaDon:
        flash('Không tìm thấy hóa đơn thanh toán!', 'warning')
        return redirect(ROLE_REDIRECTS.get(current_user.role, '/'))

    if current_user.role == TaiKhoanRole.CUSTOMER:
        if hoaDon.phieuSuaChua.phieuTiepNhan.xe.khachHang_id != current_user.nguoiDung_id:
            return redirect('/khachHang')

    phieuSuaChua = hoaDon.phieuSuaChua
    dsChiTiet = dao.get_ds_chi_tiet_sua_chua(phieuSuaChua.id) if phieuSuaChua else []
    tamTinh = (hoaDon.tongTienCong or 0) + (hoaDon.tongTienLinhKien or 0)
    tyLe = hoaDon.thueVAT or 0
    thueVatPhanTram = round((tyLe * 100) if tyLe <= 1 else tyLe, 2)
    if isinstance(thueVatPhanTram, float) and thueVatPhanTram.is_integer():
        thueVatPhanTram = int(thueVatPhanTram)

    return render_template(
        'thanhToan/inHoaDon.html',
        hd=hoaDon,
        psc=phieuSuaChua,
        ds_chi_tiet=dsChiTiet,
        tam_tinh=tamTinh,
        thue_vat=thueVatPhanTram
    )


@app.route('/khachHang')
@role_required(TaiKhoanRole.CUSTOMER)
def khachHang_view():
    thong_ke_kh = dao.get_thong_ke_khach_hang(current_user.nguoiDung_id)
    return render_template('nguoiDung/khachHangUI.html', thong_ke_kh=thong_ke_kh)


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
    elif not dao.is_valid_so_dt(soDT):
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
