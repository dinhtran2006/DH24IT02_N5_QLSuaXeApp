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


def normalize_bien_so(bien_so):
    if not bien_so:
        return ''
    s = bien_so.strip().upper()
    s = re.sub(r'\s*-\s*', '-', s)
    s = re.sub(r'\s*\.\s*', '.', s)
    s = re.sub(r'\s+', ' ', s)
    return s


def clean_bien_so_key(bien_so):
    if not bien_so:
        return ''
    return re.sub(r'[\s\-\.]', '', bien_so.strip().upper())


def is_valid_bien_so(bien_so):
    norm = normalize_bien_so(bien_so)
    return bool(norm and BIEN_SO_REGEX.match(norm))


def is_valid_so_dt(so_dt):
    if not so_dt:
        return False
    s = so_dt.strip()
    return s.isdigit() and len(s) == 10 and s.startswith('0')


def get_quy_dinh_hien_hanh():
    return QuyDinh.query.order_by(QuyDinh.id.desc()).first()


def get_so_xe_toi_da():
    qd = get_quy_dinh_hien_hanh()
    return qd.soXeToiDa if qd else 30


def _get_today_range():
    start = datetime.combine(date.today(), datetime.min.time())
    end = start + timedelta(days=1)
    return start, end


def count_xe_tiep_nhan_hom_nay():
    #đếm số phiếu tiếp nhận trong ngày hiện tại có trạng thái khác đã hủy
    start, end = _get_today_range()
    return PhieuTiepNhan.query.filter(
        PhieuTiepNhan.ngayNhan >= start,
        PhieuTiepNhan.ngayNhan < end,
        PhieuTiepNhan.trangThai != TrangThaiPhieuTiepNhan.DA_HUY.value
    ).count()


def kiem_tra_so_xe_toi_da():
    #kiểm tra số xe tiếp nhận hợp lệ trong ngày
    so_xe_hom_nay = count_xe_tiep_nhan_hom_nay()
    qd = get_quy_dinh_hien_hanh()
    if qd:
        return qd.kiemTraHopLe(so_xe_hom_nay)
    return so_xe_hom_nay < 30


def get_thong_ke_tiep_nhan_hom_nay():
    start, end = _get_today_range()
    so_xe_toi_da = get_so_xe_toi_da()

    rows = db.session.query(
        PhieuTiepNhan.trangThai,
        func.count(PhieuTiepNhan.id)
    ).filter(
        PhieuTiepNhan.ngayNhan >= start,
        PhieuTiepNhan.ngayNhan < end
    ).group_by(PhieuTiepNhan.trangThai).all()

    counts = {trang_thai: cnt for trang_thai, cnt in rows}
    so_phieu_cho = counts.get(TrangThaiPhieuTiepNhan.PHIEU_CHO.value, 0)
    so_dang_xu_ly = counts.get(TrangThaiPhieuTiepNhan.DANG_XU_LY.value, 0)
    so_hoan_thanh = counts.get(TrangThaiPhieuTiepNhan.HOAN_THANH.value, 0)
    so_da_huy = counts.get(TrangThaiPhieuTiepNhan.DA_HUY.value, 0)
    so_xe_hop_le = so_phieu_cho + so_dang_xu_ly + so_hoan_thanh

    return {
        'so_xe_hop_le': so_xe_hop_le,
        'so_xe_toi_da': so_xe_toi_da,
        'con_lai': max(0, so_xe_toi_da - so_xe_hop_le),
        'da_dat_toi_da': so_xe_hop_le >= so_xe_toi_da,
        'so_phieu_cho': so_phieu_cho,
        'so_dang_xu_ly': so_dang_xu_ly,
        'so_hoan_thanh': so_hoan_thanh,
        'so_da_huy': so_da_huy
    }


def get_xe_by_bien_so(bien_so):
    clean_key = clean_bien_so_key(bien_so)
    if not clean_key:
        return None
    db_clean = func.replace(
        func.replace(
            func.replace(func.upper(Xe.bienSo), '-', ''),
            '.', ''
        ),
        ' ', ''
    )
    return Xe.query.filter(db_clean == clean_key).first()


def get_phieu_dang_xu_ly_cua_xe(xe_id):
    #Kiểm tra xe có đang gắn với phiếu ở trạng thái Phiếu chờ hoặc Đang xử lý không (B4.3)
    return PhieuTiepNhan.query.filter(
        PhieuTiepNhan.xe_id == xe_id,
        PhieuTiepNhan.trangThai.in_([
            TrangThaiPhieuTiepNhan.PHIEU_CHO.value,
            TrangThaiPhieuTiepNhan.DANG_XU_LY.value
        ])
    ).order_by(PhieuTiepNhan.id.desc()).first()


def get_nguoi_dung_by_so_dt(so_dt):
    if not so_dt:
        return None
    return NguoiDung.query.filter(NguoiDung.soDT == so_dt.strip()).first()


