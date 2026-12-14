from N5_QLSuaXeApp.model import HangMuc, LinhKien, TaiKhoan

from sqlalchemy import func

import hashlib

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