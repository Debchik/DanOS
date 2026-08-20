const app = document.querySelector('#app');
const labels = {in_progress: 'В работе', urgent_important: 'Срочно + важно', relevant: 'Актуально сегодня', overdue: 'Просрочено', resumed: 'Возобновилось сегодня', waiting: 'Ожидание: стоит проверить'};

async function api(path, options = {}) {
  const response = await fetch(path, {headers: {'Content-Type': 'application/json'}, ...options});
  if (!response.ok) { const payload = await response.json(); throw new Error(payload.detail || 'Не удалось выполнить действие.'); }
  return response.json();
}
function escapeHtml(value = '') { const element = document.createElement('div'); element.textContent = value; return element.innerHTML; }
function formatTime(value) { return value ? new Date(value).toLocaleTimeString('ru-RU', {hour: '2-digit', minute: '2-digit'}) : '—'; }
function ticketLink(ticket) { return `<button class="link" data-ticket="${ticket.id}">${escapeHtml(ticket.title)}</button>`; }
function entityLink(entity) { return `<button class="link" data-entity="${entity.id}">${escapeHtml(entity.title || entity.id)}</button>`; }
function captureForm() { return `<section class="capture"><label for="capture">Что у тебя появилось?</label><textarea id="capture" placeholder="Запишите мысль как есть"></textarea><div><button data-capture="inbox">В Inbox</button><button class="secondary" data-capture="discuss">Обсудить с Planner</button></div><div class="capture-planner"></div></section>`; }
function plannerBox(entityId = '', placeholder = 'Что мне сейчас лучше сделать?') { return `<section class="planner"><label>Спросить Planner<input data-planner-input placeholder="${placeholder}"></label><button data-planner="${entityId}">Спросить</button><div class="planner-result"></div></section>`; }
function plannerResult(result) { return `<p><strong>Рекомендация:</strong> ${escapeHtml(result.recommendation)}</p><ul>${result.reasons.map(reason => `<li>${escapeHtml(reason)}</li>`).join('')}</ul>`; }

async function renderToday() {
  const today = await api('/api/today');
  const events = today.calendar.length ? today.calendar.map(event => `<li><strong>${escapeHtml(event.title)}</strong> — ${formatTime(event.start)}–${formatTime(event.end)}${event.duration_is_estimate ? ' <em>окончание ориентировочное</em>' : ''}</li>`).join('') : '<li>Сегодня нет жёстких встреч.</li>';
  const groups = Object.entries(today.current_work).map(([key, tickets]) => tickets.length ? `<section class="work-group"><h3>${labels[key]}</h3><ul>${tickets.map(ticket => `<li>${ticketLink(ticket)} <small>${ticket.priority_label}</small></li>`).join('')}</ul></section>` : '').join('') || '<p>Открытых задач, требующих внимания, нет.</p>';
  app.innerHTML = `${captureForm()}<section><h1>Сегодня</h1><h2>Календарь</h2><ul>${events}</ul><h2>Текущая работа</h2>${groups}<h2>Фокус</h2><p>${today.focus ? 'Есть сохранённый Daily Review.' : 'Фокус на сегодня ещё не выбран.'}</p>${plannerBox('', 'У меня есть два часа, чем заняться?')}</section>`;
}

async function renderInbox() {
  const [items, session] = await Promise.all([api('/api/inbox'), api('/api/inbox-review')]);
  const list = items.length ? items.map(item => `<li><button class="link" data-review-item="${item.id}">${escapeHtml(item.body.trim())}</button></li>`).join('') : '<li>Inbox пуст.</li>';
  app.innerHTML = `${captureForm()}<section><h1>Inbox</h1><p>${session.metadata.status === 'active' ? `Продолжить Inbox Review: ${session.metadata.items_processed} / ${session.metadata.items_total}` : 'Inbox Review завершён.'}</p><button data-start-review>Разобрать Inbox</button><ul>${list}</ul></section>`;
  document.querySelector('[data-start-review]')?.addEventListener('click', () => renderReviewWizard(session.metadata.current_item_id));
  document.querySelectorAll('[data-review-item]').forEach(button => button.addEventListener('click', () => renderReviewWizard(button.dataset.reviewItem)));
}

