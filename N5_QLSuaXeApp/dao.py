from N5_QLSuaXeApp.model import (
    HangMuc, LinhKien, TaiKhoan, NguoiDung,
    Xe, PhieuTiepNhan, QuyDinh, TrangThaiPhieuTiepNhan
)

from N5_QLSuaXeApp import app, db

from sqlalchemy import func, or_

from datetime import datetime, date, timedelta

import hashlib, re, cloudinary.uploader

def load_hangMucs(kw_hm=None):
    query = HangMuc.query.filter(func.lower(HangMuc.trangThai) != "ngừng kinh doanh")

    if kw_hm:
        query = query.filter(HangMuc.tenHM.contains(kw_hm))

    return query.order_by('id').all()


def load_linhKiens(kw_lk=None):
    query = LinhKien.query.filter(func.lower(LinhKien.trangThai) != "ngừng kinh doanh")

    if kw_lk:
        query = query.filter(LinhKien.tenLK.contains(kw_lk))

    return query.order_by('id').all()

def authenticate(username, password):
    password = str(hashlib.md5(password.strip().encode('utf-8')).hexdigest())

    return TaiKhoan.query.filter(TaiKhoan.username == username.strip(), TaiKhoan.password == password).first()

def get_taiKhoan_by_taiKhoan_id(taiKhoan_id):
    return TaiKhoan.query.get(int(taiKhoan_id))

def check_existing_username(username):
    return TaiKhoan.query.filter(TaiKhoan.username == username.strip()).first()

def check_existing_soDT(soDT, exclude_id=None):
    query = NguoiDung.query.filter(NguoiDung.soDT == soDT.strip())

    #Kiểm tra có tồn tại người dùng không hay chỉ có tài khoản. Và kiểm tra có người nào có số đt mới cập nhật chưa
    if exclude_id:
        #Bỏ qua chính bản thân người đang chỉnh sửa
        query = query.filter(NguoiDung.id != exclude_id)
    return query.first()

def update_profile(taiKhoan, soDT, avatar=None):
    if taiKhoan.nguoiDung:
        taiKhoan.nguoiDung.soDT = soDT.strip()

    #Tránh up file rỗng (and avatar.filename)
    if avatar and avatar.filename:
        res = cloudinary.uploader.upload(avatar)
        taiKhoan.avatar = res['secure_url']

    db.session.commit()

def update_password(taiKhoan, new_password):
    taiKhoan.password = str(hashlib.md5(new_password.strip().encode('utf-8')).hexdigest())

    db.session.commit()

def add_taiKhoan(hoTenND, soDT, username, password, avatar):
    nd = NguoiDung(hoTenND=hoTenND.strip(), soDT=soDT.strip())

    password = str(hashlib.md5(password.strip().encode('utf-8')).hexdigest())
    tk = TaiKhoan(username=username.strip(), password=password, nguoiDung=nd)

    if avatar and avatar.filename:
        res = cloudinary.uploader.upload(avatar)
        #Đường dẫn avatar
        tk.avatar = res['secure_url']

    db.session.add_all([nd, tk])
    db.session.commit()




# Định dạng biển số xe Việt Nam (Ô tô & Xe máy: VD 51A-123.45, 59-X1 123.45, 59X1-12345, 59-MĐ1 123.45, 29B1-1234)
BIEN_SO_REGEX = re.compile(
    r'^[1-9][0-9]-?(?:[A-Z]{1,2}[0-9]?|MĐ[0-9]?)[-\s]?(?:[0-9]{3}\.[0-9]{2}|[0-9]{4,5})$'
)
BIEN_SO_FORMAT_REGEX = re.compile(
    r'^([1-9][0-9])-?([A-Z]{1,2}[0-9]?|MĐ[0-9]?)[-\s]?([0-9]{3}\.[0-9]{2}|[0-9]{4,5})$'
)


