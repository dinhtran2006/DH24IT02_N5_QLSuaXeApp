import math

from sqlalchemy.exc import IntegrityError

from N5_QLSuaXeApp.model import (
    HangMuc, LinhKien, TaiKhoan, NguoiDung,
    Xe, PhieuTiepNhan, QuyDinh, TrangThaiPhieuTiepNhan, PhieuSuaChua, TrangThaiPhieuSuaChua,
    VaiTroPhanCong, PhanCongSuaChua, TaiKhoanRole, TrangThaiTaiKhoan, ChiTietSuaChua,
    HoaDonThanhToan, PhuongThucThanhToan
)

from N5_QLSuaXeApp import app, db

from sqlalchemy import func, or_

from datetime import datetime, date, timedelta

import hashlib, hmac, json, re, urllib.parse, urllib.request, cloudinary.uploader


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

    # Kiểm tra có tồn tại người dùng không hay chỉ có tài khoản. Và kiểm tra có người nào có số đt mới cập nhật chưa
    if exclude_id:
        # Bỏ qua chính bản thân người đang chỉnh sửa
        query = query.filter(NguoiDung.id != exclude_id)
    return query.first()


def update_profile(taiKhoan, soDT, avatar=None):
    if taiKhoan.nguoiDung:
        taiKhoan.nguoiDung.soDT = soDT.strip()

    # Tránh up file rỗng (and avatar.filename)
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
        # Đường dẫn avatar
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


# DAO LÀM CHỨC NĂNG LẬP PHIẾU SỬA CHỮA
TRANG_THAI_PSC_DUOC_SUA = (
    TrangThaiPhieuSuaChua.DANG_KIEM_TRA.value,
    TrangThaiPhieuSuaChua.DANG_SUA_CHUA.value
)

def la_ktv_chinh(psc, ktv_id):
    return bool(psc and ktv_id and psc.ktvChinh and psc.ktvChinh.id == int(ktv_id))

def _hoan_lai_ton_kho(ctsc):
    if ctsc.linhKien_id and (ctsc.soLuongLKSuDung or 0) > 0 and ctsc.linhKien:
        ctsc.linhKien.soLuongTonKho = (ctsc.linhKien.soLuongTonKho or 0) + ctsc.soLuongLKSuDung
        if ctsc.linhKien.soLuongTonKho > 0 and ctsc.linhKien.trangThai.strip().lower() == 'hết hàng':
            ctsc.linhKien.trangThai = 'Đang kinh doanh'

