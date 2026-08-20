/* Local Developer Mode inspector. It never reads Personal OS API data. */
const DeveloperInspector = (() => {
  const storageKey = 'danos.developer-mode';
  const state = {enabled: localStorage.getItem(storageKey) === 'true', selection: null, session: null};
  const sidebar = document.querySelector('#developer-sidebar');
  const toggleButton = document.querySelector('#developer-mode-toggle');
  let label;

  function sanitizeNode(element, depth = 0) {
    if (!element || depth > 2) return '';
    const name = element.tagName.toLowerCase();
    const classes = [...element.classList].filter(value => !value.startsWith('dev-')).slice(0, 4).join(' ');
    const component = element.dataset.devComponent ? ` data-dev-component="${element.dataset.devComponent}"` : '';
    const role = element.getAttribute('role') ? ` role="${element.getAttribute('role')}"` : '';
    const children = [...element.children].slice(0, 6).map(child => sanitizeNode(child, depth + 1)).join('');
    return `<${name}${classes ? ` class="${classes}"` : ''}${component}${role}>${children || (element.textContent.trim() ? '[TEXT]' : '')}</${name}>`;
  }

  function componentContext(element) {
    const root = element.closest('[data-dev-component]') || element;
    const parents = [];
    let parent = root.parentElement?.closest('[data-dev-component]');
    while (parent) { parents.push(parent.dataset.devComponent); parent = parent.parentElement?.closest('[data-dev-component]'); }
    const kind = root.dataset.devEntityKind;
    const entityContext = kind ? {[`${kind}_id`]: `[${kind.toUpperCase()}_ID]`} : {};
    return {
      component_name: root.dataset.devComponent || root.tagName,
      component_path: root.dataset.devSource || 'danos/static/app.js',
      source_file: root.dataset.devSource || 'danos/static/app.js',
      source_line: null,
      route: location.hash || '#today',
      parent_components: parents.reverse(),
      props_summary: root.dataset.devProps || '',
      entity_context: entityContext,
      dom_summary: sanitizeNode(root),
      css_classes: [...root.classList].filter(value => !value.startsWith('dev-')),
      data_attributes: Object.fromEntries(Object.entries(root.dataset).filter(([key]) => key.startsWith('dev'))),
    };
  }

  function positionLabel(element, name) {
    label?.remove();
    label = document.createElement('div'); label.className = 'dev-selection-label'; label.textContent = name;
    const rect = element.getBoundingClientRect();
    label.style.left = `${Math.max(4, rect.left)}px`; label.style.top = `${Math.max(4, rect.top - 24)}px`;
    document.body.append(label);
  }

  function clearSelection() {
    state.selection?.element.classList.remove('dev-selected');
    state.selection = null; label?.remove(); label = null; render();
  }

  function select(target) {
    clearSelection();
    const element = target.closest('[data-dev-component]') || target;
    const context = componentContext(element);
    state.selection = {element, context}; element.classList.add('dev-selected'); positionLabel(element, context.component_name); render();
  }

  function setEnabled(enabled) {
    state.enabled = enabled; localStorage.setItem(storageKey, String(enabled));
    if (!enabled) clearSelection(); else render();
  }

  function selectionHtml() {
    const context = state.selection?.context;
    return context ? `<dl><dt>Компонент</dt><dd>${escape(context.component_name)}</dd><dt>Источник</dt><dd>${escape(context.source_file)}</dd><dt>Route</dt><dd>${escape(context.route)}</dd><dt>Родители</dt><dd>${escape(context.parent_components.join(' → ') || '—')}</dd></dl><details><summary>Структура DOM (без личных данных)</summary><pre>${escape(context.dom_summary)}</pre></details>` : '<p>Компонент не выбран. Можно отправить общий запрос для текущего экрана.</p>';
  }

  function escape(value = '') { const node = document.createElement('span'); node.textContent = value; return node.innerHTML; }
  async function request(path, options = {}) {
    const response = await fetch(path, {headers: {'Content-Type': 'application/json'}, ...options});
    const data = await response.json(); if (!response.ok) throw new Error(data.detail || 'Ошибка Developer Mode.'); return data;
  }

  async function send() {
    const instruction = sidebar.querySelector('#developer-instruction').value.trim();
    if (!instruction) return;
    const uiContext = state.selection?.context || {route: location.hash || '#today', dom_summary: '[NO_COMPONENT_SELECTED]'};
    sidebar.querySelector('.dev-status').textContent = 'Codex изучает запрос…';
    try {
      const session = state.session
        ? await request(`/dev/sessions/${state.session.id}/message`, {method: 'POST', body: JSON.stringify({instruction})})
        : await request('/dev/sessions', {method: 'POST', body: JSON.stringify({instruction, ui_context: uiContext})});
      state.session = session;
      const result = await request(`/dev/sessions/${session.id}/run`, {method: 'POST'});
      state.session = result; sidebar.querySelector('.dev-status').textContent = result.status === 'changes_ready' ? 'Изменения готовы к preview.' : result.result?.summary || result.status;
      render();
    } catch (error) { sidebar.querySelector('.dev-status').textContent = error.message; }
  }

  async function history() {
    try { return await request('/dev/sessions'); } catch { return []; }
  }

  async function render() {
    toggleButton.textContent = `Developer Mode: ${state.enabled ? 'ON' : 'OFF'}`;
    sidebar.hidden = !state.enabled;
    if (!state.enabled) return;
    const sessions = await history();
    const lifecycle = state.session ? `<section><h3>${escape(state.session.id)}</h3><p>${escape(state.session.status)}</p>${state.session.preview?.url ? `<a href="${escape(state.session.preview.url)}" target="_blank" rel="noreferrer">Открыть preview</a>` : ''}<div><button class="secondary" data-dev-diff>Show diff</button>${state.session.status === 'changes_ready' ? '<button data-dev-accept>Keep changes</button><button class="danger" data-dev-rollback>Rollback</button>' : ''}</div><pre class="dev-diff" hidden></pre></section>` : '';
    sidebar.innerHTML = `<div class="dev-sidebar-head"><h2>Developer Mode</h2><button class="secondary" data-dev-close>Скрыть</button></div><section>${selectionHtml()}</section><label>Что изменить?<textarea id="developer-instruction" placeholder="Опишите изменение по-русски"></textarea></label><div><button data-dev-send>Send to Codex</button><button class="secondary" data-dev-clear>Clear</button></div><p class="dev-status">${escape(state.session?.status || 'Готов к запросу')}</p>${lifecycle}<section><h3>История</h3><ul>${sessions.map(session => `<li><button class="link" data-dev-session="${session.id}">${escape(session.id)} · ${escape(session.selected_component || 'Общий запрос')} · ${escape(session.status)}</button></li>`).join('') || '<li>Пока нет запросов.</li>'}</ul></section>`;
    sidebar.querySelector('[data-dev-close]').onclick = () => setEnabled(false);
    sidebar.querySelector('[data-dev-clear]').onclick = clearSelection;
    sidebar.querySelector('[data-dev-send]').onclick = send;
    sidebar.querySelector('#developer-instruction').addEventListener('keydown', event => { if (event.ctrlKey && event.key === 'Enter') send(); });
    sidebar.querySelectorAll('[data-dev-session]').forEach(button => button.onclick = async () => { state.session = await request(`/dev/sessions/${button.dataset.devSession}`); render(); });
    sidebar.querySelector('[data-dev-diff]')?.addEventListener('click', async () => { const diff = await request(`/dev/sessions/${state.session.id}/diff`); const output = sidebar.querySelector('.dev-diff'); output.hidden = false; output.textContent = `${diff.stat}\n${diff.diff}` || 'Нет изменений.'; });
    sidebar.querySelector('[data-dev-accept]')?.addEventListener('click', async () => { state.session = await request(`/dev/sessions/${state.session.id}/accept`, {method: 'POST'}); render(); });
    sidebar.querySelector('[data-dev-rollback]')?.addEventListener('click', async () => { state.session = await request(`/dev/sessions/${state.session.id}/rollback`, {method: 'POST'}); clearSelection(); render(); });
  }

  function init() {
    toggleButton.onclick = () => setEnabled(!state.enabled);
    window.addEventListener('contextmenu', event => { if (state.enabled && event.ctrlKey) { event.preventDefault(); select(event.target); } });
    window.addEventListener('keydown', event => { if (event.key === 'Escape') clearSelection(); if (event.ctrlKey && event.shiftKey && event.key.toLowerCase() === 'd') { event.preventDefault(); setEnabled(!state.enabled); } });
    render();
  }
  return {init, refresh: render, clearSelection, get enabled() { return state.enabled; }};
})();
window.DeveloperInspector = DeveloperInspector;
DeveloperInspector.init();