def normalize_bien_so(bienSo):
    if not bienSo:
        return ''
    bienSoChuan = bienSo.strip().upper()
    bienSoChuan = re.sub(r'\s*-\s*', '-', bienSoChuan)
    bienSoChuan = re.sub(r'\s*\.\s*', '.', bienSoChuan)
    bienSoChuan = re.sub(r'\s+', ' ', bienSoChuan)

    match = BIEN_SO_FORMAT_REGEX.match(bienSoChuan)
    if not match:
        return bienSoChuan

    maTinh, seri, soThuTu = match.groups()
    soSach = soThuTu.replace('.', '')
    # Biển 5 số tự chèn dấu chấm (12345 -> 123.45), biển 4 số giữ nguyên
    soChuan = f"{soSach[:3]}.{soSach[3:]}" if len(soSach) == 5 else soSach
    return f"{maTinh}{seri}-{soChuan}"


def clean_bien_so_key(bienSo):
    if not bienSo:
        return ''
    return re.sub(r'[\s\-\.]', '', bienSo.strip().upper())


def chuan_hoa_cot_bien_so_db():
    # Biểu thức SQL chuẩn hóa cột Xe.bienSo (in hoa, bỏ dấu '-', '.', khoảng trắng) để tái sử dụng khi tra cứu
    return func.replace(
        func.replace(
            func.replace(func.upper(Xe.bienSo), '-', ''),
            '.', ''
        ),
        ' ', ''
    )


def is_valid_bien_so(bienSo):
    bienSoChuan = normalize_bien_so(bienSo)
    return bool(bienSoChuan and BIEN_SO_REGEX.match(bienSoChuan))


def is_valid_so_dt(soDienThoai):
    if not soDienThoai:
        return False
    soDienThoaiChuan = soDienThoai.strip()
    return soDienThoaiChuan.isdigit() and len(soDienThoaiChuan) == 10 and soDienThoaiChuan.startswith('0')


def get_quy_dinh_hien_hanh():
    return QuyDinh.query.first()


def get_so_xe_toi_da():
    quyDinh = get_quy_dinh_hien_hanh()
    return quyDinh.soXeToiDa if quyDinh else 30


def _get_today_range():
    ngayBatDau = datetime.combine(date.today(), datetime.min.time())
    ngayKetThuc = ngayBatDau + timedelta(days=1)
    return ngayBatDau, ngayKetThuc


def count_xe_tiep_nhan_hom_nay():
    # Đếm số phiếu tiếp nhận trong ngày hiện tại có trạng thái khác Đã hủy
    ngayBatDau, ngayKetThuc = _get_today_range()
    return PhieuTiepNhan.query.filter(
        PhieuTiepNhan.ngayNhan >= ngayBatDau,
        PhieuTiepNhan.ngayNhan < ngayKetThuc,
        PhieuTiepNhan.trangThai != TrangThaiPhieuTiepNhan.DA_HUY.value
    ).count()


def kiem_tra_so_xe_toi_da():
    # Kiểm tra số xe tiếp nhận hợp lệ trong ngày
    soXeHomNay = count_xe_tiep_nhan_hom_nay()
    quyDinh = get_quy_dinh_hien_hanh()
    if quyDinh:
        return quyDinh.kiemTraHopLe(soXeHomNay)
    return soXeHomNay < 30


def get_thong_ke_tiep_nhan_hom_nay():
    ngayBatDau, ngayKetThuc = _get_today_range()
    soXeToiDa = get_so_xe_toi_da()

    ketQuaThongKe = db.session.query(
        PhieuTiepNhan.trangThai,
        func.count(PhieuTiepNhan.id)
    ).filter(
        PhieuTiepNhan.ngayNhan >= ngayBatDau,
        PhieuTiepNhan.ngayNhan < ngayKetThuc
    ).group_by(PhieuTiepNhan.trangThai).all()

    soLuongTheoTrangThai = {trangThai: soLuong for trangThai, soLuong in ketQuaThongKe}
    soPhieuCho = soLuongTheoTrangThai.get(TrangThaiPhieuTiepNhan.PHIEU_CHO.value, 0)
    soPhieuDangXuLy = soLuongTheoTrangThai.get(TrangThaiPhieuTiepNhan.DANG_XU_LY.value, 0)
    soPhieuHoanThanh = soLuongTheoTrangThai.get(TrangThaiPhieuTiepNhan.HOAN_THANH.value, 0)
    soPhieuDaHuy = soLuongTheoTrangThai.get(TrangThaiPhieuTiepNhan.DA_HUY.value, 0)
    soXeHopLe = soPhieuCho + soPhieuDangXuLy + soPhieuHoanThanh

    return {
        'so_xe_hop_le': soXeHopLe,
        'so_xe_toi_da': soXeToiDa,
        'so_xe_con_lai': max(0, soXeToiDa - soXeHopLe),
        'nhan_du_so_xe_trong_ngay': soXeHopLe >= soXeToiDa,
        'so_phieu_cho': soPhieuCho,
        'so_phieu_dang_xu_ly': soPhieuDangXuLy,
        'so_phieu_hoan_thanh': soPhieuHoanThanh,
        'so_phieu_da_huy': soPhieuDaHuy
    }


