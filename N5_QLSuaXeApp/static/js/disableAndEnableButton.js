// Khóa tạm các nút trên Header trong 0.5 giây mỗi khi vừa chuyển sang trang mới
    const headerBtns = document.querySelectorAll('nav .btn');
    headerBtns.forEach(btn => {
        if (btn.tagName === 'BUTTON') btn.disabled = true;
        else btn.classList.add('disabled');
    });

    setTimeout(() => {
        headerBtns.forEach(btn => {
            if (btn.tagName === 'BUTTON') btn.disabled = false;
            else btn.classList.remove('disabled');
        });
    }, 500);