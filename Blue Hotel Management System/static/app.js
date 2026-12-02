const checkIn = document.querySelector('#check-in');
const checkOut = document.querySelector('#check-out');
if (checkIn && checkOut) {
  checkIn.addEventListener('change', () => {
    if (checkIn.value) {
      const start = new Date(checkIn.value + 'T12:00:00');
      start.setDate(start.getDate() + 1);
      const next = start.toISOString().slice(0, 10);
      checkOut.min = next;
      if (!checkOut.value || checkOut.value < next) checkOut.value = next;
    }
  });
}
setTimeout(() => document.querySelectorAll('.flash').forEach(el => el.remove()), 5000);
