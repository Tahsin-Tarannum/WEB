// The server handles authentication, authorization, validation and storage.
document.querySelectorAll('.cloud-avatar').forEach(img => {
  const reveal = () => { img.hidden = img.naturalWidth === 0; };
  img.addEventListener('load', reveal);
  img.addEventListener('error', () => { img.hidden = true; });
  if (img.complete) reveal();
});
document.querySelectorAll('.skill-manager').forEach(group => {
  const stored = group.querySelector('input');
  const list = group.querySelector('.preview-chips');
  const hint = group.querySelector('.hint');
  const row = document.createElement('div');
  row.className = 'add-row';
  const entry = document.createElement('input');
  entry.type = 'text';
  entry.maxLength = 60;
  entry.placeholder = stored.placeholder;
  entry.id = stored.id + '-entry';
  group.querySelector('label').htmlFor = entry.id;
  const add = document.createElement('button');
  add.type = 'button';
  add.className = 'btn-soft add-btn';
  add.textContent = '+ Add';
  row.append(entry, add);
  stored.before(row);
  stored.hidden = true;
  hint.textContent = 'Add up to 15 skills.';
  let skills = stored.value.split(',').map(v => v.trim()).filter(Boolean);
  const render = () => {
    stored.value = skills.join(', ');
    list.replaceChildren();
    skills.forEach((value, index) => {
      const chip = document.createElement('li');
      chip.className = 'chip';
      chip.append(document.createTextNode(value + ' '));
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.textContent = '×';
      remove.setAttribute('aria-label', 'Remove ' + value);
      remove.addEventListener('click', () => { skills.splice(index, 1); render(); });
      chip.append(remove);
      list.append(chip);
    });
  };
  const append = () => {
    const parts = entry.value.split(',').map(v => v.trim()).filter(Boolean);
    parts.forEach(value => {
      if (skills.length < 15 && !skills.some(s => s.toLowerCase() === value.toLowerCase())) skills.push(value);
    });
    entry.value = '';
    render();
  };
  add.addEventListener('click', () => { append(); entry.focus(); });
  entry.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); append(); } });
  group.closest('form').addEventListener('submit', append);
  render();
});
