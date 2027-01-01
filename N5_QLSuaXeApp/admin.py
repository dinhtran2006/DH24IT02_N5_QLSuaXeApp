from wtforms import StringField, ValidationError
from wtforms.validators import DataRequired
from flask_admin.contrib.sqla import ModelView
from wtforms.fields.numeric import FloatField
from flask_admin import BaseView, expose
from flask import redirect, request
from flask_admin.contrib.sqla.filters import BaseSQLAFilter

from N5_QLSuaXeApp import app, db, dao

from flask_admin import Admin, AdminIndexView

from N5_QLSuaXeApp.model import HangMuc, LinhKien, TaiKhoanRole, TaiKhoan, NguoiDung, TrangThaiTaiKhoan, QuyDinh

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
    form_columns = ['tenHM', 'tienCong', 'trangThai']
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
        'tienCong': 'Tiền công (VND)',
        'trangThai': 'Trạng thái'
    }

    # Giống như ComboBox: Trái giá trị lưu vào db, phải giá trị cho Admin thấy và sd
    form_choices = {
        'trangThai': [
            ('Đang kinh doanh', 'Đang kinh doanh'),
            ('Ngừng kinh doanh', 'Ngừng kinh doanh')
        ]
    }

    def create_form(self, obj=None):
        form = super().create_form(obj)
        if hasattr(form, 'trangThai'):
            del form.trangThai
        return form

    def on_model_change(self, form, model, is_created):
        tenHM = form.tenHM.data
        if tenHM is None or not tenHM.strip():
            raise ValidationError('Vui lòng nhập tên hạng mục!')

        tienCong = form.tienCong.data
        if tienCong is None or tienCong < 0:
            raise ValidationError('Giá trị cho tiền công không hợp lệ!')

        if is_created:
            model.trangThai = 'Đang kinh doanh'


