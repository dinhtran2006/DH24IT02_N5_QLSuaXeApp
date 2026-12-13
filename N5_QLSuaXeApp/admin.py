from flask_admin.contrib.sqla import ModelView
from wtforms.fields.numeric import FloatField

from sqlalchemy import func

from N5_QLSuaXeApp import app, db

from flask_admin import Admin, AdminIndexView

from N5_QLSuaXeApp.model import HangMuc, LinhKien

class MyAdminIndexView(AdminIndexView):
    extra_css = ['/static/css/admin_view.css']

class BaseAdminView(ModelView):
    extra_css = ['/static/css/admin_view.css']
    edit_modal = True

admin = Admin(app=app, name="TrungTamSuaXeChenHao-Admin", index_view=MyAdminIndexView())

class HangMuc_View(BaseAdminView):
    column_list = ['id', 'tenHM', 'tienCong', 'trangThai']
    # Mặc định cột khóa chính không cho sort nên phải khai báo đc sort
    column_sortable_list = ['id', 'tenHM', 'tienCong', 'trangThai']
    column_searchable_list = ['tenHM']
    # edit mà không chuyển trang
    column_filters = ['tenHM', 'tienCong']
    extra_css = ['/static/css/admin_view.css']

    form_overrides = {
        'tienCong': FloatField
    }

    column_labels = {
        'id': 'Mã hạng mục',
        'tenHM': 'Tên hạng mục',
        'tienCong': 'Tiền công (VNĐ)',
        'trangThai': 'Trạng thái'
    }

    # Giống như ComboBox: Trái giá trị lưu vào db, phải giá trị cho Admin thấy và sd
    form_choices = {
        'trangThai': [
            ('Đang kinh doanh', 'Đang kinh doanh'),
            ('Ngừng kinh doanh', 'Ngừng kinh doanh')
        ]
    }

class LinhKien_View(BaseAdminView):
    column_list = ['id', 'tenLK', 'giaNiemYet', 'soLuongTonKho', 'trangThai']
    column_sortable_list = ['id', 'tenLK', 'giaNiemYet', 'soLuongTonKho', 'trangThai']
    column_searchable_list = ['tenLK']
    column_filters = ['tenLK', 'giaNiemYet']

    form_overrides = {
        'giaNiemYet': FloatField
    }

    column_labels = {
        'id': 'Mã linh kiện',
        'tenLK': 'Tên linh kiện',
        'giaNiemYet': 'Giá niêm yết (VNĐ)',
        'soLuongTonKho': 'Số lượng tồn kho',
        'trangThai': 'Trạng thái'
    }

    form_choices = {
        'trangThai': [
            ('Đang kinh doanh', 'Đang kinh doanh'),
            ('Hết hàng', 'Hết hàng'),
            ('Ngừng kinh doanh', 'Ngừng kinh doanh')
        ]
    }

    # Xử lý trạng thái hợp lý khi thêm linh kiện
    def on_model_change(self, form, model, is_created):
        qty = model.soLuongTonKho or 0

        if func.lower(model.trangThai) != "ngừng kinh doanh":
            model.trangThai = "Hết hàng" if qty == 0 else "Đang kinh doanh"

# Truyền session để quản trị
admin.add_view(HangMuc_View(HangMuc, db.session, name="Hạng mục"))
admin.add_view(LinhKien_View(LinhKien, db.session, name="Linh kiện"))