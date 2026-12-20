(() => {
  const dialog = document.getElementById('gallery');
  const buttons = Array.from(document.querySelectorAll('button.photo'));
  if (!dialog || !buttons.length || !dialog.showModal) return;
  let index = 0;
  const show = (i) => {
    index = (i + buttons.length) % buttons.length;
    const selected = buttons[index];
    const galleryPhoto = document.getElementById('gallery-photo');
    const galleryImage = document.getElementById('gallery-image');
    const galleryNote = document.getElementById('gallery-note');
    if (selected.dataset.photo) {
      galleryPhoto.className = 'photo actual-photo';
      galleryImage.src = selected.dataset.photo;
      galleryImage.alt = selected.dataset.caption;
      galleryImage.hidden = false;
    } else {
      galleryPhoto.className = 'photo shot' + index;
      galleryImage.hidden = true;
      galleryImage.removeAttribute('src');
      galleryImage.alt = '';
    }
    galleryNote.hidden = selected.dataset.generated !== 'true';
    document.getElementById('gallery-caption').textContent =
      selected.dataset.caption;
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
