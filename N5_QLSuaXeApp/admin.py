from wtforms import StringField, ValidationError
from wtforms.validators import DataRequired
from flask_admin.contrib.sqla import ModelView
from wtforms.fields.numeric import FloatField
from flask_admin import BaseView, expose
from flask import redirect, request
from flask_admin.contrib.sqla.filters import BaseSQLAFilter

from N5_QLSuaXeApp import app, db

from flask_admin import Admin, AdminIndexView

from N5_QLSuaXeApp.model import HangMuc, LinhKien, TaiKhoanRole, TaiKhoan, NguoiDung, TrangThaiTaiKhoan

from flask_login import current_user, logout_user

import hashlib

#Set css cho trang Home của admin
class MyAdminIndexView(AdminIndexView):
    extra_css = ['/static/css/admin_view.css']

#XÂY DỰNG PHÉP LỌC CHO QUẢN LÝ TÀI KHOẢN VÌ CÓ ENUM
class FilterRole(BaseSQLAFilter):
    #Khi nhấn apply sẽ so sánh bằng với giá trị value của Enum
    def apply(self, query, value, alias=None):
        #TaiKhoanRole[value] đang so sánh role trong bộ enum TaiKhoanRole
        return query.filter(TaiKhoan.role == TaiKhoanRole[value])

    #Danh sách chỉ còn operation là bằng (phép so sánh chỉ còn bằng)
    def operation(self):
        return 'bằng'

    #Chỉ lọc 4 vai trò trừ admin
    def get_options(self, view):
        return [
            (TaiKhoanRole.RECEPTIONIST.name, 'Nhân viên tiếp nhận'),
            (TaiKhoanRole.TECHNICIAN.name, 'Kỹ thuật viên'),
            (TaiKhoanRole.CASHIER.name, 'Thu ngân'),
            (TaiKhoanRole.CUSTOMER.name, 'Khách hàng')
        ]

class FilterTrangThai(BaseSQLAFilter):
    def apply(self, query, value, alias=None):
        #Ngoặc tròn (value) vì enum mang giá trị là chuỗi
        return query.filter(TaiKhoan.trangThai == TrangThaiTaiKhoan(value))

    def operation(self):
        return 'bằng'

    def get_options(self, view):
        #t.value trái là giá trị gửi lên thanh url do apply, bên phải là giá trị chuỗi của enum mà ng dùng thấy khi dropdown
        #Duyệt t trong tttk và lấy value của t ra để trả về cho url và thanh option
        return [(t.value, t.value) for t in TrangThaiTaiKhoan]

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

class HangMucView(BaseAdminView):
    column_list = ['id', 'tenHM', 'tienCong', 'trangThai']
    # Mặc định cột khóa chính không cho sort nên phải khai báo đc sort
    column_sortable_list = ['id', 'tenHM', 'tienCong', 'trangThai']
    column_searchable_list = ['tenHM']
    column_filters = ['tenHM', 'tienCong']
    extra_css = ['/static/css/admin_view.css']
    can_delete = False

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

class LinhKienView(BaseAdminView):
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

    can_delete = False

    # Xử lý trạng thái hợp lý khi thêm linh kiện
    def on_model_change(self, form, model, is_created):
        #Tránh để trống ô là None, model.soLuongTonKho chỉ lấy giá trị hợp lệ
        qty = model.soLuongTonKho or 0

        if (model.trangThai or '').lower() != "ngừng kinh doanh":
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

