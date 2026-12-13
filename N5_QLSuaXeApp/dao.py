from N5_QLSuaXeApp.model import HangMuc, LinhKien

from sqlalchemy import func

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