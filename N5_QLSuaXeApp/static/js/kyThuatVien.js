document.addEventListener('DOMContentLoaded', function () {
    const linhKienSelect = document.getElementById('linh_kien_id');
    const soLuongInput = document.getElementById('so_luong');

    function dongBoSoLuongLinhKien() {
        if (!linhKienSelect || !soLuongInput) return;

        const optionDangChon = linhKienSelect.options[linhKienSelect.selectedIndex];
        if (!linhKienSelect.value) {
            soLuongInput.value = 0;
            soLuongInput.min = 0;
            soLuongInput.removeAttribute('max');
            soLuongInput.readOnly = true;
        } else {
            const tonKho = parseInt(optionDangChon.dataset.ton || '0', 10);
            soLuongInput.readOnly = false;
            soLuongInput.min = 1;
            soLuongInput.max = tonKho;
            const giaTriHienTai = parseInt(soLuongInput.value || '0', 10);
            if (!giaTriHienTai || giaTriHienTai < 1) {
                soLuongInput.value = 1;
            } else if (tonKho > 0 && giaTriHienTai > tonKho) {
                soLuongInput.value = tonKho;
            }
        }
    }

    if (linhKienSelect && soLuongInput) {
        dongBoSoLuongLinhKien();
        linhKienSelect.addEventListener('change', dongBoSoLuongLinhKien);
    }
});