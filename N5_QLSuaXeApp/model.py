from sqlalchemy import Column, Integer, String, Float, ForeignKey, Enum, DateTime
from sqlalchemy.orm import relationship
from N5_QLSuaXeApp import db, app
from enum import Enum as PyEnum
from flask_login import UserMixin
from datetime import datetime

class BaseModel(db.Model):
    __abstract__ = True

    id = Column(Integer, primary_key=True, autoincrement=True)

#Cơ chế phân quyền thông qua Enum
class TaiKhoanRole(PyEnum):
    ADMIN = 1
    RECEPTIONIST = 2
    TECHNICIAN = 3
    CASHIER = 4
    CUSTOMER = 5

class TrangThaiTaiKhoan(PyEnum):
    ACTIVE = 'Hoạt động'
    INACTIVE = 'Ngừng hoạt động'

class TrangThaiPhieuTiepNhan(str, PyEnum):
    PHIEU_CHO = 'Phiếu chờ'
    DANG_XU_LY = 'Đang xử lý'
    HOAN_THANH = 'Hoàn thành'
    DA_HUY = 'Đã hủy'

class TrangThaiPhieuSuaChua(str, PyEnum):
    DANG_KIEM_TRA = 'Đang kiểm tra'
    DANG_SUA_CHUA = 'Đang sửa chữa'
    DA_SUA_XONG = 'Đã sửa xong'
    DA_THANH_TOAN = 'Đã thanh toán'
    DA_HUY = 'Đã hủy'

class VaiTroPhanCong(str, PyEnum):
    KTV_CHINH = 'KTV chính'
    KTV_PHU = 'KTV phụ'

class PhuongThucThanhToan(str, PyEnum):
    TIEN_MAT = 'Tiền mặt'
    CHUYEN_KHOAN = 'Chuyển khoản'
    MOMO = 'MoMo'
    VNPAY = 'VNPay'

class NguoiDung(BaseModel):
    hoTenND = Column(String(100), nullable=False)
    soDT = Column(String(15), nullable=False, unique=True)
    loaiND = Column(String(50), nullable=False, default='Khách hàng')

    # uselist=False giúp truy xuất nd.taiKhoan ra 1 object thay vì list
    #QH: 1-1
    taiKhoan = relationship('TaiKhoan', backref='nguoiDung', lazy=True, uselist=False)

    #QH: 1-N (Khách hàng sở hữu nhiều xe)
    dsXe = relationship('Xe', backref='khachHang', lazy=True)

    #QH: 1-N (Nhân viên tiếp nhận lập nhiều phiếu tiếp nhận)
    dsPhieuTiepNhan = relationship('PhieuTiepNhan', backref='nhanVienTiepNhan', lazy=True)

    dsPhanCongSuaChua = relationship('PhanCongSuaChua', backref='kyThuatVien', lazy=True)

    #QH: 1-N (Thu ngân lập nhiều hóa đơn thanh toán)
    dsHoaDonThanhToan = relationship('HoaDonThanhToan', backref='thuNgan', lazy=True)

    #Chỉ có 1 bộ quy định
    quyDinh = relationship('QuyDinh', backref='quanLy', lazy=True, uselist=False)

class TaiKhoan(BaseModel, UserMixin):
    username = Column(String(100), nullable=False, unique=True)
    password = Column(String(100), nullable=False)
    role = Column(Enum(TaiKhoanRole), nullable=False, default=TaiKhoanRole.CUSTOMER)
    #Lấy value của Enum
    trangThai = Column(Enum(TrangThaiTaiKhoan, values_callable=lambda obj: [e.value for e in obj]), nullable=False, default=TrangThaiTaiKhoan.ACTIVE)
    avatar = Column(String(255), default="https://res.cloudinary.com/qvvspya8/image/upload/f_auto,q_auto/DefautAvatar")

    nguoiDung_id = Column(Integer, ForeignKey(NguoiDung.id), nullable=False, unique=True)

    #Lấy tên người dùng, làm ngắn gọn khi gọi current_user
    #Property biến hàm name thành biểu thức thường VD: TaiKhoan.name thay vì .name()
    @property
    def name(self):
        return self.nguoiDung.hoTenND if self.nguoiDung else self.username

class Xe(BaseModel):
    #Một xe chỉ có 1 biển số duy nhất
    bienSo = Column(String(30), nullable=False, unique=True)
    loaiXe = Column(String(50), nullable=False)

    khachHang_id = Column(Integer, ForeignKey(NguoiDung.id), nullable=False)

    #QH: 1-N (Một xe có thể có nhiều phiếu tiếp nhận qua các lần sửa)
    dsPhieuTiepNhan = relationship('PhieuTiepNhan', backref='xe', lazy=True)