#Cấp tài khoản cho nhân viên ở đây
class TaiKhoanView(BaseAdminView):
    column_list = ['id', 'nguoiDung.hoTenND', 'nguoiDung.soDT', 'username', 'role', 'trangThai']
    column_searchable_list = ['username']

    #Sử dụng filter đã được ghi đè
    column_filters = [
        FilterRole(column=TaiKhoan.role, name='Vai trò'),
        FilterTrangThai(column=TaiKhoan.trangThai, name='Trạng thái')
    ]

    #Dùng cho edit/create
    form_columns = ['hoTenND', 'soDT', 'username', 'password', 'role', 'trangThai']

    # Thêm 2 ô nhập liệu ngoài bảng TaiKhoan (Bảng người dùng add vào)
    form_extra_fields = {
        'hoTenND': StringField('Họ và tên', validators=[DataRequired()]),
        'soDT': StringField('Số điện thoại', validators=[DataRequired()])
    }

    form_choices = {
        'trangThai': [
            ('Hoạt động', 'Hoạt động'),
            ('Ngừng hoạt động', 'Ngừng hoạt động')
        ]
    }

    column_labels = {
        'nguoiDung.hoTenND': 'Họ và tên',
        'nguoiDung.soDT': 'Số điện thoại',
        'username': 'Tên đăng nhập',
        'password': 'Mật khẩu',
        'role': 'Vai trò',
        'trangThai': 'Trạng thái'
    }

    can_delete = False

    # page_size = 2

    #1. Chỉ hiện danh sách tài khoản thuộc 3 vai trò nhân viên (ẩn ADMIN và CUSTOMER)
    def get_query(self):
        #Các super đều là đại diện của ModelView
        #get_query giống db.session.query
        return super().get_query().filter(TaiKhoan.role != TaiKhoanRole.ADMIN)

    #Phân trang (Flask-admin có sẵn) chỉ cần cung cấp số trang thôi. Mặc định phân 20 items một trang
    def get_count_query(self):
        return super().get_count_query().filter(TaiKhoan.role != TaiKhoanRole.ADMIN)

    # 2. Khi TẠO MỚI: Chỉ cho chọn 3 vai trò nhân viên (không có CUSTOMER và ADMIN)
    #obj ở đây là truyền vô form trắng khi admin mở chức năng create
    def create_form(self, obj=None):
        form = super().create_form(obj)
        form.role.choices = [
            (TaiKhoanRole.RECEPTIONIST.name, 'Nhân viên tiếp nhận'),
            (TaiKhoanRole.TECHNICIAN.name, 'Kỹ thuật viên'),
            (TaiKhoanRole.CASHIER.name, 'Thu ngân')
        ]

        # Ẩn ô trạng thái trên form Tạo mới
        #Has attribute là ktr đảm bảo có thuộc tính trạng thái thì mới thực hiện delete
        if hasattr(form, 'trangThai'):
            del form.trangThai

        return form

    # 3. Khi SỬA: Giữ đủ 4 vai trò (gồm cả CUSTOMER) để không làm lệch vai trò của khách hàng khi Admin sửa tên/mật khẩu
    def edit_form(self, obj=None):
        #obj ở đây là Tài khoản (form có sẵn các dữ liệu tài khoản)
        form = super().edit_form(obj)

        #Không cho edit username va role của tkhoan
        if hasattr(form, 'username'):
            del form.username
        if hasattr(form, 'role'):
            del form.role

        # Chỉ đổ dữ liệu cũ vào form khi mở trang (GET), tránh ghi đè dữ liệu mới khi bấm Lưu (POST)
        #Get ở đây là nhấn biểu tượng mở form edit còn "post" ở đây là không cho dl cũ ghi lên dữ liệu mới
        #Gán họ tên và soDT vào form
        if request.method == 'GET' and obj and obj.nguoiDung:
            form.hoTenND.data = obj.nguoiDung.hoTenND
            form.soDT.data = obj.nguoiDung.soDT

        return form

    # 4. Tự động băm mật khẩu trước khi lưu và gán loaiND khi edit/tạo (model ở đây là TaiKhoan)
    def on_model_change(self, form, model, is_created):
        soDT = form.soDT.data.strip()

        # Thêm no_autoflush để tránh SQLAlchemy tự INSERT TaiKhoan khi chưa có nguoiDung_id
        with db.session.no_autoflush:
            # Kiểm tra xem SĐT đã tồn tại ở người dùng khác chưa
            query = NguoiDung.query.filter(NguoiDung.soDT == soDT)
            if not is_created and model.nguoiDung:
                # Nếu đang Edit thì loại trừ chính bản thân người dùng hiện tại ra
                query = query.filter(NguoiDung.id != model.nguoiDung.id)
            if query.first():
                raise ValidationError('Số điện thoại này đã tồn tại trong hệ thống!')

        #Tạo tài khoản mới
        if is_created:
            nd = NguoiDung(hoTenND=form.hoTenND.data.strip(), soDT=form.soDT.data.strip(), loaiND='Nhân viên')
            db.session.add(nd)
            model.nguoiDung = nd

        #Edit dữ liệu mới
        elif model.nguoiDung:
            model.nguoiDung.hoTenND = form.hoTenND.data.strip()
            model.nguoiDung.soDT = form.soDT.data.strip()

        #Băm mật khẩu
        if form.password.data:
            raw_pwd = form.password.data.strip()
            #!= 32 tránh bấm lưu mật khẩu cũ
            if is_created or len(raw_pwd) != 32:
                model.password = hashlib.md5(raw_pwd.encode('utf-8')).hexdigest()

        #Supder ở đây để kéo theo lớp cha (TaiKhoanView -> BaseAdminView -> ModelView)
        #Dùng cho sau này có mở rộng lớp cha thì ở đây vẫn kéo theo được
        return super().on_model_change(form, model, is_created)


# Truyền session để quản trị
admin.add_view(TaiKhoanView(TaiKhoan, db.session, name='Quản lý tài khoản'))
admin.add_view(HangMucView(HangMuc, db.session, name="Hạng mục"))
admin.add_view(LinhKienView(LinhKien, db.session, name="Linh kiện"))
admin.add_view(StatsView(name="Thông kê báo cáo"))
admin.add_view(LogoutView(name="Đăng xuất"))