def get_xe_by_bien_so(bienSo):
    tuKhoaBienSo = clean_bien_so_key(bienSo)
    if not tuKhoaBienSo:
        return None
    return Xe.query.filter(chuan_hoa_cot_bien_so_db() == tuKhoaBienSo).first()


def get_phieu_dang_xu_ly_cua_xe(xeId):
    # Kiểm tra xe có đang gắn với phiếu ở trạng thái Phiếu chờ hoặc Đang xử lý không (B4.3)
    return PhieuTiepNhan.query.filter(
        PhieuTiepNhan.xe_id == xeId,
        PhieuTiepNhan.trangThai.in_([
            TrangThaiPhieuTiepNhan.PHIEU_CHO.value,
            TrangThaiPhieuTiepNhan.DANG_XU_LY.value
        ])
    ).order_by(PhieuTiepNhan.id.desc()).first()


def get_nguoi_dung_by_so_dt(soDienThoai):
    if not soDienThoai:
        return None
    return NguoiDung.query.filter(NguoiDung.soDT == soDienThoai.strip()).first()


def lap_phieu_tiep_nhan(hoTenKhachHang, soDienThoai, bienSo, loaiXe, loiMoTa, nhanVienId, hanhDongSDT=None):
    # Lưu thông tin khách hàng, xe (nếu chưa có) và tạo phiếu tiếp nhận ở trạng thái Phiếu chờ (B6)
    hoTenKhachHang = hoTenKhachHang.strip()
    soDienThoai = soDienThoai.strip()
    bienSo = normalize_bien_so(bienSo)
    loaiXe = loaiXe.strip()
    loiMoTa = loiMoTa.strip()

    xe = get_xe_by_bien_so(bienSo)

    if xe:
        # Đảm bảo xe không đang trong quá trình sửa chữa (B4.3)
        if get_phieu_dang_xu_ly_cua_xe(xe.id):
            raise ValueError('Xe đang trong quá trình sửa chữa, không thể tạo phiếu mới!')

        # Xử lý khi SĐT nhập vào khác với SĐT chủ xe cũ đang lưu trong CSDL
        if xe.khachHang and xe.khachHang.soDT != soDienThoai:
            if hanhDongSDT == 'cap_nhat_sdt' and xe.khachHang.taiKhoan is None:
                # Khách vãng lai chưa có tài khoản: cập nhật SĐT mới trực tiếp trên bản ghi khách hàng cũ
                if check_existing_soDT(soDienThoai, exclude_id=xe.khachHang.id):
                    raise ValueError('Số điện thoại mới đã tồn tại trong hệ thống, không thể cập nhật trùng!')
                xe.khachHang.soDT = soDienThoai
                xe.khachHang.hoTenND = hoTenKhachHang
            elif hanhDongSDT == 'doi_chu_xe':
                # Xe đã sang tên chủ mới: giữ nguyên chủ cũ, liên kết xe sang chủ mới
                khachHangTheoSDT = get_nguoi_dung_by_so_dt(soDienThoai)
                if khachHangTheoSDT:
                    xe.khachHang = khachHangTheoSDT
                else:
                    khachHangMoi = NguoiDung(hoTenND=hoTenKhachHang, soDT=soDienThoai)
                    db.session.add(khachHangMoi)
                    xe.khachHang = khachHangMoi
            else:
                raise ValueError('Vui lòng xác nhận phương án xử lý khi thay đổi số điện thoại của xe đã có lịch sử!')

        xe.loaiXe = loaiXe
    else:
        # Xe mới: tìm khách hàng theo SĐT hoặc tạo mới
        khachHang = get_nguoi_dung_by_so_dt(soDienThoai)
        if not khachHang:
            khachHang = NguoiDung(hoTenND=hoTenKhachHang, soDT=soDienThoai)
            db.session.add(khachHang)

        xe = Xe(bienSo=bienSo, loaiXe=loaiXe, khachHang=khachHang)
        db.session.add(xe)

    phieuTiepNhan = PhieuTiepNhan(
        ngayNhan=datetime.now(),
        loiMoTa=loiMoTa,
        trangThai=TrangThaiPhieuTiepNhan.PHIEU_CHO.value,
        xe=xe,
        nhanVienTiepNhan_id=nhanVienId
    )
    db.session.add(phieuTiepNhan)
    db.session.commit()
    return phieuTiepNhan