class LinhKienView(BaseAdminView):
    column_list = ['id', 'tenLK', 'giaNiemYet', 'soLuongTonKho', 'trangThai']
    form_columns = ['tenLK', 'giaNiemYet', 'soLuongTonKho', 'trangThai']
    column_sortable_list = ['id', 'tenLK', 'giaNiemYet', 'soLuongTonKho', 'trangThai']
    column_searchable_list = ['tenLK']
    column_filters = ['tenLK', 'giaNiemYet']
    can_delete = False

    form_overrides = {
        'giaNiemYet': FloatField
    }

    column_labels = {
        'id': 'Mã linh kiện',
        'tenLK': 'Tên linh kiện',
        'giaNiemYet': 'Giá niêm yết (VND)',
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

    def create_form(self, obj=None):
        form = super().create_form(obj)
        if hasattr(form, 'trangThai'):
            del form.trangThai
        return form

    # Xử lý trạng thái hợp lý khi thêm linh kiện
    def on_model_change(self, form, model, is_created):
        tenLK = form.tenLK.data
        if tenLK is None or not tenLK.strip():
            raise ValidationError('Vui lòng nhập tên linh kiện!')

        giaNiemYet = form.giaNiemYet.data
        if giaNiemYet is None or giaNiemYet < 0:
            raise ValidationError('Giá trị cho đơn giá không hợp lệ!')

        #Xử lý nếu nhập số lượng nhỏ hơn 0
        soLuongLK = model.soLuongTonKho
        if is_created:
            if soLuongLK is None or soLuongLK <= 0:
                raise ValidationError('Số lượng linh kiện khi tạo mới phải lớn hơn 0!')
            model.trangThai = 'Đang kinh doanh'
        else:
            if soLuongLK is None or soLuongLK < 0:
                raise ValidationError('Số lượng linh kiện không hợp lệ!')
            if (model.trangThai or '').strip().lower() != 'ngừng kinh doanh':
                model.trangThai = 'Hết hàng' if soLuongLK == 0 else 'Đang kinh doanh'

class QuyDinhView(BaseAdminView):
    column_list = ['thueVAT', 'soXeToiDa', 'ngayThayDoi', 'quanLy.taiKhoan.username']

    can_delete = False
    can_create = False

    #Không cho sort theo cột vì chỉ có 1 bộ quy định thôi
    column_sortable_list = ()

    column_labels = {
        'thueVAT': 'Thuế VAT',
        'soXeToiDa': 'Số xe tối đa',
        'ngayThayDoi': 'Ngày thay đổi',
        'quanLy.taiKhoan.username': 'Quản lý thay đổi'
    }

    #Truyền lambda: view, context, model, p (Đối tượng view, ngữ cảnh (ở đây không sdung), bản ghi QuyDinh, Tên cột đang được định dạng)
    #Dùng chỉ để format thêm dấu @ vô trước username của quản lý
    column_formatters = {
        'quanLy.taiKhoan.username': lambda v, c, m, p: f"@{m.quanLy.taiKhoan.username}" if (
                    m.quanLy and m.quanLy.taiKhoan) else ''
    }

    form_overrides = {
        'thueVAT': FloatField
    }

    # Ẩn luôn 2 phần edit này khỏi form Edit
    form_excluded_columns = ['quanLy', 'ngayThayDoi']

    def on_model_change(self, form, model, is_created):
        #Kiểm tra số âm và không hợp lệ
        soXeToiDa = form.soXeToiDa.data
        thueVAT = form.thueVAT.data

        if thueVAT is None or thueVAT < 0 or thueVAT > 1:
            raise ValidationError('Thuế VAT không hợp lệ! Vui lòng kiểm tra lại! (Thuế VAT phải lớn hơn 0 và nhỏ hơn hoặc bằng 1)')
        if soXeToiDa is None or soXeToiDa <= 0:
            raise ValidationError('Số xe tối đa không hợp lệ! Vui lòng kiểm tra lại!')


        # Tự động gán Quản lý đã thay đổi
        model.quanLy_id = current_user.nguoiDung_id

        return super().on_model_change(form, model, is_created)


class StatsView(AuthenticatedBaseView):
    extra_css = AuthenticatedBaseView.extra_css + ['/static/css/admin_stats_view.css']

    #Tạo một trang thống kê độc lập
    @expose('/')
    def index(self):
        loai = request.args.get('loai') or 'doanh-thu'
        page = request.args.get('page', 1, type=int)
        tu_ngay = (request.args.get('tu_ngay') or '').strip()
        den_ngay = (request.args.get('den_ngay') or '').strip()
        loai_xe = (request.args.get('loai_xe') or '').strip()
        context = {}

        if loai == 'doanh-thu':
            ky = request.args.get('ky') or 'thang'
            dt_tong, dt_rows, ds_phieu_sua_chua, phan_trang = dao.stats_doanh_thu(
                tu_ngay, den_ngay, ky=ky, trang=page
            )
            context = {
                'dt_tong': dt_tong,
                'dt_rows': dt_rows,
                'ds_phieu_sua_chua': ds_phieu_sua_chua,
                'phan_trang': phan_trang
            }
        elif loai == 'tiep-nhan':
            tn_tong, ds_phieu_tiep_nhan, phan_trang = dao.stats_ty_le_loai_xe(tu_ngay, den_ngay, trang=page)
            context = {
                'tn_tong': tn_tong,
                'ds_phieu_tiep_nhan': ds_phieu_tiep_nhan,
                'phan_trang': phan_trang
            }
        else:
            loi_rows, loi_ds_trang, phan_trang = dao.stats_loi_thuong_gap(tu_ngay, den_ngay, loai_xe=loai_xe, trang=page)
            context = {
                'loi_rows': loi_rows,
                'loi_ds_trang': loi_ds_trang,
                'phan_trang': phan_trang
            }

        return self.render('admin/stats.html', **context)

class LogoutView(AuthenticatedBaseView):
    @expose('/')
    def index(self):
        logout_user()
        return redirect('/admin')

#Cấp tài khoản cho nhân viên ở đây
class TaiKhoanView(BaseAdminView):
    column_list = ['id', 'nguoiDung.hoTenND', 'nguoiDung.soDT', 'username', 'role', 'trangThai']
    column_searchable_list = ['username']
    can_delete = False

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
        hoTenND = (form.hoTenND.data or '').strip()
        soDT = (form.soDT.data or '').strip()

        if not hoTenND:
            raise ValidationError('Vui lòng nhập họ và tên!')

        if not dao.is_valid_so_dt(soDT):
            raise ValidationError(
                'Số điện thoại không hợp lệ! Vui lòng nhập số điện thoại là chữ số và gồm đúng 10 số (bắt đầu bằng số 0)!'
            )

        # Thêm no_autoflush để tránh SQLAlchemy tự INSERT TaiKhoan khi chưa có nguoiDung_id
        with db.session.no_autoflush:
            # Tìm theo SĐT trên toàn bộ bảng nguoi_dung (không lọc riêng 'Khách hàng')
            query = NguoiDung.query.filter(NguoiDung.soDT == soDT)
            if not is_created and model.nguoiDung:
                # Nếu đang Edit thì loại trừ chính bản thân người dùng hiện tại ra
                query = query.filter(NguoiDung.id != model.nguoiDung.id)

            nd_hien_tai = query.first()

            if is_created:
                if nd_hien_tai:
                    # 1. Không phải nhân viên (Khách hàng, Admin, ...) -> không cấp
                    if nd_hien_tai.loaiND != 'Nhân viên':
                        raise ValidationError(
                            f"Số điện thoại này đang thuộc {nd_hien_tai.loaiND} '{nd_hien_tai.hoTenND}', không thể cấp tài khoản nhân viên!"
                        )
                    # 2. Là nhân viên nhưng đã có tài khoản -> không cấp trùng
                    if nd_hien_tai.taiKhoan is not None:
                        raise ValidationError(
                            f"Nhân viên '{nd_hien_tai.hoTenND}' đã được cấp tài khoản (@{nd_hien_tai.taiKhoan.username}) trong hệ thống!"
                        )
                    # 3. Là nhân viên và chưa có tài khoản -> gắn trực tiếp vào bản ghi cũ (không tạo NguoiDung mới)
                    model.nguoiDung = nd_hien_tai
                else:
                    # SĐT chưa có trong hệ thống -> tạo mới NguoiDung nhân viên rồi cấp tài khoản
                    nd = NguoiDung(hoTenND=hoTenND, soDT=soDT, loaiND='Nhân viên')
                    db.session.add(nd)
                    model.nguoiDung = nd
            else:
                # Khi đang Sửa: chặn trùng SĐT với bất kỳ người dùng nào khác
                if nd_hien_tai:
                    raise ValidationError('Số điện thoại này đã thuộc về một người dùng khác trong hệ thống!')
                if model.nguoiDung:
                    model.nguoiDung.hoTenND = hoTenND
                    model.nguoiDung.soDT = soDT

        if is_created:
            username = form.username.data
            if username is None or not username.strip():
                raise ValidationError('Vui lòng nhập username!')
            username = username.strip()
            if not dao.is_valid_username(username):
                raise ValidationError('Username không được chứa khoảng trắng!')
            model.username = username

        password = form.password.data
        if password is None or not password.strip():
            raise ValidationError('Vui lòng nhập password!')


        raw_pwd = password.strip()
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
admin.add_view(QuyDinhView(QuyDinh, db.session, name="Quy định"))
admin.add_view(StatsView(name="Thông kê báo cáo"))
admin.add_view(LogoutView(name="Đăng xuất"))