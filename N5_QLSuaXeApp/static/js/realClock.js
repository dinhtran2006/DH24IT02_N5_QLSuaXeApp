function updateClock() {
    const now = new Date();
    const pad = (n) => String(n).padStart(2, '0');
    const timeStr = `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
    const dateStr = `${pad(now.getDate())}/${pad(now.getMonth() + 1)}/${now.getFullYear()}`;
    document.getElementById('live-clock').textContent = `${timeStr} ${dateStr}`;
}

updateClock();
setInterval(updateClock, 1000);
