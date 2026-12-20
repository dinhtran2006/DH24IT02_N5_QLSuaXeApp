document.addEventListener('DOMContentLoaded', function () {
    const lapPhieuModal = document.getElementById('lapPhieuModal');
    const bienSoInput = document.getElementById('bienSo');
    const loaiXeSelect = document.getElementById('loaiXe');
    const btnTraCuuXe = document.getElementById('btn-tra-cuu-xe');

    if (lapPhieuModal) {
        // Tự động mở lại Modal sau khi server xử lý tra cứu/chuẩn hóa biển số (B4.1/B4.3), lỗi nhập liệu (B5.1) hoặc giữ thông tin KH (B4.2)
        if (lapPhieuModal.dataset.autoOpen === 'true' && typeof bootstrap !== 'undefined') {
            new bootstrap.Modal(lapPhieuModal).show();
        }

        // Đặt con trỏ vào ô lỗi đầu tiên hoặc ô nhập phù hợp khi Modal mở
        lapPhieuModal.addEventListener('shown.bs.modal', function () {
            const firstInvalid = lapPhieuModal.querySelector('.is-invalid');
            const target = firstInvalid || (lapPhieuModal.dataset.focusTarget ? document.getElementById(lapPhieuModal.dataset.focusTarget) : bienSoInput);
            if (target && !target.disabled) target.focus();
        });
    }

    // Chỉ tự động chuẩn hóa & tra cứu sau khi đã có cả Biển số và Loại xe
    function tuDongChuanHoaVaTraCuu() {
        if (bienSoInput && loaiXeSelect && btnTraCuuXe) {
            if (bienSoInput.value.trim().length >= 6 && loaiXeSelect.value) {
                btnTraCuuXe.click();
            }
        }
    }

    if (loaiXeSelect) {
        loaiXeSelect.addEventListener('change', tuDongChuanHoaVaTraCuu);
    }

    if (bienSoInput) {
        bienSoInput.addEventListener('change', tuDongChuanHoaVaTraCuu);
    }
});
