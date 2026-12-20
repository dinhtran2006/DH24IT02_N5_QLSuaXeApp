import math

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

def is_valid_username(username):
    if not username:
        return False

    return not any(c.isspace() for c in username)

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




# Các ký tự bị cấm xuất hiện trong biển số xe Việt Nam
KI_TU_BI_CAM = {'I', 'J', 'O', 'W', 'Q'}

# Danh sách seri 2 chữ cái hợp lệ của ô tô chuyên dụng / liên doanh / rơ-moóc (4 hoặc 5 số)
SERI_O_TO_CHUYEN_DUNG = {'LD', 'RM', 'KT', 'NN', 'CD', 'HC', 'DA', 'MK', 'TĐ'}

# Riêng seri LA và SA của ô tô chỉ có biển 4 số
SERI_O_TO_CHI_4_SO = {'LA', 'SA'}


def chuan_hoa_va_kiem_tra_bien_so(bienSo, loaiXe=None):
    # Kiểm tra và chuẩn hóa biển số dựa theo loại xe ('Xe máy' / 'Ô tô')
    if not bienSo or not bienSo.strip():
        return '', 'Vui lòng nhập biển số xe!'

    bienSoGoc = bienSo.strip().upper()

    # Chỉ cho phép chữ cái A-Z, Đ, chữ số và các dấu phân cách '-', '.', khoảng trắng
    if not re.match(r'^[0-9A-ZĐ\s\-\.]+$', bienSoGoc):
        return bienSoGoc, 'Biển số xe chứa ký tự không hợp lệ!'

    chuoiSach = re.sub(r'[\s\-\.]', '', bienSoGoc)

    # 1. Kiểm tra ký tự bị cấm (I, J, O, W, Q)
    for kyTu in chuoiSach:
        if kyTu in KI_TU_BI_CAM:
            return bienSoGoc, f"Biển số không hợp lệ vì chứa ký tự bị cấm ({kyTu})!"

    # 2. Kiểm tra mã tỉnh (chỉ từ 11 đến 99, trừ 13)
    if len(chuoiSach) < 4 or not chuoiSach[:2].isdigit():
        return bienSoGoc, 'Biển số phải bắt đầu bằng mã tỉnh gồm 2 chữ số (11–99, trừ 13)!'

    maTinh = chuoiSach[:2]
    maTinhSo = int(maTinh)
    if maTinhSo < 11 or maTinhSo > 99 or maTinhSo == 13:
        return bienSoGoc, f"Mã tỉnh '{maTinh}' không hợp lệ (chỉ chấp nhận từ 11 đến 99, trừ 13)!"

    # Nếu chưa chọn loại xe thì chưa định dạng vội để tránh nhầm giữa Ô tô và Xe máy
    if loaiXe not in ('Xe máy', 'Ô tô'):
        return bienSoGoc, 'Vui lòng chọn loại xe (Ô tô / Xe máy) để chuẩn hóa biển số!'

    phanConLai = chuoiSach[2:]
    matchPhan = re.match(r'^([A-ZĐ]+)([0-9]+)$', phanConLai)
    if not matchPhan:
        return bienSoGoc, 'Biển số xe sai định dạng!'

    phanChu, phanSo = matchPhan.groups()

    # ==================== NHÁNH Ô TÔ ====================
    if loaiXe == 'Ô tô':
        if len(phanChu) == 1 and phanChu != 'Đ':
            if len(phanSo) == 4:
                return f"{maTinh}{phanChu}-{phanSo}", None
            if len(phanSo) == 5:
                return f"{maTinh}{phanChu}-{phanSo[:3]}.{phanSo[3:]}", None
            return bienSoGoc, 'Biển số ô tô không hợp lệ (chỉ chấp nhận 4 hoặc 5 chữ số sau seri)!'

        if len(phanChu) == 2:
            if phanChu in SERI_O_TO_CHI_4_SO:
                if len(phanSo) == 4:
                    return f"{maTinh}{phanChu}-{phanSo}", None
                return bienSoGoc, f"Biển số ô tô seri {phanChu} chỉ có định dạng 4 số!"

            if phanChu in SERI_O_TO_CHUYEN_DUNG:
                if len(phanSo) == 4:
                    return f"{maTinh}{phanChu}-{phanSo}", None
                if len(phanSo) == 5:
                    return f"{maTinh}{phanChu}-{phanSo[:3]}.{phanSo[3:]}", None
                return bienSoGoc, f"Biển số ô tô seri {phanChu} chỉ chấp nhận 4 hoặc 5 chữ số!"

            return bienSoGoc, f"Seri '{phanChu}' không có trong danh sách biển số ô tô chuyên dụng hợp lệ!"

        return bienSoGoc, 'Biển số ô tô sai định dạng!'

    # ==================== NHÁNH XE MÁY ====================
    # Trường hợp đặc biệt xe máy điện MĐ1–MĐ9: chỉ có 5 số (VD: 51MĐ123456 -> 51-MĐ1 234.56)
    if phanChu == 'MĐ':
        if len(phanSo) == 6 and phanSo[0] in '123456789':
            seriDien = f"MĐ{phanSo[0]}"
            soThuTu = phanSo[1:]
            return f"{maTinh}-{seriDien} {soThuTu[:3]}.{soThuTu[3:]}", None
        return bienSoGoc, 'Biển số xe máy điện (MĐ1–MĐ9) phải có đúng 5 chữ số!'

    # Xe máy 1 chữ cái + 1 chữ số seri + 4 hoặc 5 chữ số (VD: 51A12345 -> 51-A1 2345, 51A123456 -> 51-A1 234.56)
    if len(phanChu) == 1 and phanChu != 'Đ':
        if len(phanSo) == 5:
            seriXeMay = f"{phanChu}{phanSo[0]}"
            soThuTu = phanSo[1:]
            return f"{maTinh}-{seriXeMay} {soThuTu}", None
        if len(phanSo) == 6:
            seriXeMay = f"{phanChu}{phanSo[0]}"
            soThuTu = phanSo[1:]
            return f"{maTinh}-{seriXeMay} {soThuTu[:3]}.{soThuTu[3:]}", None
        return bienSoGoc, 'Biển số xe máy không hợp lệ (sau seri chữ-số phải có 4 hoặc 5 chữ số)!'

    # Xe máy 2 chữ cái + 4 hoặc 5 chữ số (VD: 51AA1234 -> 51-AA 1234, 51AA12345 -> 51-AA 123.45)
    if len(phanChu) == 2 and 'Đ' not in phanChu:
        if len(phanSo) == 4:
            return f"{maTinh}-{phanChu} {phanSo}", None
        if len(phanSo) == 5:
            return f"{maTinh}-{phanChu} {phanSo[:3]}.{phanSo[3:]}", None
        return bienSoGoc, 'Biển số xe máy 2 chữ cái phải có 4 hoặc 5 chữ số!'

    return bienSoGoc, 'Biển số xe máy sai định dạng!'


