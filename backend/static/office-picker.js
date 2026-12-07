(() => {
  'use strict';
  const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const element = (tag, text, attributes = {}) => {
    const item = document.createElement(tag);
    if (text !== null) item.textContent = text;
    Object.entries(attributes).forEach(([key, value]) => item.setAttribute(key, value));
    return item;
  };
  document.querySelectorAll('select[data-office-picker]').forEach(select => {
    if (select.dataset.enhanced) return;
    select.dataset.enhanced = 'true';
    const multiple = select.dataset.officePicker === 'multiple';
    const options = [...select.options].filter(option => option.value);
    const selected = new Set(options.filter(option => option.selected).map(option => option.value));
    const required = select.required;
    const group = element('fieldset', null, {class: 'office-picker'});
    const legend = element('legend', multiple ? 'Selección de consultorios' : 'Selección de consultorio');
    group.append(legend);
    const search = element('input', null, {type:'search', id:select.id+'-search', placeholder:'Identificador o descripción', autocomplete:'off'});
    const searchLabel = element('label', 'Buscar consultorios', {for:search.id});
    const originalLabel = document.querySelector(`label[for="${select.id}"]`);
    if (originalLabel) originalLabel.htmlFor = search.id;
    if (select.getAttribute('aria-describedby')) search.setAttribute('aria-describedby', select.getAttribute('aria-describedby'));
    if (select.getAttribute('aria-invalid')) search.setAttribute('aria-invalid', 'true');
    const building = element('select', null, {id:select.id+'-building'});
    const floor = element('select', null, {id:select.id+'-floor'});
    building.append(element('option', 'Todas las torres', {value:''}));
    floor.append(element('option', 'Todos los pisos', {value:''}));
    const buildings = new Map(), floors = new Map();
    options.forEach(option => {
      buildings.set(option.dataset.building, option.dataset.buildingLabel);
      floors.set(option.dataset.floor, {label:option.dataset.floorLabel, building:option.dataset.building});
    });
    buildings.forEach((label, id) => building.append(element('option', label, {value:id})));
    const updateFloors = () => {
      const previous = floor.value;
      floor.replaceChildren(element('option', 'Todos los pisos', {value:''}));
      floors.forEach((item, id) => {
        if (!building.value || item.building === building.value) floor.append(element('option', item.label, {value:id}));
      });
      floor.value = [...floor.options].some(option => option.value === previous) ? previous : '';
    };
    updateFloors();
    const filters = element('div', null, {class:'picker-filters'});
    filters.append(searchLabel, search, element('label', 'Torre', {for:building.id}), building, element('label', 'Piso', {for:floor.id}), floor);
    const status = element('p', '', {role:'status', 'aria-live':'polite', 'aria-atomic':'true'});
    const results = element('ul', null, {class:'picker-results', 'aria-label':'Resultados de consultorios'});
    const chosen = element('ul', null, {class:'picker-selected', 'aria-label':'Selección actual'});
    const previous = element('button', 'Página anterior', {type:'button', class:'secondary'});
    const next = element('button', 'Página siguiente', {type:'button', class:'secondary'});
    const pageStatus = element('span', '');
    const pager = element('div', null, {class:'picker-pagination', role:'group', 'aria-label':'Paginación de consultorios'});
    pager.append(previous, pageStatus, next);
    const clear = element('button', 'Limpiar selección', {type:'button', class:'secondary'});
    group.append(filters, status, results, pager, element('h3', 'Selección actual'), chosen, clear);
    select.insertAdjacentElement('afterend', group);
    select.hidden = true;
    select.required = false;
    let page = 1;
    const pageSize = 25;
    const sync = () => {
      [...select.options].forEach(option => option.selected = selected.has(option.value));
      if (!multiple && !selected.size) select.value = '';
      search.setCustomValidity(required && !selected.size ? 'Seleccione un consultorio para continuar.' : '');
      select.dispatchEvent(new Event('change', {bubbles:true}));
    };
    const render = () => {
      const query = normalize(search.value.trim());
      const filtered = options.filter(option => (!query || normalize(option.dataset.identifier+' '+option.dataset.description).includes(query)) && (!building.value || option.dataset.building === building.value) && (!floor.value || option.dataset.floor === floor.value));
      const pages = Math.max(1, Math.ceil(filtered.length/pageSize));
      page = Math.min(page, pages);
      results.replaceChildren();
      filtered.slice((page-1)*pageSize, page*pageSize).forEach(option => {
        const row = element('li', null);
        const input = element('input', null, {type:multiple ? 'checkbox' : 'radio', id:select.id+'-choice-'+option.value});
        if (!multiple) input.name = select.id+'-visible-choice';
        input.checked = selected.has(option.value);
        input.addEventListener('change', () => {
          if (!multiple) selected.clear();
          if (input.checked) selected.add(option.value); else selected.delete(option.value);
          sync(); renderSelection(); status.textContent = `${filtered.length} resultados. ${selected.size} seleccionados.`;
        });
        row.append(input, element('label', option.textContent, {for:input.id}));
        results.append(row);
      });
      if (!filtered.length) results.append(element('li', 'No hay consultorios que coincidan. La selección actual se conserva.'));
      pageStatus.textContent = `Página ${page} de ${pages}`;
      previous.disabled = page <= 1; next.disabled = page >= pages;
      status.textContent = `${filtered.length} resultados. ${selected.size} seleccionados.`;
      renderSelection();
    };
    const renderSelection = () => {
      chosen.replaceChildren();
      options.filter(option => selected.has(option.value)).forEach(option => {
        const row = element('li', null);
        const remove = element('button', 'Quitar', {type:'button', class:'secondary', 'aria-label':'Quitar '+option.textContent});
        remove.addEventListener('click', () => { selected.delete(option.value); sync(); render(); search.focus(); });
        row.append(element('span', option.textContent), remove); chosen.append(row);
      });
      if (!selected.size) chosen.append(element('li', 'Ningún consultorio seleccionado.'));
      clear.disabled = selected.size === 0;
    };
    search.addEventListener('input', () => { page = 1; render(); });
    building.addEventListener('change', () => { updateFloors(); page = 1; render(); });
    floor.addEventListener('change', () => { page = 1; render(); });
    previous.addEventListener('click', () => { page--; render(); });
    next.addEventListener('click', () => { page++; render(); });
    clear.addEventListener('click', () => { selected.clear(); sync(); render(); search.focus(); });
    sync(); render();
  });
})();
