const modal = document.querySelector('dialog');
if (modal) {
  document.querySelector('#open').onclick = () => modal.showModal();
  modal.querySelector('.close').onclick = () => modal.close();
  const kind = modal.querySelector('[name=kind]');
  function showFields() {
    for (const item of kind.options) {
      const label = document.getElementById(item.value);
      label.hidden = item.value !== kind.value;
      label.querySelector('input,select').disabled = label.hidden;
    }
  }
  kind.onchange = showFields;
  showFields();
  const search = document.querySelector('#search');
  const statusFilter = document.querySelector('#status');
  function filter() {
    const query = search.value.trim().toLowerCase();
    let visible = 0;
    for (const entry of document.querySelectorAll('#list a')) {
      entry.hidden = (statusFilter.value && entry.dataset.stage !== statusFilter.value)
        || !entry.textContent.toLowerCase().includes(query);
      if (!entry.hidden) visible++;
    }
    document.querySelector('#empty').hidden = visible > 0;
  }
  search.oninput = statusFilter.onchange = filter;
  filter();
}
for (const stamp of document.querySelectorAll('time')) {
  stamp.textContent = new Date(stamp.dateTime).toLocaleString('en-GB',
    {dateStyle: 'medium', timeStyle: 'short'});
}