def tra_cuu_phieu_tiep_nhan(tuKhoa=None, trangThai=None, ngay=None, trang=1):
    # Tra cứu và phân trang danh sách phiếu tiếp nhận
    query = PhieuTiepNhan.query.join(Xe, PhieuTiepNhan.xe_id == Xe.id).join(
        NguoiDung, Xe.khachHang_id == NguoiDung.id
    )

    if tuKhoa and tuKhoa.strip():
        tuKhoaChuan = tuKhoa.strip()
        tuKhoaBienSo = clean_bien_so_key(tuKhoaChuan)
        dieuKienLoc = [
            Xe.bienSo.contains(tuKhoaChuan),
            NguoiDung.hoTenND.contains(tuKhoaChuan),
            NguoiDung.soDT.contains(tuKhoaChuan)
        ]
        if tuKhoaBienSo:
            dieuKienLoc.append(chuan_hoa_cot_bien_so_db().contains(tuKhoaBienSo))
        query = query.filter(or_(*dieuKienLoc))

    if trangThai and trangThai.strip():
        query = query.filter(PhieuTiepNhan.trangThai == trangThai.strip())

    if ngay and ngay.strip():
        try:
            ngayLoc = datetime.strptime(ngay.strip(), '%Y-%m-%d').date()
            ngayBatDau = datetime.combine(ngayLoc, datetime.min.time())
            ngayKetThuc = ngayBatDau + timedelta(days=1)
            query = query.filter(PhieuTiepNhan.ngayNhan >= ngayBatDau, PhieuTiepNhan.ngayNhan < ngayKetThuc)
        except ValueError:
            pass

    tongSoPhieu = query.count()
    soDongMoiTrang = app.config.get('PAGE_SIZE', 6)
    trangHienTai = max(1, int(trang or 1))
    danhSachPhieu = (
        query.order_by(PhieuTiepNhan.id.desc())
        .offset((trangHienTai - 1) * soDongMoiTrang)
        .limit(soDongMoiTrang)
        .all()
    )

    return danhSachPhieu, tongSoPhieu


def huy_phieu_tiep_nhan(maPhieuTiepNhan):
    # Hủy phiếu tiếp nhận nếu đang ở trạng thái Phiếu chờ
    phieuTiepNhan = PhieuTiepNhan.query.get(int(maPhieuTiepNhan))
    if not phieuTiepNhan:
        return False, 'Không tìm thấy phiếu tiếp nhận!'

    if phieuTiepNhan.trangThai != TrangThaiPhieuTiepNhan.PHIEU_CHO.value:
        return False, 'Chỉ có thể hủy phiếu tiếp nhận đang ở trạng thái Phiếu chờ!'

    phieuTiepNhan.capNhatTrangThai(TrangThaiPhieuTiepNhan.DA_HUY.value)
    db.session.commit()
    return True, f'Đã hủy phiếu tiếp nhận #{phieuTiepNhan.id} (biển số {phieuTiepNhan.xe.bienSo}) thành công!'