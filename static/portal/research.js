(() => {
  const dialog = document.getElementById('gallery');
  const buttons = Array.from(document.querySelectorAll('button.photo'));
  if (!dialog || !buttons.length || !dialog.showModal) return;
  let index = 0;
  const show = (i) => {
    index = (i + buttons.length) % buttons.length;
    document.getElementById('gallery-photo').className = 'photo shot' + index;
    document.getElementById('gallery-caption').textContent =
      (index + 1) + ' / ' + buttons.length + '　' + buttons[index].dataset.caption;
  };
  buttons.forEach((button,i) => button.addEventListener('click', () => {
    show(i);
    dialog.showModal();
  }));
  document.getElementById('gallery-close').onclick = () => dialog.close();
  document.getElementById('previous').onclick = () => show(index - 1);
  document.getElementById('next').onclick = () => show(index + 1);
  dialog.addEventListener('click', (event) => {
    if (event.target === dialog) dialog.close();
  });
  dialog.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowRight') show(index + 1);
    if (event.key === 'ArrowLeft') show(index - 1);
  });
})();