class PhieuTiepNhan(BaseModel):
    ngayNhan = Column(DateTime, nullable=False, default=datetime.now)
    loiMoTa = Column(String(500), nullable=False)
    trangThai = Column(String(50), nullable=False, default=TrangThaiPhieuTiepNhan.PHIEU_CHO.value)

    xe_id = Column(Integer, ForeignKey(Xe.id), nullable=False)
    nhanVienTiepNhan_id = Column(Integer, ForeignKey(NguoiDung.id), nullable=False)

    phieuSuaChua = relationship('PhieuSuaChua', backref='phieuTiepNhan', lazy=True, uselist=False)

    def capNhatTrangThai(self, trangThaiMoi):
        self.trangThai = trangThaiMoi

class PhieuSuaChua(BaseModel):
    ngaySua = Column(DateTime, nullable=False, default=datetime.now)
    trangThai = Column(String(50), nullable=False, default=TrangThaiPhieuSuaChua.DANG_KIEM_TRA.value)

    phieuTiepNhan_id = Column(Integer, ForeignKey(PhieuTiepNhan.id), nullable=False, unique=True)

    phanCongSuaChua = relationship('PhanCongSuaChua', backref='phieuSuaChua', lazy=True, cascade='all, delete-orphan')
    dsChiTietSuaChua = relationship('ChiTietSuaChua', backref='phieuSuaChua', lazy=True, cascade='all, delete-orphan')
    hoaDonThanhToan = relationship('HoaDonThanhToan', backref='phieuSuaChua', lazy=True, uselist=False)

    def capNhatTrangThai(self, trangThaiMoi):
        self.trangThai = trangThaiMoi

    def tinhTongTienCong(self):
        return sum((ct.donGiaHMThucTe or 0) for ct in self.dsChiTietSuaChua)

    def tinhTongTienLinhKien(self):
        return sum((ct.soLuongLKSuDung or 0) * (ct.donGiaLKThucTe or 0) for ct in self.dsChiTietSuaChua)

    @property
    def ktvChinh(self):
        for pc in self.phanCongSuaChua:
            if pc.vaiTro == VaiTroPhanCong.KTV_CHINH.value:
                return pc.kyThuatVien
        return None

class PhanCongSuaChua(BaseModel):
    #Tránh phân công 1 KTV 2 lần
    __table_args__ = (
        db.UniqueConstraint('phieuSuaChua_id', 'kyThuatVien_id', name='uq_pc_psc_ktv'),
    )

    vaiTro = Column(String(20), nullable=False, default=VaiTroPhanCong.KTV_PHU.value)
    thoiGianThamGia = Column(DateTime, nullable=False, default=datetime.now)

    phieuSuaChua_id = Column(Integer, ForeignKey(PhieuSuaChua.id), nullable=False)
    kyThuatVien_id = Column(Integer, ForeignKey(NguoiDung.id), nullable=False)

class HangMuc(BaseModel):
    tenHM = Column(String(100), nullable=False)
    tienCong = Column(Float, default=0)
    trangThai = Column(String(50), nullable=False)

    dsChiTietSuaChua = relationship('ChiTietSuaChua', backref='hangMuc', lazy=True)

class LinhKien(BaseModel):
    tenLK = Column(String(100), nullable=False)
    giaNiemYet = Column(Float, default=0)
    soLuongTonKho = Column(Integer, default=0)
    trangThai = Column(String(50), nullable=False)

    dsChiTietSuaChua = relationship('ChiTietSuaChua', backref='linhKien', lazy=True)

class ChiTietSuaChua(BaseModel):
    soLuongLKSuDung = Column(Integer, nullable=False, default=0)
    donGiaLKThucTe = Column(Float, nullable=False, default=0)
    donGiaHMThucTe = Column(Float, nullable=False)

    phieuSuaChua_id = Column(Integer, ForeignKey(PhieuSuaChua.id), nullable=False)
    hangMuc_id = Column(Integer, ForeignKey(HangMuc.id), nullable=False)
    linhKien_id = Column(Integer, ForeignKey(LinhKien.id), nullable=True)

    @property
    def thanhTien(self):
        return (self.donGiaHMThucTe or 0) + (self.soLuongLKSuDung or 0) * (self.donGiaLKThucTe or 0)

