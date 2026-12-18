const dialog = document.querySelector('#new');
for (const button of document.querySelectorAll('[data-open]')) {
  button.onclick = () => dialog.showModal();
}
dialog.querySelector('[data-close]').onclick = () => dialog.close();
const kind = dialog.querySelector('[name=kind]');
function switchEvidence() {
  for (const label of dialog.querySelectorAll('[data-kind]')) {
    label.hidden = label.dataset.kind !== kind.value;
    label.querySelector('input,select').disabled = label.hidden;
  }
}
kind.onchange = switchEvidence;
switchEvidence();

for (const select of document.querySelectorAll('.source select,.period select')) {
  select.onchange = () => select.form.requestSubmit();
}
for (const row of document.querySelectorAll('tr[data-go]')) {
  row.addEventListener('click', event => {
    if (!event.target.closest('a') && !window.getSelection().toString()) {
      location.assign(row.dataset.go);
    }
  });
}
for (const stamp of document.querySelectorAll('time')) {
  const instant = new Date(stamp.dateTime);
  stamp.title = instant.toLocaleString('en-GB');
  const sameYear = instant.getFullYear() === new Date().getFullYear();
  stamp.textContent = instant.toLocaleString('en-GB', {day:'numeric', month:'short',
    year: sameYear ? undefined : 'numeric', hour: '2-digit', minute: '2-digit'});
}