def get_ds_phieu_tiep_nhan_by_trang_thai(trang_thai, trang=1, so_dong_moi_trang=None):
    if not trang_thai or not trang_thai.strip():
        return [], 0

    query = PhieuTiepNhan.query.filter(func.lower(PhieuTiepNhan.trangThai) == trang_thai.strip().lower())

    tong_so = query.count()
    page_size = so_dong_moi_trang or app.config.get('PAGE_SIZE', 6)
    tong_trang = math.ceil(tong_so / page_size) if tong_so > 0 else 1
    trang_hien_tai = min(max(1, int(trang or 1)), tong_trang)

    ds_phieu_tiep_nhan = (
        query.order_by(PhieuTiepNhan.id.asc())
        .offset((trang_hien_tai - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return ds_phieu_tiep_nhan, tong_so

def get_ds_phieu_sua_chua(kw=None, trang_thai=None, ngay=None, trang=1, so_dong_moi_trang=None):
    query = PhieuSuaChua.query

    if kw and kw.strip():
        tuKhoaChuan = kw.strip()
        tuKhoaBienSo = clean_bien_so_key(tuKhoaChuan)
        query = query.join(PhieuTiepNhan, PhieuSuaChua.phieuTiepNhan_id == PhieuTiepNhan.id).join(
            Xe, PhieuTiepNhan.xe_id == Xe.id
        )
        dieuKienLoc = [Xe.bienSo.contains(tuKhoaChuan)]
        if tuKhoaBienSo:
            dieuKienLoc.append(chuan_hoa_cot_bien_so_db().contains(tuKhoaBienSo))
        query = query.filter(or_(*dieuKienLoc))

    if trang_thai and trang_thai.strip():
        query = query.filter(PhieuSuaChua.trangThai == trang_thai.strip())

    if ngay and ngay.strip():
        try:
            ngayLoc = datetime.strptime(ngay.strip(), '%Y-%m-%d').date()
            ngayBatDau = datetime.combine(ngayLoc, datetime.min.time())
            ngayKetThuc = ngayBatDau + timedelta(days=1)
            query = query.filter(PhieuSuaChua.ngaySua >= ngayBatDau, PhieuSuaChua.ngaySua < ngayKetThuc)
        except ValueError:
            pass

    tong_so = query.count()
    page_size = so_dong_moi_trang or app.config.get('PAGE_SIZE', 6)
    tong_trang = math.ceil(tong_so / page_size) if tong_so > 0 else 1
    trang_hien_tai = min(max(1, int(trang or 1)), tong_trang)

    ds_phieu_sua_chua = (
        query.order_by(PhieuSuaChua.id.desc())
        .offset((trang_hien_tai - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return ds_phieu_sua_chua, tong_so


def get_phieu_sua_chua_by_id(psc_id):
    if not psc_id:
        return None
    return PhieuSuaChua.query.get(int(psc_id))


def get_ds_ktv_phu(psc_id):
    return PhanCongSuaChua.query.filter_by(phieuSuaChua_id=psc_id, vaiTro=VaiTroPhanCong.KTV_PHU.value
    ).order_by(PhanCongSuaChua.id).all()


def get_ds_ktv_kha_dung(psc_id):
    ds_da_phan_cong = PhanCongSuaChua.query.filter_by(phieuSuaChua_id=psc_id).all()
    ds_id_da_co = [pc.kyThuatVien_id for pc in ds_da_phan_cong]

    query = NguoiDung.query.join(TaiKhoan, NguoiDung.id == TaiKhoan.nguoiDung_id).filter(
        TaiKhoan.role == TaiKhoanRole.TECHNICIAN,
        TaiKhoan.trangThai == TrangThaiTaiKhoan.ACTIVE)
    if ds_id_da_co:
        query = query.filter(NguoiDung.id.notin_(ds_id_da_co))

    return query.order_by(NguoiDung.hoTenND).all()


def get_ds_chi_tiet_sua_chua(psc_id):
    return ChiTietSuaChua.query.filter_by(phieuSuaChua_id=psc_id).order_by(ChiTietSuaChua.id).all()


def nhan_sua_chua(ptn_id, ktv_chinh_id):
    ptn = PhieuTiepNhan.query.get(int(ptn_id))
    if not ptn:
        return None, 'Không tìm thấy phiếu tiếp nhận!'

    if ptn.trangThai != TrangThaiPhieuTiepNhan.PHIEU_CHO.value:
        return None, 'Chỉ có thể nhận sửa chữa phiếu đang ở trạng thái Phiếu chờ!'

    if ptn.phieuSuaChua:
        return None, 'Phiếu tiếp nhận này đã được lập phiếu sửa chữa rồi!'

    ptn.capNhatTrangThai(TrangThaiPhieuTiepNhan.DANG_XU_LY.value)

    psc = PhieuSuaChua(phieuTiepNhan_id=ptn.id, trangThai=TrangThaiPhieuSuaChua.DANG_KIEM_TRA.value)
    phan_cong = PhanCongSuaChua(phieuSuaChua=psc, kyThuatVien_id=int(ktv_chinh_id), vaiTro=VaiTroPhanCong.KTV_CHINH.value)

    db.session.add_all([psc, phan_cong])
    db.session.commit()
    return psc, f'Đã nhận sửa chữa và lập phiếu PSC{psc.id} thành công!'


def them_ktv_ho_tro(psc_id, ktv_id, nguoi_thao_tac_id):
    psc = get_phieu_sua_chua_by_id(int(psc_id))
    if not psc:
        return False, 'Không tìm thấy phiếu sửa chữa!'

    if not la_ktv_chinh(psc, nguoi_thao_tac_id):
        return False, 'Chỉ KTV chính của phiếu mới được thêm kỹ thuật viên hỗ trợ!'

    if psc.trangThai not in TRANG_THAI_PSC_DUOC_SUA:
        return False, 'Phiếu sửa chữa đã chốt, không thể thay đổi nhân sự!'

    if not ktv_id:
        return False, 'Vui lòng chọn kỹ thuật viên hỗ trợ!'

    try:
        ma_ktv = int(ktv_id)
    except ValueError:
        return False, 'Mã kỹ thuật viên không hợp lệ!'

    ktv = NguoiDung.query.join(TaiKhoan, NguoiDung.id == TaiKhoan.nguoiDung_id).filter(
        NguoiDung.id == ma_ktv,
        TaiKhoan.role == TaiKhoanRole.TECHNICIAN,
        TaiKhoan.trangThai == TrangThaiTaiKhoan.ACTIVE
    ).first()
    if not ktv:
        return False, 'Kỹ thuật viên không tồn tại hoặc tài khoản đã ngừng hoạt động!'

    da_co = PhanCongSuaChua.query.filter_by(phieuSuaChua_id=psc.id, kyThuatVien_id=ktv.id).first()
    if da_co:
        return False, f'Kỹ thuật viên {ktv.hoTenND} đã có trong phiếu PSC{psc.id}!'

    phan_cong = PhanCongSuaChua(phieuSuaChua_id=psc.id, kyThuatVien_id=ktv.id)
    db.session.add(phan_cong)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return False, f'Kỹ thuật viên {ktv.hoTenND} đã có trong phiếu PSC{psc.id}!'
    return True, f'Đã thêm KTV hỗ trợ {ktv.hoTenND} vào phiếu PSC{psc.id}!'


def xoa_ktv_ho_tro(psc_id, ktv_id, nguoi_thao_tac_id):
    psc = get_phieu_sua_chua_by_id(int(psc_id))
    if not psc:
        return False, 'Không tìm thấy phiếu sửa chữa!'

    if not la_ktv_chinh(psc, nguoi_thao_tac_id):
        return False, 'Chỉ KTV chính của phiếu mới được gỡ kỹ thuật viên hỗ trợ!'

    if psc.trangThai not in TRANG_THAI_PSC_DUOC_SUA:
        return False, 'Phiếu sửa chữa đã chốt, không thể thay đổi nhân sự!'

    phan_cong = PhanCongSuaChua.query.filter_by(phieuSuaChua_id=psc.id, kyThuatVien_id=int(ktv_id)).first()
    if not phan_cong:
        return False, 'Không tìm thấy kỹ thuật viên hỗ trợ trong phiếu này!'

    if phan_cong.vaiTro == VaiTroPhanCong.KTV_CHINH.value:
        return False, 'Không thể gỡ KTV chính khỏi phiếu sửa chữa!'

    ten_ktv = phan_cong.kyThuatVien.hoTenND if phan_cong.kyThuatVien else ''
    db.session.delete(phan_cong)
    db.session.commit()
    return True, f'Đã gỡ KTV hỗ trợ {ten_ktv} khỏi phiếu PSC{psc.id}!'


def them_chi_tiet_sua_chua(psc_id, hang_muc_id, linh_kien_id=None, so_luong=0, nguoi_thao_tac_id=None):
    psc = get_phieu_sua_chua_by_id(int(psc_id))
    if not psc:
        return False, 'Không tìm thấy phiếu sửa chữa!'

    if not la_ktv_chinh(psc, nguoi_thao_tac_id):
        return False, 'Chỉ KTV chính của phiếu mới được thêm hạng mục hoặc linh kiện!'

    if psc.trangThai not in TRANG_THAI_PSC_DUOC_SUA:
        return False, 'Phiếu sửa chữa đã chốt, không thể thêm hạng mục hoặc linh kiện!'

    if not hang_muc_id:
        return False, 'Vui lòng chọn hạng mục sửa chữa!'

    try:
        ma_hm = int(hang_muc_id)
    except ValueError:
        return False, 'Hạng mục sửa chữa không hợp lệ!'

    hm = HangMuc.query.get(ma_hm)
    if not hm or hm.trangThai.strip().lower() == 'ngừng kinh doanh':
        return False, 'Hạng mục sửa chữa không tồn tại hoặc đã ngừng kinh doanh!'

    try:
        sl = int(so_luong) if so_luong not in (None, '') else 0
    except ValueError:
        return False, 'Số lượng linh kiện phải là số nguyên!'

    if sl < 0:
        return False, 'Số lượng linh kiện không được âm!'

    if linh_kien_id:
        try:
            ma_lk = int(linh_kien_id)
        except ValueError:
            return False, 'Linh kiện sửa chữa không hợp lệ!'

        lk = LinhKien.query.get(ma_lk)
        if not lk or lk.trangThai.strip().lower() == 'ngừng kinh doanh':
            return False, 'Linh kiện không tồn tại hoặc đã ngừng kinh doanh!'

        if sl <= 0:
            return False, 'Số lượng linh kiện phải lớn hơn 0!'

        ton_kho = lk.soLuongTonKho or 0
        if sl > ton_kho:
            return False, f'Tồn kho linh kiện "{lk.tenLK}" không đủ (chỉ còn {ton_kho})!'

        lk.soLuongTonKho = ton_kho - sl
        if lk.soLuongTonKho == 0:
            lk.trangThai = 'Hết hàng'

        ct = ChiTietSuaChua(
            phieuSuaChua_id=psc.id,
            hangMuc_id=hm.id,
            linhKien_id=lk.id,
            soLuongLKSuDung=sl,
            donGiaLKThucTe=lk.giaNiemYet or 0,
            donGiaHMThucTe=hm.tienCong or 0
        )
    else:
        if sl > 0:
            return False, 'Vui lòng chọn linh kiện khi nhập số lượng lớn hơn 0!'

        ct = ChiTietSuaChua(
            phieuSuaChua_id=psc.id,
            hangMuc_id=hm.id,
            linhKien_id=None,
            soLuongLKSuDung=0,
            donGiaLKThucTe=0,
            donGiaHMThucTe=hm.tienCong or 0
        )

    db.session.add(ct)
    db.session.commit()
    return True, f'Đã thêm hạng mục "{hm.tenHM}" vào phiếu PSC{psc.id}!'


def xoa_chi_tiet_sua_chua(psc_id, ct_id, nguoi_thao_tac_id):
    psc = get_phieu_sua_chua_by_id(int(psc_id))
    if not psc:
        return False, 'Không tìm thấy phiếu sửa chữa!'

    if not la_ktv_chinh(psc, nguoi_thao_tac_id):
        return False, 'Chỉ KTV chính của phiếu mới được xóa chi tiết sửa chữa!'

    if psc.trangThai not in TRANG_THAI_PSC_DUOC_SUA:
        return False, f'Phiếu sửa chữa đang ở trạng thái "{psc.trangThai}", không thể xóa chi tiết!'

    ct = ChiTietSuaChua.query.filter_by(id=int(ct_id), phieuSuaChua_id=psc.id).first()
    if not ct:
        return False, 'Không tìm thấy dòng chi tiết sửa chữa!'

    _hoan_lai_ton_kho(ct)
    db.session.delete(ct)
    db.session.commit()
    return True, f'Đã xóa dòng chi tiết khỏi phiếu PSC{psc.id}!'


def bat_dau_sua_chua(psc_id, nguoi_thao_tac_id):
    psc = get_phieu_sua_chua_by_id(int(psc_id))
    if not psc:
        return False, 'Không tìm thấy phiếu sửa chữa!'

    if not la_ktv_chinh(psc, nguoi_thao_tac_id):
        return False, 'Chỉ KTV chính của phiếu mới được bắt đầu sửa chữa!'

    if psc.trangThai != TrangThaiPhieuSuaChua.DANG_KIEM_TRA.value:
        return False, 'Chỉ phiếu ở trạng thái "Đang kiểm tra" mới bắt đầu sửa chữa được!'

    if not psc.dsChiTietSuaChua:
        return False, 'Vui lòng thêm ít nhất 1 hạng mục sửa chữa trước khi bắt đầu sửa!'

    psc.capNhatTrangThai(TrangThaiPhieuSuaChua.DANG_SUA_CHUA.value)
    db.session.commit()
    return True, f'Phiếu PSC{psc.id} đã chuyển sang trạng thái Đang sửa chữa!'


def huy_sua_chua(psc_id, nguoi_thao_tac_id):
    psc = get_phieu_sua_chua_by_id(int(psc_id))
    if not psc:
        return False, 'Không tìm thấy phiếu sửa chữa!'

    if not la_ktv_chinh(psc, nguoi_thao_tac_id):
        return False, 'Chỉ KTV chính của phiếu mới được hủy sửa chữa!'

    if psc.trangThai != TrangThaiPhieuSuaChua.DANG_KIEM_TRA.value:
        return False, 'Chỉ có thể hủy phiếu sửa chữa ở trạng thái "Đang kiểm tra"!'

    for ct in psc.dsChiTietSuaChua:
        _hoan_lai_ton_kho(ct)

    psc.capNhatTrangThai(TrangThaiPhieuSuaChua.DA_HUY.value)
    psc.phieuTiepNhan.capNhatTrangThai(TrangThaiPhieuTiepNhan.DA_HUY.value)
    db.session.commit()
    return True, f'Đã hủy phiếu PSC{psc.id} (phiếu tiếp nhận #{psc.phieuTiepNhan_id} chuyển sang Đã hủy) và hoàn lại tồn kho!'


def hoan_thanh_sua_chua(psc_id, nguoi_thao_tac_id):
    psc = get_phieu_sua_chua_by_id(int(psc_id))
    if not psc:
        return False, 'Không tìm thấy phiếu sửa chữa!'

    if not la_ktv_chinh(psc, nguoi_thao_tac_id):
        return False, 'Chỉ KTV chính của phiếu mới được xác nhận hoàn thành sửa chữa!'

    if psc.trangThai != TrangThaiPhieuSuaChua.DANG_SUA_CHUA.value:
        return False, 'Chỉ phiếu ở trạng thái "Đang sửa chữa" mới xác nhận hoàn thành được!'

    if not psc.dsChiTietSuaChua:
        return False, 'Phiếu sửa chữa chưa có hạng mục nào, không thể hoàn thành!'

    psc.capNhatTrangThai(TrangThaiPhieuSuaChua.DA_SUA_XONG.value)
    psc.phieuTiepNhan.capNhatTrangThai(TrangThaiPhieuTiepNhan.HOAN_THANH.value)
    db.session.commit()
    return True, f'Đã hoàn thành sửa chữa phiếu PSC{psc.id}! Phiếu đã chuyển sang bộ phận Thu ngân.'

# DAO LÀM BÁO CÁO THỐNG KÊ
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


def stats_loi_thuong_gap(tu_ngay=None, den_ngay=None, loai_xe=None, trang=1):
    start, end = _parse_date_range(tu_ngay, den_ngay)

    base_query = (
        db.session.query(
            HangMuc.tenHM.label('ten'),
            func.count(ChiTietSuaChua.id).label('so_luot')
        )
        .join(ChiTietSuaChua, ChiTietSuaChua.hangMuc_id == HangMuc.id)
        .join(PhieuSuaChua, ChiTietSuaChua.phieuSuaChua_id == PhieuSuaChua.id)
        .join(PhieuTiepNhan, PhieuSuaChua.phieuTiepNhan_id == PhieuTiepNhan.id)
        .join(Xe, PhieuTiepNhan.xe_id == Xe.id)
        .filter(
            PhieuSuaChua.trangThai != TrangThaiPhieuSuaChua.DA_HUY.value,
            PhieuTiepNhan.trangThai != TrangThaiPhieuTiepNhan.DA_HUY.value
        )
    )

    if start:
        base_query = base_query.filter(PhieuSuaChua.ngaySua >= start)
    if end:
        base_query = base_query.filter(PhieuSuaChua.ngaySua < end)
    if loai_xe and loai_xe.strip():
        base_query = base_query.filter(Xe.loaiXe == loai_xe.strip())

    grouped_query = (
        base_query.group_by(HangMuc.id, HangMuc.tenHM)
        .order_by(func.count(ChiTietSuaChua.id).desc(), HangMuc.tenHM)
    )

    all_rows = grouped_query.all()
    loi_rows = [{'ten': ten, 'so_luot': int(so_luot or 0)} for ten, so_luot in all_rows]

    tong_so = len(loi_rows)
    so_dong_moi_trang = app.config.get('PAGE_SIZE', 6)
    tong_trang = math.ceil(tong_so / so_dong_moi_trang) if tong_so > 0 else 1
    trang_hien_tai = min(max(1, int(trang or 1)), tong_trang)

    page_rows = (
        grouped_query.offset((trang_hien_tai - 1) * so_dong_moi_trang)
        .limit(so_dong_moi_trang).all()
    )
    loi_ds_trang = [{'ten': ten, 'so_luot': int(so_luot or 0)} for ten, so_luot in page_rows]

    phan_trang = {
        'page': trang_hien_tai,
        'page_size': so_dong_moi_trang,
        'total_items': tong_so,
        'total_pages': tong_trang
    }
    return loi_rows, loi_ds_trang, phan_trang


# ==================== NGHIỆP VỤ THANH TOÁN THU NGÂN (UC04) ====================

def get_ty_le_vat_hien_hanh():
    # Quy định có thể lưu 0.1 (10%) hoặc 10 (10%) -> chuẩn hóa về tỷ lệ thập phân 0.1
    quyDinh = get_quy_dinh_hien_hanh()
    if not quyDinh or quyDinh.thueVAT is None:
        return 0.1
    return (quyDinh.thueVAT / 100.0) if quyDinh.thueVAT > 1 else float(quyDinh.thueVAT)


def tinh_chi_phi_phieu_sua_chua(phieuSuaChua, tyLeVAT=None):
    if tyLeVAT is None:
        tyLeVAT = get_ty_le_vat_hien_hanh()

    tongTienCong = float(phieuSuaChua.tinhTongTienCong() or 0)
    tongTienLinhKien = float(phieuSuaChua.tinhTongTienLinhKien() or 0)
    tamTinh = tongTienCong + tongTienLinhKien
    tienVAT = round(tamTinh * tyLeVAT)
    tongThanhToan = round(tamTinh + tienVAT)
    thueVatPhanTram = round(tyLeVAT * 100, 2)
    if thueVatPhanTram.is_integer():
        thueVatPhanTram = int(thueVatPhanTram)

    return {
        'tong_tien_cong': tongTienCong,
        'tong_tien_linh_kien': tongTienLinhKien,
        'tam_tinh': tamTinh,
        'ty_le_vat': tyLeVAT,
        'thue_vat_phan_tram': thueVatPhanTram,
        'tien_vat': tienVAT,
        'tong_thanh_toan': tongThanhToan
    }


def get_ds_psc_cho_thanh_toan(tuKhoa=None, trang=1, so_dong_moi_trang=None):
    # B1: Lấy các phiếu sửa chữa ở trạng thái Đã sửa xong và chưa có hóa đơn
    query = (
        PhieuSuaChua.query
        .join(PhieuTiepNhan, PhieuSuaChua.phieuTiepNhan_id == PhieuTiepNhan.id)
        .join(Xe, PhieuTiepNhan.xe_id == Xe.id)
        .join(NguoiDung, Xe.khachHang_id == NguoiDung.id)
        .outerjoin(HoaDonThanhToan, HoaDonThanhToan.phieuSuaChua_id == PhieuSuaChua.id)
        .filter(
            PhieuSuaChua.trangThai == TrangThaiPhieuSuaChua.DA_SUA_XONG.value,
            HoaDonThanhToan.id.is_(None)
        )
    )

    if tuKhoa and tuKhoa.strip():
        tuKhoaChuan = tuKhoa.strip()
        tuKhoaBienSo = clean_bien_so_key(tuKhoaChuan)
        dieuKien = [
            Xe.bienSo.contains(tuKhoaChuan),
            NguoiDung.hoTenND.contains(tuKhoaChuan),
            NguoiDung.soDT.contains(tuKhoaChuan)
        ]
        if tuKhoaBienSo:
            dieuKien.append(chuan_hoa_cot_bien_so_db().contains(tuKhoaBienSo))
        matchPsc = re.match(r'^PSC0*(\d+)$', tuKhoaChuan.upper())
        if matchPsc:
            dieuKien.append(PhieuSuaChua.id == int(matchPsc.group(1)))
        elif tuKhoaChuan.isdigit():
            dieuKien.append(PhieuSuaChua.id == int(tuKhoaChuan))
        query = query.filter(or_(*dieuKien))

    tong_so = query.count()
    page_size = so_dong_moi_trang or app.config.get('PAGE_SIZE', 6)
    tong_trang = math.ceil(tong_so / page_size) if tong_so > 0 else 1
    trang_hien_tai = min(max(1, int(trang or 1)), tong_trang)

    danhSachPsc = (
        query.order_by(PhieuSuaChua.id.desc())
        .offset((trang_hien_tai - 1) * page_size)
        .limit(page_size)
        .all()
    )
    tyLeVAT = get_ty_le_vat_hien_hanh()
    for phieuSuaChua in danhSachPsc:
        chiPhi = tinh_chi_phi_phieu_sua_chua(phieuSuaChua, tyLeVAT=tyLeVAT)
        phieuSuaChua.tongPhaiThanhToan = chiPhi['tong_thanh_toan']
    return danhSachPsc, tong_so


def get_ds_hoa_don(tuKhoa=None, trang=1, so_dong_moi_trang=None):
    query = (
        HoaDonThanhToan.query
        .join(PhieuSuaChua, HoaDonThanhToan.phieuSuaChua_id == PhieuSuaChua.id)
        .join(PhieuTiepNhan, PhieuSuaChua.phieuTiepNhan_id == PhieuTiepNhan.id)
        .join(Xe, PhieuTiepNhan.xe_id == Xe.id)
        .join(NguoiDung, Xe.khachHang_id == NguoiDung.id)
    )

    if tuKhoa and tuKhoa.strip():
        tuKhoaChuan = tuKhoa.strip()
        tuKhoaBienSo = clean_bien_so_key(tuKhoaChuan)
        dieuKien = [
            Xe.bienSo.contains(tuKhoaChuan),
            NguoiDung.hoTenND.contains(tuKhoaChuan),
            NguoiDung.soDT.contains(tuKhoaChuan),
            HoaDonThanhToan.maGD.contains(tuKhoaChuan)
        ]
        if tuKhoaBienSo:
            dieuKien.append(chuan_hoa_cot_bien_so_db().contains(tuKhoaBienSo))
        matchHd = re.match(r'^HD0*(\d+)$', tuKhoaChuan.upper())
        matchPsc = re.match(r'^PSC0*(\d+)$', tuKhoaChuan.upper())
        if matchHd:
            dieuKien.append(HoaDonThanhToan.id == int(matchHd.group(1)))
        elif matchPsc:
            dieuKien.append(PhieuSuaChua.id == int(matchPsc.group(1)))
        elif tuKhoaChuan.isdigit():
            soTim = int(tuKhoaChuan)
            dieuKien.append(HoaDonThanhToan.id == soTim)
            dieuKien.append(PhieuSuaChua.id == soTim)
        query = query.filter(or_(*dieuKien))

    tong_so = query.count()
    page_size = so_dong_moi_trang or app.config.get('PAGE_SIZE', 6)
    tong_trang = math.ceil(tong_so / page_size) if tong_so > 0 else 1
    trang_hien_tai = min(max(1, int(trang or 1)), tong_trang)

    danhSachHd = (
        query.order_by(HoaDonThanhToan.ngayThanhToan.desc(), HoaDonThanhToan.id.desc())
        .offset((trang_hien_tai - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return danhSachHd, tong_so


def get_hoa_don_by_id(hoaDonId):
    return HoaDonThanhToan.query.get(int(hoaDonId))


def tao_url_vietqr(soTien, noiDung):
    bankId = app.config.get('BANK_ID', 'VCB')
    soTaiKhoan = app.config.get('BANK_ACCOUNT_NO', '1029384756')
    tenTaiKhoan = app.config.get('BANK_ACCOUNT_NAME', 'TRUNG TAM SUA XE CHEN HAO')
    params = urllib.parse.urlencode({
        'amount': int(round(soTien or 0)),
        'addInfo': noiDung,
        'accountName': tenTaiKhoan
    })
    return f"https://img.vietqr.io/image/{bankId}-{soTaiKhoan}-compact2.png?{params}"


def tao_yeu_cau_cong_thanh_toan(phieuSuaChua, tongThanhToan, phuongThuc, returnUrl, clientIp='127.0.0.1'):
    """
    Kết hợp PA 1 (VNPay / MoMo Sandbox) + PA 3 (Mock Gateway fallback):
    - Nếu PAYMENT_MODE là 'vnpay' hoặc 'momo' và đã có khóa sandbox: tạo URL cổng thật.
    - Nếu chưa có khóa hoặc gọi API sandbox lỗi: tự động fallback sang cổng mô phỏng nội bộ ('mock').
    """
    mode = (app.config.get('PAYMENT_MODE') or 'mock').strip().lower()
    soTienInt = int(round(tongThanhToan or 0))
    bienSo = phieuSuaChua.phieuTiepNhan.xe.bienSo
    noiDung = f"TT PSC{phieuSuaChua.id} {bienSo}"
    maThamChieu = f"PSC{phieuSuaChua.id}_{int(datetime.now().timestamp())}"

    # 1. VNPay Sandbox (HMAC-SHA512 bằng thư viện chuẩn Python)
    if mode == 'vnpay' or (phuongThuc == PhuongThucThanhToan.VNPAY.value and app.config.get('VNPAY_TMN_CODE')):
        tmnCode = (app.config.get('VNPAY_TMN_CODE') or '').strip()
        hashSecret = (app.config.get('VNPAY_HASH_SECRET') or '').strip()
        vnpUrl = app.config.get('VNPAY_URL', 'https://sandbox.vnpayment.vn/paymentv2/vpcpay.html')
        if tmnCode and hashSecret:
            vnpParams = {
                'vnp_Version': '2.1.0',
                'vnp_Command': 'pay',
                'vnp_TmnCode': tmnCode,
                'vnp_Amount': str(soTienInt * 100),
                'vnp_CurrCode': 'VND',
                'vnp_TxnRef': maThamChieu,
                'vnp_OrderInfo': noiDung,
                'vnp_OrderType': 'other',
                'vnp_Locale': 'vn',
                'vnp_ReturnUrl': returnUrl,
                'vnp_IpAddr': clientIp or '127.0.0.1',
                'vnp_CreateDate': datetime.now().strftime('%Y%m%d%H%M%S')
            }
            sortedItems = sorted(vnpParams.items())
            hashData = '&'.join(f"{k}={urllib.parse.quote_plus(str(v))}" for k, v in sortedItems)
            secureHash = hmac.new(hashSecret.encode('utf-8'), hashData.encode('utf-8'), hashlib.sha512).hexdigest()
            return 'vnpay', f"{vnpUrl}?{hashData}&vnp_SecureHash={secureHash}"

    # 2. MoMo Sandbox (HMAC-SHA256 bằng thư viện chuẩn Python)
    if mode == 'momo' or (phuongThuc == PhuongThucThanhToan.MOMO.value and app.config.get('MOMO_PARTNER_CODE')):
        partnerCode = (app.config.get('MOMO_PARTNER_CODE') or '').strip()
        accessKey = (app.config.get('MOMO_ACCESS_KEY') or '').strip()
        secretKey = (app.config.get('MOMO_SECRET_KEY') or '').strip()
        endpoint = app.config.get('MOMO_ENDPOINT', 'https://test-payment.momo.vn/v2/gateway/api/create')
        if partnerCode and accessKey and secretKey:
            requestId = maThamChieu
            orderId = maThamChieu
            extraData = ''
            requestType = 'captureWallet'
            rawSignature = (
                f"accessKey={accessKey}&amount={soTienInt}&extraData={extraData}"
                f"&ipnUrl={returnUrl}&orderId={orderId}&orderInfo={noiDung}"
                f"&partnerCode={partnerCode}&redirectUrl={returnUrl}"
                f"&requestId={requestId}&requestType={requestType}"
            )
            signature = hmac.new(secretKey.encode('utf-8'), rawSignature.encode('utf-8'), hashlib.sha256).hexdigest()
            payload = {
                'partnerCode': partnerCode,
                'accessKey': accessKey,
                'requestId': requestId,
                'amount': str(soTienInt),
                'orderId': orderId,
                'orderInfo': noiDung,
                'redirectUrl': returnUrl,
                'ipnUrl': returnUrl,
                'extraData': extraData,
                'requestType': requestType,
                'signature': signature,
                'lang': 'vi'
            }
            try:
                req = urllib.request.Request(
                    endpoint,
                    data=json.dumps(payload).encode('utf-8'),
                    headers={'Content-Type': 'application/json'}
                )
                with urllib.request.urlopen(req, timeout=8) as resp:
                    ketQua = json.loads(resp.read().decode('utf-8'))
                    if ketQua.get('resultCode') == 0 and ketQua.get('payUrl'):
                        return 'momo', ketQua['payUrl']
            except Exception:
                pass

    # 3. Fallback mặc định: Cổng thanh toán mô phỏng nội bộ (chạy ổn định 100% không phụ thuộc mạng)
    return 'mock', None


def xac_thuc_chu_ky_vnpay(argsDict):
    hashSecret = (app.config.get('VNPAY_HASH_SECRET') or '').strip()
    receivedHash = argsDict.get('vnp_SecureHash', '')
    if not hashSecret or not receivedHash:
        return False
    filtered = {
        k: v for k, v in argsDict.items()
        if k.startswith('vnp_') and k not in ('vnp_SecureHash', 'vnp_SecureHashType')
    }
    hashData = '&'.join(f"{k}={urllib.parse.quote_plus(str(v))}" for k, v in sorted(filtered.items()))
    expectedHash = hmac.new(hashSecret.encode('utf-8'), hashData.encode('utf-8'), hashlib.sha512).hexdigest()
    return hmac.compare_digest(expectedHash.lower(), receivedHash.lower())


def lap_hoa_don_thanh_toan(phieuSuaChuaId, phuongThuc, thuNganId=None, maGiaoDich=None, tienKhachDua=None):
    # B1.1: Kiểm tra phiếu sửa chữa tồn tại, đang ở trạng thái Đã sửa xong và chưa thanh toán
    phieuSuaChua = PhieuSuaChua.query.get(int(phieuSuaChuaId))
    if not phieuSuaChua:
        return False, None, 'Không tìm thấy phiếu sửa chữa!'
    if phieuSuaChua.hoaDonThanhToan is not None or phieuSuaChua.trangThai == TrangThaiPhieuSuaChua.DA_THANH_TOAN.value:
        return False, None, f'Phiếu PSC{phieuSuaChua.id} đã được thanh toán trước đó!'
    if phieuSuaChua.trangThai != TrangThaiPhieuSuaChua.DA_SUA_XONG.value:
        return False, None, 'Phiếu sửa chữa chưa ở trạng thái Đã sửa xong, không thể lập hóa đơn!'

    # B3: Tính tổng chi phí kèm VAT theo quy định hiện hành
    chiPhi = tinh_chi_phi_phieu_sua_chua(phieuSuaChua)
    tongThanhToan = chiPhi['tong_thanh_toan']

    # Kiểm tra đủ tiền nếu thanh toán trực tiếp bằng tiền mặt (B4)
    if phuongThuc == PhuongThucThanhToan.TIEN_MAT.value and tienKhachDua is not None:
        if float(tienKhachDua) < tongThanhToan:
            return False, None, 'Số tiền khách đưa chưa đủ để thanh toán hóa đơn!'

    # B5: Lưu hóa đơn thanh toán và cập nhật trạng thái phiếu sửa chữa thành Đã thanh toán
    hoaDon = HoaDonThanhToan(
        phuongThucThanhToan=phuongThuc,
        ngayThanhToan=datetime.now(),
        thueVAT=chiPhi['ty_le_vat'],
        tongTienCong=chiPhi['tong_tien_cong'],
        tongTienLinhKien=chiPhi['tong_tien_linh_kien'],
        tienVAT=chiPhi['tien_vat'],
        tongTien=tongThanhToan,
        maGD=maGiaoDich,
        phieuSuaChua_id=phieuSuaChua.id,
        thuNgan_id=thuNganId
    )
    phieuSuaChua.capNhatTrangThai(TrangThaiPhieuSuaChua.DA_THANH_TOAN.value)
    if phieuSuaChua.phieuTiepNhan:
        phieuSuaChua.phieuTiepNhan.capNhatTrangThai(TrangThaiPhieuTiepNhan.HOAN_THANH.value)

    db.session.add(hoaDon)
    db.session.commit()
    return True, hoaDon, f'Thanh toán thành công! Đã lập hóa đơn HD{hoaDon.id} cho phiếu PSC{phieuSuaChua.id}.'


def stats_doanh_thu(tu_ngay=None, den_ngay=None, ky='thang', trang=1):
    # Task 2: Thống kê doanh thu theo ngày / tháng / năm từ bảng HoaDonThanhToan cho Chart.js
    start, end = _parse_date_range(tu_ngay, den_ngay)

    query = HoaDonThanhToan.query
    if start:
        query = query.filter(HoaDonThanhToan.ngayThanhToan >= start)
    if end:
        query = query.filter(HoaDonThanhToan.ngayThanhToan < end)

    danhSachHoaDon = query.order_by(HoaDonThanhToan.ngayThanhToan.asc()).all()

    nhomDoanhThu = {}
    tongTienCongAll = 0.0
    tongTienLinhKienAll = 0.0
    tongVatAll = 0.0
    tongDoanhThuAll = 0.0

    for hoaDon in danhSachHoaDon:
        ngayTT = hoaDon.ngayThanhToan
        if not ngayTT:
            continue

        if ky == 'ngay':
            sortKey = ngayTT.strftime('%Y-%m-%d')
            label = ngayTT.strftime('%d/%m/%Y')
        elif ky == 'nam':
            sortKey = ngayTT.strftime('%Y')
            label = f"Năm {ngayTT.strftime('%Y')}"
        else:
            sortKey = ngayTT.strftime('%Y-%m')
            label = ngayTT.strftime('%m/%Y')

        tienCong = float(hoaDon.tongTienCong or 0)
        tienLinhKien = float(hoaDon.tongTienLinhKien or 0)
        tienVat = float(hoaDon.tienVAT or 0)
        tongTien = float(hoaDon.tongTien or 0)

        # Dự phòng nếu bản ghi cũ chưa lưu snapshot tiền công / linh kiện
        if tienCong == 0 and tienLinhKien == 0 and hoaDon.phieuSuaChua:
            tienCong = float(hoaDon.phieuSuaChua.tinhTongTienCong() or 0)
            tienLinhKien = float(hoaDon.phieuSuaChua.tinhTongTienLinhKien() or 0)
            if tienVat == 0 and tongTien > (tienCong + tienLinhKien):
                tienVat = tongTien - (tienCong + tienLinhKien)

        if sortKey not in nhomDoanhThu:
            nhomDoanhThu[sortKey] = {
                'label': label,
                'so_hoa_don': 0,
                'tien_cong': 0.0,
                'tien_linh_kien': 0.0,
                'thue_vat': 0.0,
                'tong_tien': 0.0
            }

        nhom = nhomDoanhThu[sortKey]
        nhom['so_hoa_don'] += 1
        nhom['tien_cong'] += tienCong
        nhom['tien_linh_kien'] += tienLinhKien
        nhom['thue_vat'] += tienVat
        nhom['tong_tien'] += tongTien

        tongTienCongAll += tienCong
        tongTienLinhKienAll += tienLinhKien
        tongVatAll += tienVat
        tongDoanhThuAll += tongTien

    dt_tong = {
        'tong_so_hoa_don': len(danhSachHoaDon),
        'tong_doanh_thu': tongDoanhThuAll,
        'tong_tien_cong': tongTienCongAll,
        'tong_tien_linh_kien': tongTienLinhKienAll,
        'tong_vat': tongVatAll
    }
    dt_rows = [nhomDoanhThu[k] for k in sorted(nhomDoanhThu.keys())]

    # Danh sách phiếu sửa chữa đã thanh toán áp dụng phân trang (đồng bộ với thống kê tỷ lệ loại xe)
    psc_query = (
        db.session.query(HoaDonThanhToan, PhieuSuaChua, Xe, NguoiDung)
        .join(PhieuSuaChua, HoaDonThanhToan.phieuSuaChua_id == PhieuSuaChua.id)
        .join(PhieuTiepNhan, PhieuSuaChua.phieuTiepNhan_id == PhieuTiepNhan.id)
        .join(Xe, PhieuTiepNhan.xe_id == Xe.id)
        .join(NguoiDung, Xe.khachHang_id == NguoiDung.id)
    )
    if start:
        psc_query = psc_query.filter(HoaDonThanhToan.ngayThanhToan >= start)
    if end:
        psc_query = psc_query.filter(HoaDonThanhToan.ngayThanhToan < end)

    tong_so_phieu = psc_query.count()
    so_dong_moi_trang = app.config.get('PAGE_SIZE', 6)
    tong_trang = math.ceil(tong_so_phieu / so_dong_moi_trang) if tong_so_phieu > 0 else 1
    trang_hien_tai = min(max(1, int(trang or 1)), tong_trang)

    ket_qua_psc = (
        psc_query.order_by(HoaDonThanhToan.ngayThanhToan.desc(), HoaDonThanhToan.id.desc())
        .offset((trang_hien_tai - 1) * so_dong_moi_trang)
        .limit(so_dong_moi_trang)
        .all()
    )

    ds_phieu_sua_chua = [
        {
            'ma_psc': f"PSC{psc.id}",
            'ma_hd': f"HD{hd.id}",
            'ngay_thanh_toan': hd.ngayThanhToan.strftime('%d/%m/%Y %H:%M') if hd.ngayThanhToan else '',
            'bien_so': xe.bienSo,
            'khach_hang': kh.hoTenND,
            'phuong_thuc': hd.phuongThucThanhToan,
            'tong_tien': float(hd.tongTien or 0),
            'trang_thai': psc.trangThai
        }
        for hd, psc, xe, kh in ket_qua_psc
    ]

    phan_trang = {
        'page': trang_hien_tai,
        'page_size': so_dong_moi_trang,
        'total_items': tong_so_phieu,
        'total_pages': tong_trang
    }
    return dt_tong, dt_rows, ds_phieu_sua_chua, phan_trang

def get_thong_ke_khach_hang(nguoi_dung_id):
    if not nguoi_dung_id:
        return {
            'so_lan_sua_thanh_cong': 0,
            'so_lan_da_thanh_toan': 0,
            'so_lan_da_sua_xong_cho_tt': 0,
            'so_xe_dang_so_huu': 0,
        }

    kh_id = int(nguoi_dung_id)

    ds_psc = (
        db.session.query(PhieuSuaChua, HoaDonThanhToan.id.label('hd_id'))
        .join(PhieuTiepNhan, PhieuSuaChua.phieuTiepNhan_id == PhieuTiepNhan.id)
        .join(Xe, PhieuTiepNhan.xe_id == Xe.id)
        .outerjoin(HoaDonThanhToan, HoaDonThanhToan.phieuSuaChua_id == PhieuSuaChua.id)
        .filter(
            Xe.khachHang_id == kh_id,
            PhieuTiepNhan.trangThai != TrangThaiPhieuTiepNhan.DA_HUY.value,
            PhieuSuaChua.trangThai != TrangThaiPhieuSuaChua.DA_HUY.value,
        ).all()
    )

    so_da_thanh_toan = 0
    so_da_sua_xong_cho_tt = 0

    for psc, hd_id in ds_psc:
        if hd_id is not None or psc.trangThai == TrangThaiPhieuSuaChua.DA_THANH_TOAN.value:
            so_da_thanh_toan += 1
        elif psc.trangThai == TrangThaiPhieuSuaChua.DA_SUA_XONG.value:
            so_da_sua_xong_cho_tt += 1

    so_xe = Xe.query.filter(Xe.khachHang_id == kh_id).count()

    return {
        'so_lan_sua_thanh_cong': so_da_thanh_toan + so_da_sua_xong_cho_tt,
        'so_lan_da_thanh_toan': so_da_thanh_toan,
        'so_lan_da_sua_xong_cho_tt': so_da_sua_xong_cho_tt,
        'so_xe_dang_so_huu': so_xe,
    }