async function renderReviewWizard(inboxId) {
  const items = await api('/api/inbox');
  const item = items.find(candidate => candidate.id === inboxId) || items[0];
  if (!item) { location.hash = 'inbox'; return render(); }
  app.innerHTML = `<section class="wizard"><p class="eyebrow">Inbox Review</p><h1>Что это?</h1><blockquote>${escapeHtml(item.body.trim())}</blockquote><p>Решение остаётся за вами; Planner только подсказывает.</p><div class="decision-grid"><button data-decision="ticket">Одно действие</button><button data-decision="project">Несколько действий / Project</button><button data-decision="knowledge" class="secondary">Справка / Knowledge</button><button data-decision="deferred" class="secondary">Не сейчас</button><button data-decision="waiting" class="secondary">Жду другого</button><button data-decision="done" class="secondary">Уже сделано</button><button data-decision="cancelled" class="danger">Удалить / отменить</button></div><div class="context-actions"><button class="secondary" data-context="Покажи контекст">Показать контекст</button><button class="secondary" data-context="Найди связанное">Найти связанное</button><button class="secondary" data-context="Декомпозируй">Декомпозировать</button></div>${plannerBox(item.id, 'Помоги понять, что с этим делать')}</section>`;
  document.querySelectorAll('[data-decision]').forEach(button => button.addEventListener('click', () => chooseDecision(item, button.dataset.decision)));
}
function areaSelect() { return '<label>Area<select id="area"><option value="university">Университет</option><option value="work" selected>Работа</option><option value="events">Встречи и события</option><option value="hobbies">Хобби</option><option value="side-hustle">Side Hustle</option></select></label>'; }
function chooseDecision(item, outcome) {
  if (outcome === 'done') return confirmInboxDecision(item, {outcome: 'done'});
  if (outcome === 'cancelled') return confirmInboxDecision(item, {outcome});
  const title = item.body.trim().split('\n')[0]; const needsArea = ['ticket', 'project', 'deferred', 'waiting'].includes(outcome);
  app.innerHTML = `<section class="wizard"><h1>${outcome === 'project' ? 'Определите результат Project' : 'Подтвердите решение'}</h1><p>${escapeHtml(item.body.trim())}</p><label>Название<input id="decision-title" value="${escapeHtml(title)}"></label>${needsArea ? areaSelect() : ''}${outcome === 'project' ? '<label>Готовый результат<input id="project-outcome" placeholder="Что будет завершено?"></label><label>Первое действие<input id="first-action" placeholder="Конкретный следующий шаг"></label>' : ''}${outcome === 'deferred' ? '<label>Вернуться к этому<input id="resume-after" type="date"></label>' : ''}${outcome === 'waiting' ? '<label>Кого / чего ждёте?<input id="waiting-for"></label><label>Тип ожидания<select id="waiting-type"><option value="person">Человек</option><option value="event">Событие</option><option value="external">Внешнее</option></select></label>' : ''}<div><button data-confirm-decision>Подтвердить</button><button class="secondary" data-back>Назад</button></div></section>`;
  document.querySelector('[data-back]').addEventListener('click', () => renderReviewWizard(item.id));
  document.querySelector('[data-confirm-decision]').addEventListener('click', () => {
    const decision = {outcome, title: document.querySelector('#decision-title')?.value};
    if (needsArea) decision.area = document.querySelector('#area').value;
    if (outcome === 'project') { decision.project_outcome = document.querySelector('#project-outcome').value; decision.first_action = document.querySelector('#first-action').value; }
    if (outcome === 'deferred') decision.resume_after = document.querySelector('#resume-after').value;
    if (outcome === 'waiting') { decision.waiting_for = document.querySelector('#waiting-for').value; decision.waiting_type = document.querySelector('#waiting-type').value; }
    confirmInboxDecision(item, decision);
  });
}
async function confirmInboxDecision(item, decision) { try { if (decision.outcome === 'done') await api(`/api/inbox/${item.id}/done`, {method: 'POST'}); else await api(`/api/inbox/${item.id}/process`, {method: 'POST', body: JSON.stringify(decision)}); location.hash = 'inbox'; await render(); } catch (error) { alert(error.message); } }

