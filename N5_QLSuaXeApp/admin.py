from flask_admin.contrib.sqla import ModelView
from wtforms.fields.numeric import FloatField
from flask_admin import BaseView, expose
from flask import redirect

from sqlalchemy import func

from N5_QLSuaXeApp import app, db

from flask_admin import Admin, AdminIndexView

from N5_QLSuaXeApp.model import HangMuc, LinhKien, TaiKhoanRole

from flask_login import current_user, logout_user

#Set css cho trang Home của admin
class MyAdminIndexView(AdminIndexView):
    extra_css = ['/static/css/admin_view.css']

class BaseAdminView(ModelView):
    extra_css = ['/static/css/admin_view.css']
    # edit mà không chuyển trang
    edit_modal = True

    # Chặn quyền: Chỉ tài khoản đã đăng nhập với role ADMIN mới thấy các tab quản lý
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == TaiKhoanRole.ADMIN

class AuthenticatedBaseView(BaseView):
    extra_css = ['/static/css/admin_view.css']

    def is_accessible(self) -> bool:
        return current_user.is_authenticated and current_user.role == TaiKhoanRole.ADMIN

admin = Admin(app=app, name="TrungTamSuaXeChenHao-Admin", index_view=MyAdminIndexView())

class HangMuc_View(BaseAdminView):
    column_list = ['id', 'tenHM', 'tienCong', 'trangThai']
    # Mặc định cột khóa chính không cho sort nên phải khai báo đc sort
    column_sortable_list = ['id', 'tenHM', 'tienCong', 'trangThai']
    column_searchable_list = ['tenHM']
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

class StatsView(AuthenticatedBaseView):
    #Tạo một trang thống kê độc lập
    @expose('/')
    def index(self):
        return self.render('admin/stats.html')

class LogoutView(AuthenticatedBaseView):
    @expose('/')
    def index(self):
        logout_user()
        return redirect('/admin')

# Truyền session để quản trị
admin.add_view(HangMuc_View(HangMuc, db.session, name="Hạng mục"))
admin.add_view(LinhKien_View(LinhKien, db.session, name="Linh kiện"))
admin.add_view(StatsView(name="Thông kê báo cáo"))
admin.add_view(LogoutView(name="Đăng xuất"))