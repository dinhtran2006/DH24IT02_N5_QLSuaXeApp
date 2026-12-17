document.addEventListener('DOMContentLoaded', function () {
    const lapPhieuModalEl = document.getElementById('lapPhieuModal');
    const form = document.getElementById('lap-phieu-form');
    if (!form) return;

    const daDatToiDa = form.dataset.daDatToiDa === 'true';
    const bienSoInput = document.getElementById('bienSo');
    const loaiXeSelect = document.getElementById('loaiXe');
    const hoTenInput = document.getElementById('hoTenND');
    const soDTInput = document.getElementById('soDT');
    const loiMoTaInput = document.getElementById('loiMoTa');
    const giuThongTinCheck = document.getElementById('giuThongTinKH');
    const btnLuuPhieu = document.getElementById('btn-luu-phieu');
    const btnLamMoi = document.getElementById('btn-lam-moi');
    const btnTraCuuXe = document.getElementById('btn-tra-cuu-xe');
    const lookupAlert = document.getElementById('xe-lookup-alert');
    const sdtHint = document.getElementById('sdt-lookup-hint');

    // Tự động focus ô biển số mỗi khi mở Modal lập phiếu
    if (lapPhieuModalEl) {
        lapPhieuModalEl.addEventListener('shown.bs.modal', function () {
            if (!daDatToiDa && bienSoInput) {
                const firstInvalid = form.querySelector('.is-invalid');
                (firstInvalid || bienSoInput).focus();
            }
        });

        // Tự động mở lại Modal nếu có lỗi server (B5.1/B4.3) hoặc đang giữ thông tin khách hàng (B4.2)
        if (lapPhieuModalEl.dataset.autoOpen === 'true' && typeof bootstrap !== 'undefined') {
            const modalInstance = new bootstrap.Modal(lapPhieuModalEl);
            modalInstance.show();
        }
    }

    const BIEN_SO_REGEX = /^[1-9][0-9]-?(?:[A-Z]{1,2}[0-9]?|MĐ[0-9]?)[-\s]?(?:[0-9]{3}\.[0-9]{2}|[0-9]{4,5})$/;
    const SDT_REGEX = /^0\d{9}$/;

    let xeDangSuaChua = false;
    let lookupTimer = null;
    let lookupSeq = 0;
    let lastLookedUpKey = '';

    function normalizeBienSo(val) {
        if (!val) return '';
        return val
            .trim()
            .toUpperCase()
            .replace(/\s*-\s*/g, '-')
            .replace(/\s*\.\s*/g, '.')
            .replace(/\s+/g, ' ');
    }

    function cleanKey(val) {
        return normalizeBienSo(val).replace(/[\s\-\.]/g, '');
    }

    function setFieldError(el, msg) {
        if (!el) return;
        el.classList.remove('is-valid');
        el.classList.add('is-invalid');
        const group = el.closest('.mb-3') || el.parentElement;
        const fb = group ? group.querySelector('.invalid-feedback') : null;
        if (fb && msg) fb.textContent = msg;
    }

    function clearFieldError(el) {
        if (!el) return;
        el.classList.remove('is-invalid');
    }

    function showLookupBanner(type, htmlText) {
        if (!lookupAlert) return;
        lookupAlert.className = `alert alert-${type} py-2 px-3 small mb-3`;
        lookupAlert.innerHTML = htmlText;
        lookupAlert.classList.remove('d-none');
    }

    function hideLookupBanner() {
        if (!lookupAlert) return;
        lookupAlert.classList.add('d-none');
        lookupAlert.innerHTML = '';
    }

    function syncSaveButtonState() {
        if (!btnLuuPhieu) return;
        btnLuuPhieu.disabled = daDatToiDa || xeDangSuaChua;
    }

    // B4.1 & B4.3: Tra cứu biển số xe trong hệ thống
    async function traCuuBienSo(force = false) {
        if (daDatToiDa || !bienSoInput) return;

        const norm = normalizeBienSo(bienSoInput.value);
        const key = cleanKey(norm);

        if (!key || key.length < 6) {
            xeDangSuaChua = false;
            lastLookedUpKey = '';
            hideLookupBanner();
            syncSaveButtonState();
            return;
        }

        if (!force && key === lastLookedUpKey) return;
        lastLookedUpKey = key;
        const mySeq = ++lookupSeq;

        try {
            const res = await fetch(`/api/nhanVienTiepNhan/tra-cuu-xe?bien_so=${encodeURIComponent(norm)}`);
            if (!res.ok) return;
            const data = await res.json();

            if (mySeq !== lookupSeq) return;
            if (cleanKey(bienSoInput.value) !== key) return;

            if (data.found) {
                // B4.1: Tự động điền tên khách hàng, số điện thoại và loại xe từ dữ liệu lịch sử
                if (data.loaiXe) {
                    loaiXeSelect.value = data.loaiXe;
                    clearFieldError(loaiXeSelect);
                }
                if (data.hoTenND) {
                    hoTenInput.value = data.hoTenND;
                    clearFieldError(hoTenInput);
                }
                if (data.soDT) {
                    soDTInput.value = data.soDT;
                    clearFieldError(soDTInput);
                    if (sdtHint) sdtHint.classList.add('d-none');
                }

                // B4.3: Xe đang gắn với phiếu chờ hoặc đang xử lý
                if (data.dangSuaChua) {
                    xeDangSuaChua = true;
                    setFieldError(bienSoInput, 'Xe đang trong quá trình sửa chữa, không thể tạo phiếu mới!');
                    showLookupBanner(
                        'warning',
                        `<i class="bi bi-exclamation-triangle-fill me-1"></i>` +
                        `<strong>Xe đang trong quá trình sửa chữa, không thể tạo phiếu mới!</strong> ` +
                        `(Phiếu #${data.maPhieuHienTai} - ${data.trangThaiPhieuHienTai})`
                    );
                } else {
                    xeDangSuaChua = false;
                    clearFieldError(bienSoInput);
                    bienSoInput.classList.add('is-valid');
                    showLookupBanner(
                        'info',
                        `<i class="bi bi-check-circle-fill me-1"></i>` +
                        `Đã tìm thấy xe <strong>${data.bienSo}</strong> trong hệ thống — ` +
                        `tự động điền thông tin khách hàng và loại xe từ dữ liệu lịch sử.`
                    );
                }
            } else {
                xeDangSuaChua = false;
                bienSoInput.classList.remove('is-valid');
                hideLookupBanner();
            }
            syncSaveButtonState();
        } catch (err) {
            console.error('Lỗi tra cứu biển số:', err);
        }
    }

    if (bienSoInput) {
        bienSoInput.addEventListener('input', function () {
            clearFieldError(bienSoInput);
            bienSoInput.classList.remove('is-valid');
            xeDangSuaChua = false;
            syncSaveButtonState();

            clearTimeout(lookupTimer);
            lookupTimer = setTimeout(() => traCuuBienSo(false), 380);
        });

        bienSoInput.addEventListener('blur', function () {
            const norm = normalizeBienSo(bienSoInput.value);
            if (norm) bienSoInput.value = norm;
            clearTimeout(lookupTimer);
            traCuuBienSo(true);
        });
    }

    if (btnTraCuuXe) {
        btnTraCuuXe.addEventListener('click', function () {
            if (bienSoInput) {
                bienSoInput.value = normalizeBienSo(bienSoInput.value);
                traCuuBienSo(true);
            }
        });
    }

    // Hỗ trợ tra cứu khách hàng cũ theo SĐT khi khách mang xe mới tới
    if (soDTInput) {
        soDTInput.addEventListener('input', async function () {
            clearFieldError(soDTInput);
            const sdt = soDTInput.value.trim();
            if (!SDT_REGEX.test(sdt)) {
                if (sdtHint) sdtHint.classList.add('d-none');
                return;
            }
            try {
                const res = await fetch(`/api/nhanVienTiepNhan/tra-cuu-khach-hang?so_dt=${encodeURIComponent(sdt)}`);
                if (!res.ok) return;
                const data = await res.json();
                if (soDTInput.value.trim() !== sdt) return;

                if (data.found) {
                    if (data.loaiND !== 'Khách hàng') {
                        setFieldError(soDTInput, 'Số điện thoại này đang thuộc tài khoản nhân viên/quản trị trong hệ thống!');
                        if (sdtHint) sdtHint.classList.add('d-none');
                    } else {
                        if (!hoTenInput.value.trim()) {
                            hoTenInput.value = data.hoTenND;
                            clearFieldError(hoTenInput);
                        }
                        if (sdtHint) {
                            sdtHint.textContent = `Khách hàng đã có trong hệ thống: ${data.hoTenND}`;
                            sdtHint.classList.remove('d-none');
                        }
                    }
                } else if (sdtHint) {
                    sdtHint.classList.add('d-none');
                }
            } catch (e) {
                console.error(e);
            }
        });
    }

    [loaiXeSelect, hoTenInput, loiMoTaInput].forEach(el => {
        if (!el) return;
        el.addEventListener('input', () => clearFieldError(el));
        el.addEventListener('change', () => clearFieldError(el));
    });

    // B5.1: Kiểm tra hợp lệ và đánh dấu trường lỗi trước khi gửi form
    form.addEventListener('submit', function (e) {
        if (daDatToiDa) {
            e.preventDefault();
            return;
        }

        let firstInvalid = null;
        const markErr = (el, msg) => {
            setFieldError(el, msg);
            if (!firstInvalid) firstInvalid = el;
        };

        const bienSo = normalizeBienSo(bienSoInput.value);
        bienSoInput.value = bienSo;

        if (!bienSo) {
            markErr(bienSoInput, 'Vui lòng nhập biển số xe!');
        } else if (!BIEN_SO_REGEX.test(bienSo)) {
            markErr(bienSoInput, 'Biển số xe sai định dạng! (VD: 59-X1 123.45 hoặc 51A-123.45)');
        } else if (xeDangSuaChua) {
            markErr(bienSoInput, 'Xe đang trong quá trình sửa chữa, không thể tạo phiếu mới!');
        }

        if (!loaiXeSelect.value) {
            markErr(loaiXeSelect, 'Vui lòng chọn loại xe (Ô tô / Xe máy)!');
        }

        if (!hoTenInput.value.trim()) {
            markErr(hoTenInput, 'Vui lòng nhập tên khách hàng!');
        }

        const sdt = soDTInput.value.trim();
        if (!sdt) {
            markErr(soDTInput, 'Vui lòng nhập số điện thoại!');
        } else if (!SDT_REGEX.test(sdt)) {
            markErr(soDTInput, 'Số điện thoại sai định dạng (phải gồm 10 chữ số và bắt đầu bằng số 0)!');
        }

        if (!loiMoTaInput.value.trim()) {
            markErr(loiMoTaInput, 'Vui lòng nhập mô tả lỗi / tình trạng xe!');
        }

        if (firstInvalid) {
            e.preventDefault();
            firstInvalid.focus();
        }
    });

    // Làm mới toàn bộ form
    if (btnLamMoi) {
        btnLamMoi.addEventListener('click', function () {
            bienSoInput.value = '';
            loaiXeSelect.value = '';
            hoTenInput.value = '';
            soDTInput.value = '';
            loiMoTaInput.value = '';
            if (giuThongTinCheck) giuThongTinCheck.checked = false;

            [bienSoInput, loaiXeSelect, hoTenInput, soDTInput, loiMoTaInput].forEach(el => {
                if (el) el.classList.remove('is-invalid', 'is-valid');
            });

            xeDangSuaChua = false;
            lastLookedUpKey = '';
            hideLookupBanner();
            if (sdtHint) sdtHint.classList.add('d-none');
            const keptAlert = document.getElementById('kept-customer-alert');
            if (keptAlert) keptAlert.classList.add('d-none');

            syncSaveButtonState();
            if (!daDatToiDa) bienSoInput.focus();
        });
    }

    // Modal xác nhận hủy phiếu chờ
    const cancelModal = document.getElementById('confirmCancelModal');
    if (cancelModal) {
        cancelModal.addEventListener('show.bs.modal', function (event) {
            const btn = event.relatedTarget;
            if (!btn) return;
            const ptnId = btn.getAttribute('data-ptn-id');
            const bienSo = btn.getAttribute('data-bien-so');
            const khachHang = btn.getAttribute('data-khach-hang');

            document.getElementById('cancel-ptn-id').textContent = `#${ptnId}`;
            document.getElementById('cancel-bien-so').textContent = bienSo;
            document.getElementById('cancel-khach-hang').textContent = khachHang;
            document.getElementById('cancel-ptn-form').action = `/nhanVienTiepNhan/huy-phieu/${ptnId}`;
        });
    }

    // Modal xem chi tiết phiếu tiếp nhận
    const detailModal = document.getElementById('detailPhieuModal');
    if (detailModal) {
        detailModal.addEventListener('show.bs.modal', function (event) {
            const btn = event.relatedTarget;
            if (!btn) return;
            document.getElementById('detail-ma-ptn').textContent = `#${btn.getAttribute('data-ptn-id')}`;
            document.getElementById('detail-bien-so').textContent = btn.getAttribute('data-bien-so');
            document.getElementById('detail-loai-xe').textContent = btn.getAttribute('data-loai-xe');
            document.getElementById('detail-khach-hang').textContent = btn.getAttribute('data-khach-hang');
            document.getElementById('detail-so-dt').textContent = btn.getAttribute('data-so-dt');
            document.getElementById('detail-ngay-nhan').textContent = btn.getAttribute('data-ngay-nhan');
            document.getElementById('detail-nhan-vien').textContent = btn.getAttribute('data-nhan-vien');
            document.getElementById('detail-trang-thai').textContent = btn.getAttribute('data-trang-thai');
            document.getElementById('detail-loi-mo-ta').textContent = btn.getAttribute('data-loi-mo-ta');
        });
    }
});
