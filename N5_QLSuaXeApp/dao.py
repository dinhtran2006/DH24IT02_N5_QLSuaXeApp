from N5_QLSuaXeApp.model import HangMuc, LinhKien, TaiKhoan, NguoiDung

from N5_QLSuaXeApp import db

from sqlalchemy import func

import hashlib, cloudinary.uploader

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