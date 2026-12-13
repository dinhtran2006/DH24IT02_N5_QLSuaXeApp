document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.toggle-password').forEach(button => {
        button.addEventListener('click', function () {
            // Lấy thẻ input nằm ngay trước nút
            const input = this.previousElementSibling;
            const img = this.querySelector('img');
            const isPassword = input.type === 'password';

            // Đổi kiểu ô nhập liệu
            input.type = isPassword ? 'text' : 'password';

            // Đổi ảnh con mắt tương ứng
            img.src = isPassword ? img.dataset.show : img.dataset.hide;
        });
    });
});