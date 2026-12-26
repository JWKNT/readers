// Leave the full static list in place for readers without JavaScript.
function titleKey(text) {
  return text.normalize('NFKD').toLowerCase().replace(/\p{M}|['’]/gu, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
}

for (const shelf of document.querySelectorAll('.short-stories')) {
  const field = shelf.querySelector('input[type="search"]');
  const status = shelf.querySelector('[role="status"]');
  const stories = [...shelf.querySelectorAll('li')].map(row => [row, titleKey(row.textContent)]);
  function filter() {
    const query = titleKey(field.value);
    let shown = 0;
    let previous;
    for (const [row, title] of stories) {
      row.hidden = !title.includes(query);
      if (row.hidden) continue;
      row.toggleAttribute('data-first', row.dataset.initial !== previous);
      previous = row.dataset.initial;
      shown++;
    }
    status.textContent = !query ? '' : shown === 0 ? 'No matching stories' : shown === 1 ? '1 story' : shown + ' stories';
  }
  field.addEventListener('input', filter);
  window.addEventListener('pageshow', filter);
  field.hidden = false;
}
