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
(() => {
  const control = document.getElementById('read-all');
  const rows = [...document.querySelectorAll('#position details')];
  if (!control || !rows.length) return;
  function sync() {
    const open = rows.every(row => row.open);
    control.textContent = open ? control.dataset.close : control.dataset.open;
    control.setAttribute('aria-expanded',String(open));
  }
  function follow() {
    const target = rows.find(row => '#' + row.id === location.hash);
    if (target) { target.open = true; target.scrollIntoView({block:'start'}); }
  }
  rows.forEach(row => row.addEventListener('toggle',sync));
  control.addEventListener('click',() => {
    const open = !rows.every(row => row.open);
    rows.forEach(row => row.open = open);
    sync();
  });
  control.hidden = false;
  follow(); sync();
  window.addEventListener('hashchange',follow);
})();