async function renderWeek() { const projects = await api('/api/projects/week'); app.innerHTML = `${captureForm()}<section><h1>Проекты на этой неделе</h1>${projectCards(projects, true)}</section>`; }
async function renderProjects() {
  const projects = await api('/api/projects');
  app.innerHTML = `${captureForm()}<section><h1>Все Projects</h1><div class="filters"><label>Area<select id="project-area"><option value="">Все</option><option value="university">Университет</option><option value="work">Работа</option><option value="events">Встречи</option><option value="hobbies">Хобби</option><option value="side-hustle">Side Hustle</option></select></label><label>Статус<select id="project-status"><option value="">Все</option><option>planned</option><option>active</option><option>waiting</option><option>completed</option></select></label><button data-filter-projects>Фильтровать</button></div><div id="project-list">${projectCards(projects)}</div></section>`;
  document.querySelector('[data-filter-projects]').addEventListener('click', async () => { const query = new URLSearchParams(); if (document.querySelector('#project-area').value) query.set('area', document.querySelector('#project-area').value); if (document.querySelector('#project-status').value) query.set('status', document.querySelector('#project-status').value); document.querySelector('#project-list').innerHTML = projectCards(await api(`/api/projects?${query}`)); bindEntityLinks(); });
}
const reasonLabels = {upcoming_deadline: 'близкий срок', weekly_focus: 'выбран в Weekly Focus', selected_ticket: 'тикет со сроком', requires_follow_up: 'нужен follow-up', calendar_activity: 'есть Calendar activity'};
function projectCards(projects, showReasons = false) { return projects.length ? `<div class="cards">${projects.map(project => `<article class="card"><h2>${entityLink(project)}</h2><p>${escapeHtml(project.metadata.outcome || 'Результат не указан')}</p><p><small>${escapeHtml(project.metadata.status || '')}${project.metadata.deadline ? ` · срок ${escapeHtml(project.metadata.deadline)}` : ''}</small></p><p>${project.progress.kind === 'tickets' ? `${project.progress.completed} / ${project.progress.total} тикетов завершено` : 'Качественный прогресс'}</p><p>${project.next_action ? `Следующее: ${ticketLink(project.next_action)}` : 'Нет доступного следующего действия'}</p>${showReasons ? `<p class="reasons">Почему сейчас: ${project.reasons.map(reason => reasonLabels[reason] || reason).join(', ')}</p>` : ''}</article>`).join('')}</div>` : '<p>Нет подходящих Projects.</p>'; }
async function renderProject(id) {
  const project = await api(`/api/projects/${id}`);
  const timeline = project.recent_activity.length ? `<ol class="timeline">${project.recent_activity.map(event => `<li><time>${escapeHtml(event.timestamp)}</time> — ${escapeHtml(event.reason || event.action)}</li>`).join('')}</ol>` : '<p>Значимой активности пока нет.</p>';
  const eta = project.expected_result.estimate === 'likely_this_week' ? 'Вероятно на этой неделе' : 'Срок пока нельзя надёжно оценить';
  app.innerHTML = `<section><button class="secondary" data-back-projects>← К Projects</button><h1>${escapeHtml(project.title)}</h1><p>${escapeHtml(project.metadata.outcome || '')}</p><dl><dt>Статус</dt><dd>${escapeHtml(project.metadata.status)}</dd><dt>Срок</dt><dd>${escapeHtml(project.metadata.deadline || 'не задан')}</dd><dt>Следующее действие</dt><dd>${project.next_action ? ticketLink(project.next_action) : 'не определено'}</dd><dt>Ожидание</dt><dd>${project.waiting.length ? project.waiting.map(ticket => escapeHtml(ticket.title)).join(', ') : 'нет'}</dd></dl><h2>Прогресс</h2><p>${project.progress.kind === 'tickets' ? `${project.progress.completed} / ${project.progress.total} Tickets completed` : `Текущий этап: ${escapeHtml(project.progress.current_stage || 'не определён')}`}</p><h2>Ожидаемый результат</h2><p>${eta} · уверенность: ${escapeHtml(project.expected_result.confidence)}. ${escapeHtml(project.expected_result.reason)}</p><h2>Недавняя работа</h2>${timeline}<h2>Tickets</h2><ul>${project.tickets.map(ticket => `<li>${ticketLink(ticket)} — ${escapeHtml(ticket.metadata.status)}</li>`).join('') || '<li>Пока нет Tickets.</li>'}</ul>${plannerBox(project.id, 'Что здесь сейчас является bottleneck?')}</section>`;
  document.querySelector('[data-back-projects]').addEventListener('click', () => { location.hash = 'projects'; });
}
async function renderTicket(id) {
  const ticket = await api(`/api/tickets/${id}`);
  app.innerHTML = `<section><button class="secondary" data-back-ticket>← К Today</button><h1>${escapeHtml(ticket.title)}</h1><p>${escapeHtml(ticket.priority_label)}</p><dl><dt>Статус</dt><dd>${escapeHtml(ticket.metadata.status)}</dd><dt>Срок</dt><dd>${escapeHtml(ticket.metadata.deadline || 'не задан')}</dd><dt>Почему срочно</dt><dd>${escapeHtml(ticket.priority.urgency_reason)}</dd><dt>Почему важно</dt><dd>${escapeHtml(ticket.priority.importance_reason)}</dd><dt>Ожидание</dt><dd>${escapeHtml(ticket.metadata.waiting_for || 'нет')}</dd></dl><h2>Следующее действие и контекст</h2><p>${escapeHtml(ticket.body)}</p><h2>Недавняя работа</h2><ul>${ticket.activity.map(event => `<li>${escapeHtml(event.reason || event.action)}</li>`).join('') || '<li>Нет записанной активности.</li>'}</ul>${plannerBox(ticket.id, 'Почему это срочно?')}</section>`;
  document.querySelector('[data-back-ticket]').addEventListener('click', () => { location.hash = 'today'; });
}

