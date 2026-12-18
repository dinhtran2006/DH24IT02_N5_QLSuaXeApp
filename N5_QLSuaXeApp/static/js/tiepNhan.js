document.addEventListener('DOMContentLoaded', function () {
    const lapPhieuModal = document.getElementById('lapPhieuModal');
    const bienSoInput = document.getElementById('bienSo');
    const btnTraCuuXe = document.getElementById('btn-tra-cuu-xe');

    if (lapPhieuModal) {
        // Tự động mở lại Modal sau khi server xử lý tra cứu biển số (B4.1/B4.3), lỗi nhập liệu (B5.1) hoặc giữ thông tin KH (B4.2)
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

    // B4.1: Khi nhân viên nhập xong biển số và rời ô, tự kích hoạt nút Tra cứu để server (index.py + dao.py) tự điền
    if (bienSoInput && btnTraCuuXe) {
        bienSoInput.addEventListener('change', function () {
            if (this.value.trim().length >= 6) {
                btnTraCuuXe.click();
            }
        });
    }
});
