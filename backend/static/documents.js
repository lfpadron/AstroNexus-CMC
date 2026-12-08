(() => {
  'use strict';
  const button = document.querySelector('[data-add-audience]');
  button?.addEventListener('click', () => {
    const total = document.getElementById('id_audience-TOTAL_FORMS');
    const container = document.getElementById('audience-groups');
    const template = document.getElementById('audience-empty');
    if (!total || !container || !template || Number(total.value) >= 20) return;
    const index = Number(total.value);
    const fragment = template.content.cloneNode(true);
    fragment.querySelectorAll('[id], [name], [for], [aria-describedby]').forEach(element => {
      for (const attribute of ['id', 'name', 'for', 'aria-describedby']) {
        if (element.hasAttribute(attribute)) element.setAttribute(attribute, element.getAttribute(attribute).replaceAll('__prefix__', String(index)));
      }
    });
    fragment.querySelector('legend').textContent = `Grupo de audiencia ${index + 1}`;
    const first = fragment.querySelector('input, select');
    container.append(fragment);
    total.value = String(index + 1);
    first?.focus();
    if (index + 1 >= 20) button.disabled = true;
  });
})();