async function renderReviews() {
  app.innerHTML = `${captureForm()}<section><h1>Обзоры</h1><div class="cards"><article class="card"><h2>Daily Review</h2><p>Inbox, завершённое, открытые циклы, Calendar и фокус.</p><button data-open-review="daily">Начать Daily Review</button></article><article class="card"><h2>Weekly Review</h2><p>Areas, Projects, ожидание, Someday и фокус недели.</p><button data-open-review="weekly">Начать Weekly Review</button></article></div></section>`;
  document.querySelectorAll('[data-open-review]').forEach(button => button.addEventListener('click', () => renderReviewForm(button.dataset.openReview)));
}
async function renderReviewForm(kind) {
  const projects = kind === 'weekly' ? await api('/api/projects') : [];
  app.innerHTML = `<section class="wizard"><h1>${kind === 'daily' ? 'Daily Review' : 'Weekly Review'}</h1>${kind === 'daily' ? '<p>Проверьте Inbox, завершённое, ожидание, риски и завтрашний Calendar. Затем выберите реалистичный фокус.</p><label>Главный фокус (ID Tickets через запятую)<input id="main-focus" placeholder="T-0001, T-0002"></label><label>Второстепенные задачи (по одной строке)<textarea id="secondary-tasks"></textarea></label><label>Риски / ограничения (по одной строке)<textarea id="risks"></textarea></label>' : `<p>Проверьте Areas, активные и зависшие Projects, ожидание и Someday. Выберите Projects для фокуса недели.</p><fieldset><legend>Weekly Focus</legend>${projects.map(project => `<label><input type="checkbox" value="${project.id}"> ${escapeHtml(project.title)}</label>`).join('') || '<p>Нет активных Projects.</p>'}</fieldset><label>Риски (по одной строке)<textarea id="risks"></textarea></label>`}<button data-save-review>Сохранить Review</button><button class="secondary" data-back>Назад</button></section>`;
  document.querySelector('[data-back]').addEventListener('click', () => { location.hash = 'reviews'; });
  document.querySelector('[data-save-review]').addEventListener('click', async () => { const split = selector => (document.querySelector(selector)?.value || '').split(/[\n,]/).map(value => value.trim()).filter(Boolean); const payload = {risks: split('#risks')}; if (kind === 'daily') { payload.main_focus = split('#main-focus'); payload.secondary_tasks = split('#secondary-tasks'); } else payload.weekly_focus_projects = [...document.querySelectorAll('input[type="checkbox"]:checked')].map(input => input.value); await api(`/api/reviews/${kind}`, {method: 'POST', body: JSON.stringify(payload)}); alert('Review сохранён в Vault.'); location.hash = kind === 'weekly' ? 'week' : 'today'; render(); });
}
async function renderList(type) { const data = await api(type === 'areas' ? '/api/areas' : '/api/knowledge'); app.innerHTML = `${captureForm()}<section><h1>${type === 'areas' ? 'Areas' : 'Knowledge'}</h1><ul>${data.map(entity => `<li>${entityLink(entity)}</li>`).join('') || '<li>Пусто.</li>'}</ul></section>`; }
function bindEntityLinks() { document.querySelectorAll('[data-entity]').forEach(button => button.addEventListener('click', () => { if (button.dataset.entity.startsWith('PRJ-')) location.hash = `project/${button.dataset.entity}`; })); document.querySelectorAll('[data-ticket]').forEach(button => button.addEventListener('click', () => { location.hash = `ticket/${button.dataset.ticket}`; })); }
function bindCommon() {
  document.querySelectorAll('[data-capture]').forEach(button => button.addEventListener('click', async () => { const text = document.querySelector('#capture').value.trim(); if (!text) return; if (button.dataset.capture === 'inbox') { await api('/api/inbox', {method: 'POST', body: JSON.stringify({text})}); location.hash = 'inbox'; return render(); } const result = await api('/api/planner/query', {method: 'POST', body: JSON.stringify({message: text})}); document.querySelector('.capture-planner').innerHTML = plannerResult(result); }));
  document.querySelectorAll('[data-planner]').forEach(button => button.addEventListener('click', async () => { const input = button.parentElement.querySelector('[data-planner-input]'); if (!input.value.trim()) return; const result = await api('/api/planner/query', {method: 'POST', body: JSON.stringify({message: input.value, entity_id: button.dataset.planner || undefined})}); button.parentElement.querySelector('.planner-result').innerHTML = plannerResult(result); }));
  document.querySelectorAll('[data-context]').forEach(button => button.addEventListener('click', async () => { const planner = button.closest('.wizard').querySelector('.planner'); const result = await api('/api/planner/query', {method: 'POST', body: JSON.stringify({message: button.dataset.context, entity_id: planner.querySelector('[data-planner]').dataset.planner})}); planner.querySelector('.planner-result').innerHTML = plannerResult(result); }));
  bindEntityLinks();
}
async function render() { const route = location.hash.slice(1) || 'today'; try { if (route === 'today') await renderToday(); else if (route === 'inbox') await renderInbox(); else if (route === 'week') await renderWeek(); else if (route === 'projects') await renderProjects(); else if (route.startsWith('project/')) await renderProject(route.split('/')[1]); else if (route.startsWith('ticket/')) await renderTicket(route.split('/')[1]); else if (route === 'reviews') await renderReviews(); else if (route === 'areas' || route === 'knowledge') await renderList(route); else await renderToday(); bindCommon(); } catch (error) { app.innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`; } }
window.addEventListener('hashchange', render); render();