def lap_phieu_tiep_nhan(ho_ten_kh, so_dt, bien_so, loai_xe, loi_mo_ta, nhan_vien_id, hanh_dong_sdt=None):
    #Lưu thông tin khách hàng, xe (nếu chưa có) và tạo phiếu tiếp nhận ở trạng thái Phiếu chờ (B6)
    ho_ten_kh = ho_ten_kh.strip()
    so_dt = so_dt.strip()
    bien_so = normalize_bien_so(bien_so)
    loai_xe = loai_xe.strip()
    loi_mo_ta = loi_mo_ta.strip()

    xe = get_xe_by_bien_so(bien_so)

    if xe:
        # Đảm bảo xe không đang trong quá trình sửa chữa (B4.3)
        if get_phieu_dang_xu_ly_cua_xe(xe.id):
            raise ValueError('Xe đang trong quá trình sửa chữa, không thể tạo phiếu mới!')

        # Xử lý khi SĐT nhập vào khác với SĐT chủ xe cũ đang lưu trong CSDL
        if xe.khachHang and xe.khachHang.soDT != so_dt:
            if hanh_dong_sdt == 'cap_nhat_sdt' and xe.khachHang.taiKhoan is None:
                # Khách vãng lai chưa có tài khoản: cập nhật SĐT mới trực tiếp trên bản ghi khách hàng cũ
                if check_existing_soDT(so_dt, exclude_id=xe.khachHang.id):
                    raise ValueError('Số điện thoại mới đã tồn tại trong hệ thống, không thể cập nhật trùng!')
                xe.khachHang.soDT = so_dt
                xe.khachHang.hoTenND = ho_ten_kh
            elif hanh_dong_sdt == 'doi_chu_xe':
                # Xe đã sang tên chủ mới: giữ nguyên chủ cũ, liên kết xe sang chủ mới
                kh_theo_sdt = get_nguoi_dung_by_so_dt(so_dt)
                if kh_theo_sdt:
                    xe.khachHang = kh_theo_sdt
                else:
                    kh_moi = NguoiDung(hoTenND=ho_ten_kh, soDT=so_dt, loaiND='Khách hàng')
                    db.session.add(kh_moi)
                    xe.khachHang = kh_moi
            else:
                raise ValueError('Vui lòng xác nhận phương án xử lý khi thay đổi số điện thoại của xe đã có lịch sử!')

        xe.loaiXe = loai_xe
    else:
        # Xe mới: tìm khách hàng theo SĐT hoặc tạo mới
        khach_hang = get_nguoi_dung_by_so_dt(so_dt)
        if not khach_hang:
            khach_hang = NguoiDung(hoTenND=ho_ten_kh, soDT=so_dt, loaiND='Khách hàng')
            db.session.add(khach_hang)

        xe = Xe(bienSo=bien_so, loaiXe=loai_xe, khachHang=khach_hang)
        db.session.add(xe)

    ptn = PhieuTiepNhan(
        ngayNhan=datetime.now(),
        loiMoTa=loi_mo_ta,
        trangThai=TrangThaiPhieuTiepNhan.PHIEU_CHO.value,
        xe=xe,
        nhanVienTiepNhan_id=nhan_vien_id
    )
    db.session.add(ptn)
    db.session.commit()
    return ptn


def tra_cuu_phieu_tiep_nhan(kw=None, trang_thai=None, ngay=None, page=1):
    #Tra cứu và phân trang danh sách phiếu tiếp nhận
    query = PhieuTiepNhan.query.join(Xe, PhieuTiepNhan.xe_id == Xe.id).join(
        NguoiDung, Xe.khachHang_id == NguoiDung.id
    )

    if kw and kw.strip():
        kw_str = kw.strip()
        clean_kw = clean_bien_so_key(kw_str)
        db_clean_bs = func.replace(
            func.replace(
                func.replace(func.upper(Xe.bienSo), '-', ''),
                '.', ''
            ),
            ' ', ''
        )
        conditions = [
            Xe.bienSo.contains(kw_str),
            NguoiDung.hoTenND.contains(kw_str),
            NguoiDung.soDT.contains(kw_str)
        ]
        if clean_kw:
            conditions.append(db_clean_bs.contains(clean_kw))
        query = query.filter(or_(*conditions))

    if trang_thai and trang_thai.strip():
        query = query.filter(PhieuTiepNhan.trangThai == trang_thai.strip())

    if ngay and ngay.strip():
        try:
            d = datetime.strptime(ngay.strip(), '%Y-%m-%d').date()
            start = datetime.combine(d, datetime.min.time())
            end = start + timedelta(days=1)
            query = query.filter(PhieuTiepNhan.ngayNhan >= start, PhieuTiepNhan.ngayNhan < end)
        except ValueError:
            pass

    total = query.count()
    page_size = app.config.get('PAGE_SIZE', 6)
    page = max(1, int(page or 1))
    items = query.order_by(PhieuTiepNhan.id.desc()).offset((page - 1) * page_size).limit(page_size).all()

    return items, total


def huy_phieu_tiep_nhan(ma_ptn):
    #Hủy phiếu tiếp nhận nếu đang ở trạng thái Phiếu chờ
    ptn = PhieuTiepNhan.query.get(int(ma_ptn))
    if not ptn:
        return False, 'Không tìm thấy phiếu tiếp nhận!'

    if ptn.trangThai != TrangThaiPhieuTiepNhan.PHIEU_CHO.value:
        return False, 'Chỉ có thể hủy phiếu tiếp nhận đang ở trạng thái Phiếu chờ!'

    ptn.capNhatTrangThai(TrangThaiPhieuTiepNhan.DA_HUY.value)
    db.session.commit()
    return True, f'Đã hủy phiếu tiếp nhận #{ptn.id} (biển số {ptn.xe.bienSo}) thành công!'