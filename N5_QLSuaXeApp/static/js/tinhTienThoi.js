(function () {
    const inputKhachDua = document.getElementById('tien_khach_dua');
    if (!inputKhachDua) return;

    const tongTien = Number(inputKhachDua.getAttribute('data-tong-tien') || 0);
    const hienThiThoi = document.getElementById('tien_thoi_hien_thi');
    const btnXacNhan = document.getElementById('btn_xac_nhan_tien_mat');
    const quickBtns = document.querySelectorAll('.quick-cash-btn');

    function formatVND(val) {
        return new Intl.NumberFormat('vi-VN').format(val) + ' VND';
    }

    function capNhatTienThoi() {
        const khachDua = Number(inputKhachDua.value || 0);
        const chenhLech = khachDua - tongTien;

        if (!inputKhachDua.value) {
            hienThiThoi.textContent = '0 VND';
            hienThiThoi.className = 'fw-bold fs-4 text-success';
            btnXacNhan.disabled = true;
        } else if (chenhLech < 0) {
            hienThiThoi.textContent = 'Còn thiếu ' + formatVND(Math.abs(chenhLech));
            hienThiThoi.className = 'fw-bold fs-5 text-danger';
            btnXacNhan.disabled = true;
        } else {
            hienThiThoi.textContent = formatVND(chenhLech);
            hienThiThoi.className = 'fw-bold fs-4 text-success';
            btnXacNhan.disabled = false;
        }
    }

    inputKhachDua.addEventListener('input', capNhatTienThoi);
    quickBtns.forEach(btn => {
        btn.addEventListener('click', function () {
            inputKhachDua.value = this.getAttribute('data-amount');
            capNhatTienThoi();
        });
    });
})();