class HoaDonThanhToan(BaseModel):
    phuongThucThanhToan = Column(String(50), nullable=False, default=PhuongThucThanhToan.TIEN_MAT.value)
    ngayThanhToan = Column(DateTime, nullable=False, default=datetime.now)
    thueVAT = Column(Float, nullable=False, default=0)
    tongTienCong = Column(Float, nullable=False, default=0)
    tongTienLinhKien = Column(Float, nullable=False, default=0)
    tienVAT = Column(Float, nullable=False, default=0)
    tongTien = Column(Float, nullable=False, default=0)
    maGD = Column(String(100), nullable=True)

    phieuSuaChua_id = Column(Integer, ForeignKey(PhieuSuaChua.id), nullable=False, unique=True)
    # Cho phép NULL để sau này khách hàng tự thanh toán online không cần qua thu ngân
    thuNgan_id = Column(Integer, ForeignKey(NguoiDung.id), nullable=True)

    def tinhTongTien(self):
        tamTinh = (self.tongTienCong or 0) + (self.tongTienLinhKien or 0)
        return tamTinh + (self.tienVAT or 0)

class QuyDinh(BaseModel):
    thueVAT = Column(Float, default=0)
    soXeToiDa = Column(Integer, default=30)
    ngayThayDoi = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    quanLy_id = Column(Integer, ForeignKey(NguoiDung.id), nullable=False)

    def kiemTraHopLe(self, soXeDaNhanHomNay):
        return soXeDaNhanHomNay < self.soXeToiDa

if __name__ == '__main__':
    with app.app_context():
        db.create_all()

        # import hashlib
        #
        # nd = NguoiDung(hoTenND='Trần Công Đỉnh', soDT='0344760262', loaiND='Admin')
        #
        # tk = TaiKhoan(username='dinhtran2006',
        #               password=str(hashlib.md5('123456'.encode('utf-8')).hexdigest()), role=TaiKhoanRole.ADMIN, nguoiDung=nd)
        # db.session.add_all([nd, tk])
        # db.session.commit()

        # hm1 = HangMuc(tenHM="Bảo dưỡng tổng quát", tienCong=150000, trangThai="Đang kinh doanh")
        # hm2 = HangMuc(tenHM="Thay bugi", tienCong=200000, trangThai="Đang kinh doanh")
        # hm3 = HangMuc(tenHM="Thay nhớt máy", tienCong=110000, trangThai="Đang kinh doanh")
        # hm4 = HangMuc(tenHM="Vệ sinh nồi xe tay ga", tienCong=50000, trangThai="Đang kinh doanh")
        # hm5 = HangMuc(tenHM="Thay bố thắng đĩa", tienCong=80000, trangThai="Đang kinh doanh")
        # hm6 = HangMuc(tenHM="Thay bạc đạn bánh xe", tienCong=100000, trangThai="Đang kinh doanh")
        # hm7 = HangMuc(tenHM="Vệ sinh, phục hồi bình xăng con", tienCong=90000, trangThai="Đang kinh doanh")
        # hm8 = HangMuc(tenHM="Sửa hệ thống đề", tienCong=95000, trangThai="Ngừng kinh doanh")
        # db.session.add_all([hm1, hm2, hm3, hm4, hm5, hm6, hm7, hm8])
        # db.session.commit()

        # lk1 = LinhKien(tenLK="Bugi NGK", giaNiemYet=85000, soLuongTonKho=40, trangThai="Đang kinh doanh")
        # lk2 = LinhKien(tenLK="Nhớt tổng hợp 10W-40 (1L)", giaNiemYet=145000, soLuongTonKho=65, trangThai="Đang kinh doanh")
        # lk3 = LinhKien(tenLK="Bộ bi nồi và dây curoa tay ga", giaNiemYet=320000, soLuongTonKho=18, trangThai="Đang kinh doanh")
        # lk4 = LinhKien(tenLK="Bố thắng đĩa trước", giaNiemYet=110000, soLuongTonKho=30, trangThai="Đang kinh doanh")
        # lk5 = LinhKien(tenLK="Bạc đạn bánh xe 6201", giaNiemYet=55000, soLuongTonKho=50, trangThai="Đang kinh doanh")
        # lk6 = LinhKien(tenLK="Bộ kim xăng và ron bình xăng con", giaNiemYet=95000, soLuongTonKho=12, trangThai="Đang kinh doanh")
        # lk7 = LinhKien(tenLK="Than đề và rơ-le đề", giaNiemYet=130000, soLuongTonKho=0, trangThai="Ngừng kinh doanh")
        # lk8 = LinhKien(tenLK="Gương xe máy", giaNiemYet=130000, soLuongTonKho=0, trangThai="Hết hàng")
        # lk9 = LinhKien(tenLK="Ruột xe máy", giaNiemYet=100000, soLuongTonKho=0, trangThai="Hết hàng")
        # db.session.add_all([lk1, lk2, lk3, lk4, lk5, lk6, lk7, lk8])
        # db.session.commit()

        # qd = QuyDinh(thueVAT=0.1, soXeToiDa=30, quanLy_id=1)
        # db.session.add(qd)
        # db.session.commit()