def normalize_bien_so(bienSo, loaiXe=None):
    bienSoChuan, _ = chuan_hoa_va_kiem_tra_bien_so(bienSo, loaiXe=loaiXe)
    return bienSoChuan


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


def is_valid_bien_so(bienSo, loaiXe=None):
    _, thongBaoLoi = chuan_hoa_va_kiem_tra_bien_so(bienSo, loaiXe=loaiXe)
    return thongBaoLoi is None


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
    loaiXe = loaiXe.strip()
    bienSo = normalize_bien_so(bienSo, loaiXe=loaiXe)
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


#DAO LÀM BÁO CÁO THỐNG KÊ
def _parse_date_range(tu_ngay=None, den_ngay=None):
    start, end = None, None
    try:
        if tu_ngay:
            start = datetime.strptime(tu_ngay.strip(), '%Y-%m-%d')
    except ValueError:
        pass
    try:
        if den_ngay:
            # Cộng 1 ngày để so sánh < end, tránh sót các phiếu trong ngày den_ngay (cột DateTime)
            end = datetime.strptime(den_ngay.strip(), '%Y-%m-%d') + timedelta(days=1)
    except ValueError:
        pass
    return start, end

def stats_ty_le_loai_xe(tu_ngay=None, den_ngay=None, trang=1):
    start, end = _parse_date_range(tu_ngay, den_ngay)

    base_query = (
        db.session.query(PhieuTiepNhan, Xe, NguoiDung)
        .join(Xe, PhieuTiepNhan.xe_id == Xe.id)
        .join(NguoiDung, Xe.khachHang_id == NguoiDung.id)
        .filter(PhieuTiepNhan.trangThai != TrangThaiPhieuTiepNhan.DA_HUY.value)
    )

    if start:
        base_query = base_query.filter(PhieuTiepNhan.ngayNhan >= start)
    if end:
        base_query = base_query.filter(PhieuTiepNhan.ngayNhan < end)

    # 1. Đếm toàn bộ loại xe cho biểu đồ tròn (không bị ảnh hưởng bởi phân trang)
    thong_ke_loai_xe = (
        base_query.with_entities(Xe.loaiXe, func.count(PhieuTiepNhan.id))
        .group_by(Xe.loaiXe)
        .all()
    )
    so_xe_theo_loai = {loai: so_luong for loai, so_luong in thong_ke_loai_xe}
    tn_tong = {
        'so_o_to': so_xe_theo_loai.get('Ô tô', 0),
        'so_xe_may': so_xe_theo_loai.get('Xe máy', 0)
    }

    # 2. Tính phân trang cho bảng danh sách phiếu tiếp nhận
    tong_so_phieu = base_query.count()
    so_dong_moi_trang = app.config.get('PAGE_SIZE', 6)
    tong_trang = math.ceil(tong_so_phieu / so_dong_moi_trang) if tong_so_phieu > 0 else 1
    trang_hien_tai = min(max(1, int(trang or 1)), tong_trang)

    # 3. Chỉ lấy dữ liệu của trang hiện tại
    ket_qua = (
        base_query.order_by(PhieuTiepNhan.ngayNhan.desc(), PhieuTiepNhan.id.desc())
        .offset((trang_hien_tai - 1) * so_dong_moi_trang)
        .limit(so_dong_moi_trang)
        .all()
    )

    ds_phieu_tiep_nhan = [
        {
            'ngay_nhan': p.ngayNhan.strftime('%d/%m/%Y %H:%M') if p.ngayNhan else '',
            'bien_so': xe.bienSo,
            'loai_xe': xe.loaiXe,
            'khach_hang': kh.hoTenND,
            'loi_mo_ta': p.loiMoTa,
            'trang_thai': p.trangThai
        }
        for p, xe, kh in ket_qua
    ]

    phan_trang = {
        'page': trang_hien_tai,
        'page_size': so_dong_moi_trang,
        'total_items': tong_so_phieu,
        'total_pages': tong_trang
    }
    return tn_tong, ds_phieu_tiep_nhan, phan_trang