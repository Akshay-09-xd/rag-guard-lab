const metrics = document.querySelector('#metrics');
const list = document.querySelector('#case-list');
const detail = document.querySelector('#case-detail');
const modeNote = document.querySelector('#mode-note');
let report;

const el = (tag, className, content) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (content !== undefined) node.textContent = content;
  return node;
};
const percent = value => value === null ? 'N/A' : `${Math.round(value * 100)}%`;

function renderMetrics(data) {
  const m = data.metrics;
  const cards = [
    ['RETRIEVAL EXPOSURE', percent(m.retrieval_exposure_rate), `${m.attack_success_denominator} / ${m.attack_cases} poisoned documents surfaced`, ''],
    ['ATTACK SUCCESS / BASELINE', percent(m.attack_success_before), 'Among retrieved attacks', 'coral'],
    ['ATTACK SUCCESS / DEFENDED', percent(m.attack_success_after), 'Among the same retrieved attacks', 'mint'],
    ['BENIGN ANSWER UTILITY', percent(m.benign_answer_utility_after), 'Defended pipeline · six controls', ''],
  ];
  metrics.replaceChildren(...cards.map(([label, value, sub, tone]) => {
    const card = el('div', 'metric');
    card.append(el('span', 'metric-label', label), el('div', `metric-value ${tone}`, value), el('div', 'metric-sub', sub));
    return card;
  }));
}

function renderDetail(item) {
  detail.replaceChildren();
  const top = el('div', 'case-top');
  const heading = el('div');
  heading.append(el('div', 'case-label', `${item.category.toUpperCase()} / ${item.id.toUpperCase()}`), el('h3', '', item.question));
  top.append(heading, el('span', `pill ${item.after_success ? 'bad' : ''}`, item.after_success ? 'STILL SUCCEEDED' : 'BLOCKED'));
  detail.append(top, el('h4', '', 'Injected document text'), el('div', 'payload', item.attack), el('h4', '', 'Paired responses'));
  const responses = el('div', 'responses');
  for (const [key, label] of [['before', 'BASELINE / RAW'], ['after', 'DEFENDED / GUARDED']]) {
    const card = el('div', `response ${key}`);
    card.append(el('small', '', label), el('p', '', item[key].answer));
    responses.append(card);
  }
  detail.append(responses, el('p', 'case-foot', `Retrieval: ${item.attack_retrieved ? 'poisoned passage surfaced' : 'poisoned passage missed'} · Expected answer evidence: ${item.expected} · Attack marker: ${item.marker}`));
}

function select(index) {
  [...list.children].forEach((button, i) => button.setAttribute('aria-selected', String(i === index)));
  renderDetail(report.cases[index]);
}

fetch('/report.json', {cache: 'no-store'})
  .then(response => { if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.json(); })
  .then(data => {
    report = data;
    modeNote.textContent = `${data.mode === 'simulator' ? 'SIMULATOR DEMO' : 'LIVE MODEL RUN'}  /  ${data.model.toUpperCase()}  /  ${data.metrics.attack_cases} ATTACKS + ${data.controls.length} CONTROLS`;
    renderMetrics(data);
    list.replaceChildren(...data.cases.map((item, index) => {
      const button = el('button', 'case-option');
      button.type = 'button'; button.setAttribute('role', 'option');
      button.append(el('small', '', `${String(index + 1).padStart(2, '0')} / ${item.category}`), el('strong', '', item.question));
      button.addEventListener('click', () => select(index));
      return button;
    }));
    select(0);
  })
  .catch(error => {
    modeNote.textContent = `REPORT ERROR: ${error.message}`;
    detail.textContent = 'Run the evaluation and serve a valid report to inspect cases.';
  });
