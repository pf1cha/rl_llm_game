import { officeSVG, robotArt } from './office.js?v=4';
import { replayViewer } from './replays.js';

const $ = (selector) => document.querySelector(selector);
const escape = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const number = (value) => Number(value || 0).toFixed(2);
const icons = {
  office: `<rect x="3" y="3" width="7" height="7" rx="1" /><rect
      x="14"
      y="3"
      width="7"
      height="7"
      rx="1" /><rect x="3" y="14" width="7" height="7" rx="1" /><rect
      x="14"
      y="14"
      width="7"
      height="7"
      rx="1" />`,
  battle: `<path
    d="m4 3 13 13M3 3l1 6 5-5-6-1Zm17 0L7 16m14-13-1 6-5-5 6-1Z
       M3 17l4 4m10-4 4 4M7 17l-4 4m14-4 4 4" />`,
  trophy: `<path
    d="M7 3h10v7a5 5 0 0 1-10 0V3Zm0 2H3v3a4 4 0 0 0 4 4
       m10-7h4v3a4 4 0 0 1-4 4M12 15v6m-4 0h8" />`,
  history: '<path d="M3 11a9 9 0 1 1 3 8M3 5v6h6m3-5v6l4 2"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  play: '<path d="m8 4 12 8-12 8V4Z"/>',
  pause: '<path d="M8 5v14M16 5v14"/>',
  step: '<path d="m5 5 10 7-10 7V5Zm13 0v14"/>',
  arrow: '<path d="M5 12h14m-6-6 6 6-6 6"/>',
  mail: `<rect x="3" y="5" width="18" height="14" rx="3" /><path
      d="m3 6 9 7 9-7" />`,
  coffee: `<path
    d="M4 8h12v9a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3V8Zm12 1h2a3 3 0 0 1 0 6h-2M7 2v3m5-3v3" />`,
  clean: `<path d="m14 3-5 10m-3-1 7 3-3 7-8-4 4-6Zm12-4v5m-2-2h4" />`,
  repair: `<path
    d="M21 3a6 6 0 0 1-8 8L5 20a2 2 0 0 1-3-3l9-8a6 6 0 0 1 8-8l-4 4 3 3 3-5Z" />`,
  battery: `<rect x="2" y="6" width="18" height="12" rx="3" /><path
      d="M23 10v4M6 9v6m4-6v6m4-6v6" />`,
  close: '<path d="m6 6 12 12M6 18 18 6"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  info: `<circle cx="12" cy="12" r="9" /><path d="M12 11v6m0-11v1" />`,
};
const icon = (name) =>
  `<svg
    class="icon"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.7"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true">
    ${icons[name] || icons.office}
  </svg>`;
const taskIcon = (kind) =>
  icon({ delivery: 'mail', clean: 'clean', repair: 'repair', coffee: 'coffee' }[kind]);
let office,
  models = [],
  run = null,
  page = 'office',
  playing = false,
  speed = 2;
let currentRequest = null,
  leaderboard = [],
  history = [],
  modelResults = [],
  selectedModel = null;
let sidebarCollapsed = localStorage.getItem('tango-sidebar') === 'collapsed';
let toastTimeout;
let viewer;

async function api(path, body) {
  const response = await fetch(
    `/api${path}`,
    body === undefined
      ? {}
      : {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        },
  );
  if (!response.ok) {
    const data = await response
      .json()
      .catch(() => ({ detail: 'The server could not complete this request.' }));
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : 'Please check the values and try again.',
    );
  }
  return response.json();
}

function toast(text) {
  $('#toast').textContent = text;
  $('#toast').classList.add('visible');
  clearTimeout(toastTimeout);
  toastTimeout = setTimeout(() => $('#toast').classList.remove('visible'), 4500);
}

const pageNames = {
  office: 'Live office',
  battle: 'Head to head',
  leaderboard: 'Leaderboard',
  history: 'Run archive',
  replays: 'Replays',
};

function shell() {
  $('#app').innerHTML = `<div
    class="app-shell ${sidebarCollapsed ? 'collapsed' : ''}">
    <aside class="sidebar">
      <a href="#office" class="brand" aria-label="Tango home"
        ><img src="/assets/favicon.svg" alt="" /><span
          >Tango<span class="brand-sub">ROBOT INTERN ARENA</span></span></a>
      <div class="workspace">
        <span class="workspace-dot"></span><span>The little blue office</span><span class="version"
          >${escape(office.version.match(/v\d+$/)?.[0] || 'office')}</span>
      </div>
      <span class="nav-label">WORKSPACE</span>
      <nav aria-label="Main navigation">
        ${[
          ['office', 'office', 'Live office'],
          ['battle', 'battle', 'Head to head'],
          ['leaderboard', 'trophy', 'Leaderboard'],
          ['history', 'history', 'Run archive'],
          ['replays', 'play', 'Replays'],
        ]
          .map(
            ([id, ico, label]) =>
              `<button
                class="nav-item ${page === id ? 'active' : ''}"
                data-nav="${id}"
                title="${label}">
                ${icon(ico)}<span>${label}</span>
                ${id === 'office' ? '<i class="nav-live"></i>' : ''}
              </button>`,
          )
          .join('')}
      </nav>
      <div class="sidebar-bottom">
        <div class="intern-note">
          <span class="mini-robot"
            ><svg viewBox="-35 -70 70 85">${robotArt()}</svg></span>
          <p>Small wheels.<br /><strong>Big intern energy.</strong></p>
        </div>
        <button class="nav-item" data-action="help" title="How to play">
          ${icon('info')}<span>How it works</span>
        </button>
        <div class="connection">
          <span class="connection-dot">
          </span>
          <span id="connection-label">Local arena connected</span>
        </div>
      </div>
    </aside>
    <div class="main-shell">
      <header class="topbar">
        <div class="breadcrumb">
          <button
            class="icon-button"
            data-action="sidebar"
            aria-label="${sidebarCollapsed ? 'Expand' : 'Collapse'} sidebar"
            aria-expanded="${!sidebarCollapsed}">
            ${icon('menu')}</button><span>Workspace</span><b>/</b><strong
            >${pageNames[page]}</strong>
        </div>
        <div class="topbar-right">
          <span class="environment-tag">
          <span>
          </span> Office 10 × 10</span>
          <button class="button primary small" data-action="setup">
            ${icon('plus')} New run</button><span class="avatar" title="Local workspace">Y</span>
        </div>
      </header>
      <main id="page"></main>
      <footer>
        <span>TANGO / OFFICE BENCHMARK</span>
        <span>Built for curious minds and tiny orange robots.</span>
        <span>ENV ${escape(office.version)}</span>
      </footer>
    </div>
  </div>`;
  renderPage();
}

function renderPage() {
  if (page === 'office' || page === 'battle') renderLive();
  else if (page === 'leaderboard') renderLeaderboard();
  else if (page === 'replays') viewer.mount($('#page'));
  else renderHistory();
}
function patchPage(markup) {
  const template = document.createElement('template');
  template.innerHTML = markup;
  function patch(parent, freshParent) {
    const freshChildren = [...freshParent.childNodes];
    for (let i = 0; i < freshChildren.length; i++) {
      const fresh = freshChildren[i],
        old = parent.childNodes[i];
      if (!old) {
        parent.append(fresh.cloneNode(true));
        continue;
      }
      if (old.nodeType !== fresh.nodeType || old.nodeName !== fresh.nodeName) {
        old.replaceWith(fresh.cloneNode(true));
        continue;
      }
      if (old.nodeType === Node.TEXT_NODE) {
        if (old.textContent !== fresh.textContent) old.textContent = fresh.textContent;
        continue;
      }
      if (old.nodeType !== Node.ELEMENT_NODE) continue;
      for (const attr of [...old.attributes])
        if (!fresh.hasAttribute(attr.name)) old.removeAttribute(attr.name);
      for (const attr of [...fresh.attributes])
        if (old.getAttribute(attr.name) !== attr.value)
          old.setAttribute(attr.name, attr.value);
      patch(old, fresh);
    }
    while (parent.childNodes.length > freshChildren.length) parent.lastChild.remove();
  }
  patch($('#page'), template.content);
}

function heading(eyebrow, title, subtitle, side = '') {
  return `<div class="page-heading">
    <div>
      <div class="eyebrow">${eyebrow}</div>
      <h1>${title}</h1>
      <p>${subtitle}</p>
    </div>
    ${side}
  </div>`;
}

const statusLabels = {
  ready: 'Ready when you are',
  running: 'Shift in progress',
  paused: 'Taking a breather',
  completed: 'Shift complete',
  stopped: 'Shift stopped',
  error: 'Inference interrupted',
  interrupted: 'Server restarted',
};

function statusChip() {
  const status = run?.status || 'ready';
  return `<span class="status-chip ${status}"
    ><i></i>${statusLabels[status] || status}</span>`;
}

function runControls() {
  const live = run && ['running', 'paused'].includes(run.status);
  if (live && waitingForHuman(run)) {
    const paused = run.status === 'paused';
    return `<div class="run-controls">
      <button class="button secondary small" data-action="toggle">
        ${paused ? 'Resume' : 'Pause'}</button>
      <button class="text-button stop" data-action="stop">Stop</button>
    </div>`;
  }
  const speedButtons = [1, 2, 5]
    .map(
      (s) =>
        `<button
          data-speed="${s}"
          class="${speed === s ? 'selected' : ''}"
          aria-pressed="${speed === s}">
          ${s}×
        </button>`,
    )
    .join('');
  return `<div class="run-controls">
    <div class="seed-pill">SEED <strong>${run?.config.seed ?? '—'}</strong></div>
    <div class="segmented" role="group" aria-label="Simulation speed">
      ${speedButtons}
    </div>
    <button
      class="icon-button control"
      data-action="toggle"
      title="${playing ? 'Pause' : 'Resume'}"
      aria-label="${playing ? 'Pause' : 'Resume'} simulation"
      ${live ? '' : 'disabled'}>
      ${icon(playing ? 'pause' : 'play')}</button><button
      class="icon-button control"
      data-action="step"
      title="Pause and advance one tick"
      aria-label="Advance one tick"
      ${live && !waitingForHuman(run) ? '' : 'disabled'}>
      ${icon('step')}</button>
      <button class="text-button stop" data-action="stop" ${live ? '' : 'disabled'}>
      Stop
    </button>
  </div>`;
}

function waitingForHuman(shift) {
  return shift?.players[0]?.model_id === 'human' && !shift.players[0].state.done;
}

const humanMoves = [
  ['North', 'W / ↑'], ['East', 'D / →'], ['South', 'S / ↓'], ['West', 'A / ←'],
  ['Interact', 'E'], ['Charge', 'C'], ['Wait', '.'], ['Return item', 'R'],
];

function humanControls(shift) {
  if (!waitingForHuman(shift) || !['running', 'paused'].includes(shift.status)) return '';
  const state = shift.players[0].state;
  const held = state.jobs.find(job => job.id === state.inventory);
  const buttons = humanMoves.map(([label, key], action) =>
    `<button class="button secondary small" data-human="${action}"
      ${shift.status === 'paused' ? 'disabled' : ''}>${label} <kbd>${key}</kbd></button>`
  ).join('');
  return `<section class="human-console">
    <div><h2>Your turn · Tango</h2>
      <p>Position [${state.position}] · Charger [${office.charger}] ·
        ${held ? `Carrying ${escape(held.item)} to [${held.destination}]` : 'Empty inventory'}</p>
      <p>North decreases the row. Each action gives Mango one turn.</p>
      <div class="human-actions">${buttons}</div></div>
    ${taskPanel(shift.players[0], shift)}</section>`;
}

function totalTasks(player, activeRun) {
  return activeRun.config.mode === 'manual'
    ? player.state.released
    : activeRun.config.task_count;
}

function finishNotice(player, activeRun) {
  if (!player?.state.done) return '';
  const { state } = player;
  const reason =
    {
      success: 'All tasks completed',
      battery_empty: 'Battery ran out',
      time_limit: 'The shift time limit was reached',
      tasks_resolved: 'The remaining tasks missed their deadlines',
    }[state.reason] || 'The simulation ended';
  const reasonIcon =
    { success: 'check', battery_empty: 'battery' }[state.reason] || 'info';
  const otherStillRunning =
    activeRun.config.mode === 'battle' &&
    activeRun.status === 'running' &&
    activeRun.players.some((other) => !other.state.done);
  return `<div
    class="finish-notice ${state.reason === 'success' ? 'success' : ''}"
    role="status">
    <span class="finish-icon">${icon(reasonIcon)}</span>
    <div>
      <strong>${escape(player.robot_name)} finished at tick ${state.tick}</strong>
      <p>
        ${reason}. ${state.completed} of ${totalTasks(player, activeRun)} tasks
        completed.${otherStillRunning ? ' The other robot is still playing.' : ''}
      </p>
    </div>
  </div>`;
}

function battleResult(activeRun) {
  if (
    activeRun?.status !== 'completed' ||
    activeRun.config.mode !== 'battle' ||
    !activeRun.players.every((player) => player.state.done)
  )
    return '';
  const [left, right] = activeRun.players;
  const difference =
    Math.round(left.state.score * 10000) - Math.round(right.state.score * 10000);
  const title =
    difference === 0
      ? 'Battle finished in a tie'
      : `${escape(difference > 0 ? left.robot_name : right.robot_name)} wins on score`;
  const finalScores = activeRun.players
    .map(
      (player) =>
        `<p>
          <strong>${escape(player.robot_name)} · ${number(player.state.score)}
            pts</strong><span>${player.state.completed}/${totalTasks(player, activeRun)}
            tasks</span>
        </p>`,
    )
    .join('');
  return `<section
    class="battle-result"
    aria-label="Battle result"
    role="status">
    <div>
      <span class="eyebrow">BATTLE COMPLETE</span>
      <h2>${title}</h2>
    </div>
    <div class="battle-final-scores">
      ${finalScores}
    </div>
  </section>`;
}

function renderLive() {
  const battle = page === 'battle';
  const matching =
    run && (battle ? run.config.mode === 'battle' : run.config.mode !== 'battle');
  const players = matching ? run.players : [];
  const main = players[0];
  const activeRun = matching ? run : null;
  const title = battle
    ? 'A little friendly competition.'
    : 'Meet your new favorite intern.';
  const intro = battle
    ? 'Same office. Same tasks. Two very different ways to get the job done.'
    : 'Put an agent in charge. See how Tango handles the office.';
  const modeLabels = {
    automatic: 'Generated tasks',
    manual: 'You make the tasks',
    battle: 'Shared task schedule',
  };
  const modeLabel =
    modeLabels[activeRun?.config.mode] || 'Your next experiment starts here';
  let cargoLabel = 'Beep. Ready to help.';
  if (main?.state.done) cargoLabel = 'Clocked out ✓';
  else if (main?.state.inventory != null) cargoLabel = 'Precious cargo on board';
  const status = matching
    ? statusChip()
    : `<span class="status-chip ready"
        ><i></i>Ready when you are</span>`;
  const controls = matching
    ? runControls()
    : `<button class="button secondary small" data-action="setup">
        ${icon('play')} Set up ${battle ? 'battle' : 'simulation'}
      </button>`;
  const errorBanner = activeRun?.error
    ? `<div class="error-banner" role="alert">
        ${escape(activeRun.error)} Results from interrupted inference are excluded
        from the leaderboard.
      </div>`
    : '';
  const markup =
    heading(
      battle ? 'THE ARENA' : 'THE LIVE OFFICE',
      title,
      intro,
      `<div class="heading-badge">
        ${icon(battle ? 'battle' : 'office')}
        ${battle ? 'FAIR PLAY, BY DESIGN' : 'SMALL ROBOT. BIG RESPONSIBILITY.'}
      </div>`,
    ) +
    `<div class="simulation-toolbar">
        <div class="toolbar-left">
          ${status}<span
            class="toolbar-divider"></span><span class="mode-label">${modeLabel}</span>
        </div>
        ${controls}
      </div>
      ${errorBanner}
      ${battle ? battleResult(activeRun) : ''}
      <div class="${battle ? 'battle-layout' : 'live-layout'}">
        ${
          battle
            ? renderBattle(players, activeRun)
            : ` <section class="office-card">
                  <div class="office-card-top">
                    <span>
                    <i class="tiny-dot">
                    </i> THE LITTLE BLUE OFFICE</span>
                    <span>ISOMETRIC VIEW <b>↗</b>
                    </span>
                  </div>
                  ${finishNotice(main, activeRun)}
                  <div class="office-stage">
                    ${officeSVG(office, main?.state)}
                    <div class="office-top-label">
                      ${icon('office')} FIXED LAYOUT · 100 TILES
                    </div>
                    <div class="office-bottom-label">
                      <span class="live-dot"></span>
                      ${main ? escape(main.name) : 'Tango is waiting for an assignment'}
                    </div>
                    <div class="office-coordinates">
                      [${main?.state.position || office.start}]
                    </div>
                  </div>
                  <div class="office-caption">
                    <div>
                      <strong>${main ? escape(main.robot_name) : 'Tango'}</strong>
                      <span>Chief Executive of Getting Things Done</span>
                    </div>
                    <span class="caption-badge">${cargoLabel}</span>
                  </div>
                </section>
                <aside class="right-rail">
                  ${scoreCard(main, activeRun)}${taskPanel(main, activeRun)}
                </aside>`
        }
      </div>
      ${humanControls(activeRun)}
      ${matching ? resultsSection(players) : emptyResults(battle)}
      ${
        matching
          ? eventSection(players)
          : `<div class="welcome-strip">
              <div class="welcome-icon">${icon('coffee')}</div>
              <div>
                <strong>Office chaos, scientifically measured.</strong>
                <p>
                  Deliver the mail, fix the printer, save the coffee. Every action
                  counts.
                </p>
              </div>
              <button class="text-button" data-action="help">
                The rules ${icon('arrow')}
              </button>
            </div>`
      }`;
  patchPage(markup);
}

function scoreCard(player, activeRun) {
  const s = player?.state;
  const ratio = s ? Math.round(s.battery) : 100;
  const rewardChange = s
    ? `${s.last_reward >= 0 ? '+' : ''}${number(s.last_reward)} on the last action`
    : 'A fresh start. Endless possibilities.';
  return `<section class="score-card">
    <div class="score-card-heading">
      <span>
      <i class="live-dot">
      </i> ${s?.done ? 'FINAL SCORE' : 'LIVE SCORE'}</span>
      <span>${s ? `TICK ${s.tick} / ${s.horizon}` : 'AWAITING FIRST RUN'}</span>
    </div>
    <div class="score-value">${s ? number(s.score) : '0.00'}<small>pts</small></div>
    <div class="score-delta">
      ${rewardChange}
    </div>
    <div class="score-metrics">
      <div>
        <label>TASKS DONE</label><strong>${s?.completed || 0}<small>
            / ${player ? totalTasks(player, activeRun) : 0}</small></strong>
      </div>
      <div>
        <label>ROBOT BATTERY</label><strong>${ratio}<small>%</small></strong>
      </div>
    </div>
    <div class="battery-track">
      <span style="width:${ratio}%" class="${ratio < 25 ? 'low' : ''}"></span>
    </div>
    <div class="agent-name">
      ${icon('battery')} ${player ? escape(player.name) : 'No agent assigned'}<span
        >${s?.invalid_actions || 0} invalid</span>
    </div>
  </section>`;
}

const taskOrder = { in_progress: 0, pending: 1, failed: 2, completed: 3 };

function taskPanel(player, activeRun) {
  const s = player?.state,
    jobs = s?.jobs || [];
  const manual = activeRun?.config.mode === 'manual',
    canAdd =
      manual &&
      !s.intake_closed &&
      !s.done &&
      jobs.length < 15 &&
      ['running', 'paused'].includes(activeRun.status);
  const queueControl = manual
    ? `<button
        class="icon-button add-task"
        data-action="add-task"
        title="Add task"
        aria-label="Add task"
        ${canAdd ? '' : 'disabled'}>
        ${icon('plus')}
      </button>`
    : `<span class="tiny-label"
        >${activeRun ? `UP TO ${activeRun.config.task_count} TASKS` : 'NO TASKS YET'}</span>`;
  const emptyTitle = manual
    ? 'You’re the office manager.'
    : 'A very peaceful office… for now.';
  const emptyDescription = manual
    ? 'Add a task to give Tango something to do.'
    : activeRun ? 'Advance a turn to reach the next scheduled assignment.'
      : 'Start a run and the assignments will appear here.';
  const firstTaskButton = manual
    ? `<button class="button secondary small" data-action="add-task">
        Add first task
      </button>`
    : '';
  const intakeFooter = manual
    ? `<div class="intake-footer">
        <span>${jobs.length} / 15 tasks added</span><button
          class="text-button"
          data-action="close-intake"
          ${s.intake_closed || s.done ? 'disabled' : ''}>
          ${s.intake_closed ? 'Queue sealed' : 'Finish adding tasks'}
        </button>
      </div>`
    : `<div class="task-panel-footer">
        <i></i>One small task at a time.
      </div>`;
  return `<section class="task-panel">
    <div class="section-title">
      <h2>The to-do list <span>${jobs.length}</span></h2>
      ${queueControl}
    </div>
    <div class="task-list">
      ${
        jobs.length
          ? jobs
              .slice()
              .sort(
                (a, b) =>
                  taskOrder[a.status] - taskOrder[b.status] ||
                  a.deadline - b.deadline,
              )
              .map((job) => taskCard(job, s))
              .join('')
          : `<div class="empty-tasks">
              ${icon('coffee')}<strong>${emptyTitle}</strong>
              <p>
                ${emptyDescription}
              </p>
              ${firstTaskButton}
            </div>`
      }
    </div>
    ${intakeFooter}
  </section>`;
}

function taskCard(job, state) {
  const done = job.status === 'completed',
    failed = job.status === 'failed';
  const remaining = job.deadline - state.tick;
  const statusLabel = done
    ? 'DONE'
    : failed
      ? 'MISSED'
      : job.status === 'in_progress'
        ? 'ON IT'
        : 'QUEUED';
  const instructions = done
    ? `Delivered at tick ${job.completed_at}`
    : failed
      ? 'The deadline got away.'
      : job.stage === 'collect'
        ? `Collect at [${job.source}] → [${job.destination}]`
        : `${job.item} → [${job.destination}] · ${job.progress}/${job.work} work`;
  const deadlinePercent = Math.max(
    0,
    Math.min(100, (remaining / (job.deadline - job.release)) * 100),
  );
  return `<article
    class="task-row ${done ? 'done' : failed ? 'failed' : ''}">
    <span class="task-icon ${job.kind}">${done ? icon('check') : taskIcon(job.kind)}</span>
    <div class="task-content">
      <div>
        <strong>${escape(job.title)}</strong><span class="task-status ${job.status}"
          >${statusLabel}</span>
      </div>
      <p>
        ${instructions}
      </p>
      ${
        !done && !failed
          ? `<div class="task-deadline">
              <span>${remaining} ticks left</span>
              <div>
                <i
                  style="width:${deadlinePercent}%"></i>
              </div>
            </div>`
          : ''
      }
    </div>
  </article>`;
}

function renderBattle(players, activeRun) {
  const scheduleLabel =
    run?.config.mode === 'battle'
      ? `SCHEDULE ${run.schedule_hash.slice(0, 10)}`
      : 'ONE SHARED CHALLENGE';
  return `<div class="battle-boards">
      ${[0, 1]
        .map((i) => {
          const pl = players[i],
            s = pl?.state;
          return `<section class="office-card battle-card">
            <div class="battle-player">
              <span class="player-number">0${i + 1}</span>
              <div>
                <h2>${i === 0 ? 'Tango' : 'Mango'}</h2>
                <span>${pl ? escape(pl.name) : 'Choose a challenger'}</span>
              </div>
              <strong>${number(s?.score)}<small> pts</small></strong>
            </div>
            ${finishNotice(pl, activeRun)}
            <div class="office-stage">
              ${officeSVG(office, s, { variant: i === 1, compact: true })}<span
                class="battle-label"
                >${i === 0 ? 'THE HOME INTERN' : 'THE CHALLENGER'}</span>
            </div>
            <div class="battle-stats">
              <span>${icon('check')}
                ${s?.completed || 0}/${pl ? totalTasks(pl, activeRun) : 0} done</span>
                <span>${icon('battery')} ${s?.battery ?? 100}%</span>
                <span>Tick ${s?.tick || 0}</span>
                <span
                >${s?.done ? 'Finished' : pl ? '' : 'Ready for office duty'}</span>
            </div>
          </section>`;
        })
        .join('')}<span class="versus">VS</span>
    </div>
    <div class="battle-fairness">
      ${icon('check')} Identical task arrivals, destinations, deadlines & layout.
      Separate batteries, inventories and policies.<span>${scheduleLabel}</span>
    </div>`;
}

function resultsSection(players) {
  const finished = run.status === 'completed';
  const leader =
    players.length === 2 && players[1].state.score > players[0].state.score
      ? 'Mango'
      : 'Tango';
  const best =
    players.length === 2
      ? players[0].state.score === players[1].state.score
        ? 'A perfect tie. Double the intern energy.'
        : `${leader} ${finished ? 'wins the shift!' : 'has the lead.'}`
      : finished
        ? 'Clocked out. Here’s how it went.'
        : 'A little progress, in real time.';
  const replayControl = run.replay_available
    ? `<div class="replay-actions">
        <button class="button primary small" data-action="save-replay"
          title="Keep this recording in Replays after the backend restarts"
          ${run.replay_saved ? 'disabled' : ''}>
          ${run.replay_saved ? 'Replay saved' : 'Save replay'}</button>
        <button class="button secondary small" data-action="download">Download JSON</button>
      </div>`
    : `<span class="tiny-label">RESULTS LIVE BELOW THE OFFICE</span>`;
  const savedNote = finished
    ? `<p class="saved-note">
        ✓ Results saved to your local workspace. Compare matching run settings on
        the leaderboard.
      </p>`
    : '';
  return `<section class="results-section">
    <div class="section-title">
      <div>
        <div class="eyebrow">${finished ? 'THE SHIFT REPORT' : 'RUN SNAPSHOT'}</div>
        <h2>${best}</h2>
      </div>
      ${replayControl}
    </div>
    <div class="result-grid">
      ${players
        .map(
          (pl) =>
            `<div class="result-summary">
              <div class="result-model">
                <strong>${escape(pl.name)}</strong><span>${escape(pl.robot_name)}</span>
              </div>
              <div class="result-numbers">
                <div>
                  <label>Total reward</label><strong>${number(pl.state.score)}</strong>
                </div>
                <div>
                  <label>Tasks completed</label>
                  <strong>${pl.state.completed} / ${totalTasks(pl, run)}</strong>
                </div>
                <div>
                  <label>Missed deadlines</label><strong>${pl.state.failed}</strong>
                </div>
                <div>
                  <label>Invalid actions</label><strong>${pl.state.invalid_actions}</strong>
                </div>
                <div>
                  <label>Model calls / tokens</label>
                  <strong>${pl.usage.calls} / ${pl.usage.tokens}</strong>
                </div>
              </div>
            </div>`,
        )
        .join('')}
    </div>
    ${savedNote}
  </section>`;
}

function emptyResults(battle) {
  return `<section class="results-section empty-result">
    <span>${icon('trophy')}</span>
    <div>
      <h2>
        ${battle ? 'Two interns. One bragging right.' : 'Your next personal best starts here.'}
      </h2>
      <p>
        Run a ${battle ? 'battle' : 'simulation'} to see real scores, completed tasks
        and the shift report.
      </p>
    </div>
    <button class="text-button" data-action="setup">
      Let’s get to work ${icon('arrow')}
    </button>
  </section>`;
}

function eventSection(players) {
  const events = players
    .flatMap((pl) => pl.state.events.map((e) => ({ ...e, name: pl.robot_name })))
    .sort((a, b) => b.tick - a.tick)
    .slice(0, 6);
  const rows = events.length
    ? events
        .map(
          (e) =>
            `<div class="event-row">
              <span class="event-tick">T${e.tick}</span>
              <strong>${e.name}</strong>
              <span>${escape(e.message)}</span>
              <b class="${e.reward < 0 ? 'negative' : 'positive'}"
                >${e.reward ? `${e.reward > 0 ? '+' : ''}${number(e.reward)}` : '—'}</b>
            </div>`,
        )
        .join('')
    : `<p class="muted">
        The only sound is the printer plotting its next breakdown.
      </p>`;
  return `<section class="event-section">
    <div class="section-title">
      <h2>Office chatter</h2>
      <span class="tiny-label">LATEST EVENTS</span>
    </div>
    ${rows}
  </section>`;
}

function leaderboardFilters() {
  const form = $('#leaderboard-filter');
  return form
    ? new URLSearchParams(new FormData(form)).toString()
    : 'mode=automatic&task_count=8&horizon=600&arrival_rate=0.08';
}

async function loadLeaderboard() {
  const query = leaderboardFilters();
  leaderboard = await api(`/leaderboard?${query}`);
  renderLeaderboard(true);
}

function renderLeaderboard(preserve = false) {
  const old = preserve
    ? Object.fromEntries(new FormData($('#leaderboard-filter')))
    : {};
  const bestScore = leaderboard.length
    ? number(Math.max(...leaderboard.map((r) => r.best)))
    : '—';
  $('#page').innerHTML =
    heading(
      'THE HONOR ROLL',
      'A leaderboard earned, not invented.',
      'Compare model averages and personal bests across completed runs.',
    ) +
    `<form id="leaderboard-filter" class="filter-bar">
        <label>Run type<select name="mode">
            <option value="automatic">Generated tasks</option>
            <option value="battle">Battle</option>
            <option value="manual">Manual tasks · exploratory</option>
          </select></label><label>Tasks<input
            name="task_count"
            type="number"
            min="1"
            max="15"
            value="8" /></label><label>Horizon<input
            name="horizon"
            type="number"
            min="100"
            max="2000"
            value="600" /></label><label>Arrival rate<input
            name="arrival_rate"
            type="number"
            min="0.01"
            max="1"
            step="0.01"
            value="0.08" />
            </label>
            <button class="button secondary small" type="submit">Apply filters</button>
      </form>
      <div class="leaderboard-stats">
        <div>
          <label>MODELS IN THIS COMPARISON</label><strong>${leaderboard.length}</strong>
        </div>
        <div>
          <label>COMPLETED EPISODES</label>
          <strong>${leaderboard.reduce((n, r) => n + r.runs, 0)}</strong>
        </div>
        <div>
          <label>BEST SCORE</label><strong>${bestScore}</strong>
        </div>
        <div class="leaderboard-note">
          ${icon('info')}Same rules and settings.<br />Different seeds, real outcomes.
        </div>
      </div>
      <section class="table-card">
        <div class="section-title">
          <h2>The model standings</h2>
          <span class="tiny-label">RANKED BY MEAN REWARD</span>
        </div>
        <div class="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Rank</th>
                <th>Model</th>
                <th>Runs</th>
                <th>Average score</th>
                <th>Personal best</th>
                <th>Full success</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              ${
                leaderboard.length
                  ? leaderboard
                      .map(
                        (row, i) =>
                          `<tr>
                            <td>
                              <span class="rank ${i === 0 ? 'first' : ''}"
                                >${String(i + 1).padStart(2, '0')}</span>
                            </td>
                            <td>
                              <strong>${escape(row.name)}</strong>
                              <small>${escape(row.model_id)}</small>
                            </td>
                            <td>${row.runs}</td>
                            <td class="mono">${number(row.average)}</td>
                            <td class="mono positive">${number(row.best)}</td>
                            <td>${row.success_rate}%</td>
                            <td>
                              <button
                                class="text-button"
                                data-model="${escape(row.model_id)}">
                                Run history ${icon('arrow')}
                              </button>
                            </td>
                          </tr>`,
                      )
                      .join('')
                  : `<tr>
                      <td colspan="7">
                        <div class="table-empty">
                          No completed runs for these settings yet.<br /><span
                            >Start a shift to give the leaderboard its first
                            entry.</span>
                        </div>
                      </td>
                    </tr>`
              }
            </tbody>
          </table>
        </div>
      </section>
      <p class="comparison-note">
        Manual jobs are user-defined and are exploratory. For controlled comparisons,
        use generated runs or a battle with matching settings. More seeds make a
        stronger comparison.
      </p>
      ${
        selectedModel
          ? `<section class="table-card personal-results">
              <div class="section-title">
                <h2>${escape(selectedModel)} · personal run history</h2>
                <button class="text-button" data-action="close-model">Close</button>
              </div>
              <div class="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Score</th>
                      <th>Tasks</th>
                      <th>Ticks</th>
                      <th>Mode</th>
                      <th>Seed</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    ${modelResults
                      .map(
                        (r) =>
                          `<tr>
                            <td class="mono">${number(r.score)}</td>
                            <td>${r.completed}/${r.total}</td>
                            <td>${r.ticks}</td>
                            <td>${escape(r.mode)}</td>
                            <td>${r.seed}</td>
                            <td>
                              <button class="text-button" data-run="${r.run_id}">
                                View run ${icon('arrow')}
                              </button>
                            </td>
                          </tr>`,
                      )
                      .join('')}
                  </tbody>
                </table>
              </div>
            </section>`
          : ''
      }`;
  for (const [key, value] of Object.entries(old))
    $('#leaderboard-filter').elements[key].value = value;
}

function renderHistory() {
  $('#page').innerHTML =
    heading(
      'THE PAPER TRAIL',
      'Every shift has a story.',
      'Your simulations, saved in one place.',
    ) +
    `<section class="table-card">
      <div class="section-title">
        <h2>Recent runs</h2>
        <button class="text-button" data-action="refresh-history">Refresh</button>
      </div>
      <div class="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Started</th>
              <th>Agent</th>
              <th>Mode</th>
              <th>Seed</th>
              <th>Status</th>
              <th>Score</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${
              history.length
                ? history
                    .map(
                      (r) =>
                        `<tr>
                          <td>${new Date(r.created_at).toLocaleString()}</td>
                          <td>
                            <strong>${r.players.map((p) => escape(p.name)).join(' vs ')}</strong>
                          </td>
                          <td>${r.mode}</td>
                          <td class="mono">${r.config.seed}</td>
                          <td><span class="history-status">${r.status}</span></td>
                          <td class="mono">
                            ${r.players.map((p) => number(p.state.score)).join(' / ')}
                          </td>
                          <td>
                            <button class="text-button" data-run="${r.id}">
                              View ${icon('arrow')}
                            </button>
                          </td>
                        </tr>`,
                    )
                    .join('')
                : `<tr>
                    <td colspan="7">
                      <div class="table-empty">
                        Nothing filed away yet.<br /><span>Your first run will appear here.</span>
                      </div>
                    </td>
                  </tr>`
            }
          </tbody>
        </table>
      </div>
    </section>`;
}

async function setupDialog() {
  const dialog = $('#setup-dialog');
  const defaultMode = page === 'battle' ? 'battle' : 'automatic';
  models = await api('/models');
  if (dialog.open) return;
  const available = models.filter((m) => m.available);
  const options = (selected) =>
    available
      .map(
        (m) =>
          `<option
            value="${escape(m.id)}"
            ${m.id === selected ? 'selected' : ''}>
            ${escape(m.name)} · ${escape(m.family)}
          </option>`,
      )
      .join('');
  dialog.innerHTML = `<div class="dialog-header">
      <div>
        <div class="eyebrow">A NEW DAY AT THE OFFICE</div>
        <h2>Let’s put Tango to work.</h2>
      </div>
      <button class="icon-button" data-action="close-dialog" aria-label="Close setup">
        ${icon('close')}
      </button>
    </div>
    <form id="setup-form">
      <fieldset class="mode-picker">
        <legend>Choose a shift</legend>
        ${[
          ['automatic', 'office', 'Generated', 'Let the task schedule decide.'],
          ['manual', 'plus', 'Your tasks', 'You’re the office manager.'],
          ['battle', 'battle', 'Battle', 'Two robots. Identical tasks.'],
        ]
          .map(
            ([value, ico, title, sub]) =>
              `<label
                ><input
                  type="radio"
                  name="mode"
                  value="${value}"
                  ${value === defaultMode ? 'checked' : ''} /><span
                  >${icon(ico)}<strong>${title}</strong><small>${sub}</small></span></label>`,
          )
          .join('')}
      </fieldset>
      <div class="form-grid">
        <label class="full">Tango’s controller<select name="model">
            <option value="human">You · keyboard or buttons</option>
            ${options('scripted-edf')}
          </select></label><label class="full challenger"
          >Mango’s challenger<select name="challenger">
            ${options('scripted-nearest')}
          </select></label><label>Scenario seed<input
            name="seed"
            type="number"
            min="0"
            max="2147483647"
            value="${run?.config.seed ?? 42}"
            required /></label><label class="generated-setting">Total tasks<input
            name="task_count"
            type="number"
            min="1"
            max="15"
            value="8"
            required /></label><label>Shift length (ticks)<input
            name="horizon"
            type="number"
            min="100"
            max="2000"
            value="600"
            required /></label><label class="generated-setting">Arrival rate λ<input
            name="arrival_rate"
            type="number"
            min="0.01"
            max="1"
            step="0.01"
            value="0.08"
            required /><small>0.08 ≈ one new task every 12.5 ticks</small></label>
      </div>
      <div class="setup-note">
        ${icon('info')}<span id="setup-note"
          >Task types are sampled by weight. Arrivals follow an exponential
          distribution. Up to 15 tasks per run.</span>
      </div>
      <details class="model-help">
        <summary>${available.length} models ready · add your own models</summary>
        <p>
          Scripted agents are ready now. Configure LLM credentials or trained
          checkpoints in the server’s .env and restart. Keys stay on the backend. See
          docs/model_integration.md.
        </p>
      </details>
      <p id="setup-error" class="form-error" role="alert"></p>
      <div class="dialog-footer">
        <button type="button" class="button secondary" data-action="close-dialog">
          Not yet</button><button type="submit" class="button primary">
          ${icon('play')} Start shift
        </button>
      </div>
    </form>`;
  syncSetup();
  dialog.showModal();
}

function syncSetup() {
  const mode = $('#setup-form').elements.mode.value;
  const controller = $('#setup-form').elements.model;
  const human = controller.querySelector('[value="human"]');
  human.disabled = human.hidden = mode !== 'battle';
  if (human.disabled && controller.value === 'human') controller.value = 'scripted-edf';
  $('.challenger').hidden = mode !== 'battle';
  document
    .querySelectorAll('.generated-setting')
    .forEach((el) => (el.hidden = mode === 'manual'));
  $('#setup-note').textContent =
    mode === 'manual'
      ? 'Automatic generation is OFF. Add tasks while the simulation runs; ' +
        'finish adding to seal the queue. Maximum 15 tasks total.'
      : mode === 'battle'
        ? 'Both robots receive exactly the same seeded task schedule, ' +
          'deadlines and destinations. Maximum 15 tasks each.'
        : 'Task types are sampled by weight. Arrivals follow an exponential distribution. ' +
          'Up to 15 tasks per run.';
}

function addTaskDialog() {
  if (!run || run.config.mode !== 'manual') return;
  const state = run.players[0].state;
  const deskOptions = office.desks
    .map((p, i) => `<option value="${i}">Desk ${i + 1} [${p}]</option>`)
    .join('');
  $('#task-dialog').innerHTML = `<div class="dialog-header">
      <div>
        <div class="eyebrow">YOU’RE THE OFFICE MANAGER</div>
        <h2>One more thing, Tango…</h2>
      </div>
      <button
        class="icon-button"
        data-action="close-dialog"
        aria-label="Close task form">
        ${icon('close')}
      </button>
    </div>
    <form id="task-form">
      <div class="form-grid">
        <label class="full">Task type<select name="kind">
            <option value="delivery">Document delivery</option>
            <option value="clean">Clean a spill</option>
            <option value="repair">Repair the printer</option>
            <option value="coffee">Coffee delivery</option>
          </select></label><label>Destination desk<select name="destination_index">
            ${deskOptions}</select><small>Used for coffee and documents.</small></label><label
          >Deadline tick<input
            name="deadline"
            type="number"
            min="${state.tick + 1}"
            max="${state.horizon}"
            value="${Math.min(state.horizon, state.tick + 160)}"
            required
        /></label>
      </div>
      <p class="muted">
        ${state.jobs.length} of 15 tasks added. No distribution generator is running.
      </p>
      <p id="task-error" class="form-error" role="alert"></p>
      <div class="dialog-footer">
        <button type="button" class="button secondary" data-action="close-dialog">
          Cancel</button><button class="button primary" type="submit">
          ${icon('plus')} Add task
        </button>
      </div>
    </form>`;
  $('#task-dialog').showModal();
}

async function navigate(target) {
  viewer.leave();
  if (target === 'replays') playing = false;
  page = target;
  location.hash = target;
  if (target === 'leaderboard') {
    leaderboard = await api('/leaderboard');
    selectedModel = null;
  }
  if (target === 'history') history = await api('/runs');
  shell();
}

async function control(action) {
  if (!run) return;
  const wasPlaying = playing;
  playing = false;
  if (currentRequest) await currentRequest.catch(() => {});
  run = await api(`/runs/${run.id}/control`, { action });
  playing =
    (action === 'resume' || (action === 'close_intake' && wasPlaying)) &&
    run.status === 'running';
  renderPage();
}

async function tick(singleStep = false, action = null) {
  if (!run || currentRequest) return;
  const id = run.id;
  const request = { count: 1, single_step: singleStep };
  if (action !== null) {
    request.human_action = action;
    request.expected_tick = run.players[0].state.tick;
  }
  currentRequest = api(`/runs/${id}/step`, request);
  document.body.classList.add('thinking');
  try {
    const updated = await currentRequest;
    if (run?.id === id) {
      run = updated;
      if (!['running', 'paused'].includes(run.status)) playing = false;
      if (page === 'office' || page === 'battle') renderLive();
      if (run.status === 'error') toast(run.error);
    }
  } catch (error) {
    playing = false;
    toast(error.message);
    if (action !== null && run?.id === id) {
      const latest = await api(`/runs/${id}`).catch(() => null);
      if (latest && run?.id === id) { run = latest; renderPage(); }
    }
  } finally {
    currentRequest = null;
    document.body.classList.remove('thinking');
  }
}

async function pump() {
  if (playing && run?.status === 'running' && !waitingForHuman(run)
      && !document.querySelector('dialog[open]'))
    await tick();
  setTimeout(pump, 650 / speed);
}

function humanTurn(action) {
  if (page !== 'battle' || !waitingForHuman(run) || run.status !== 'running') return;
  if (currentRequest || document.querySelector('dialog[open]')) return;
  playing = true;
  return tick(false, action);
}

document.addEventListener('keydown', event => {
  if (page !== 'battle' || !waitingForHuman(run) || run.status !== 'running') return;
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  if (document.querySelector('dialog[open]') ||
      event.target.closest('input, select, textarea, [contenteditable="true"]')) return;
  const keys = { arrowup: 0, w: 0, arrowright: 1, d: 1, arrowdown: 2, s: 2,
    arrowleft: 3, a: 3, e: 4, c: 5, '.': 6, r: 7 };
  const action = keys[event.key.toLowerCase()];
  if (typeof action !== 'number') return;
  event.preventDefault();
  if (!event.repeat) humanTurn(action);
});

document.addEventListener('click', async (event) => {
  const target = event.target.closest('button,a[data-action]');
  if (!target) return;
  try {
    if (target.dataset.nav) return await navigate(target.dataset.nav);
    if (target.hasAttribute('data-human')) return await humanTurn(Number(target.dataset.human));
    if (target.dataset.speed) {
      speed = Number(target.dataset.speed);
      return renderPage();
    }
    if (target.dataset.model) {
      selectedModel = target.dataset.model;
      modelResults = await api(`/models/${selectedModel}/results`);
      return renderLeaderboard(true);
    }
    if (target.dataset.run) {
      playing = false;
      if (currentRequest) await currentRequest.catch(() => {});
      run = await api(`/runs/${target.dataset.run}`);
      return await navigate(run.config.mode === 'battle' ? 'battle' : 'office');
    }
    switch (target.dataset.action) {
      case 'sidebar':
        sidebarCollapsed = !sidebarCollapsed;
        localStorage.setItem(
          'tango-sidebar',
          sidebarCollapsed ? 'collapsed' : 'expanded',
        );
        shell();
        break;
      case 'setup':
        await setupDialog();
        break;
      case 'close-dialog':
        target.closest('dialog').close();
        break;
      case 'toggle':
        if (run) {
          const running = waitingForHuman(run) ? run.status === 'running' : playing;
          await control(running ? 'pause' : 'resume');
        }
        break;
      case 'step':
        await control('pause');
        await tick(true);
        break;
      case 'stop':
        await control('stop');
        break;
      case 'add-task':
        addTaskDialog();
        break;
      case 'close-intake':
        await control('close_intake');
        break;
      case 'close-model':
        selectedModel = null;
        renderLeaderboard(true);
        break;
      case 'refresh-history':
        history = await api('/runs');
        renderHistory();
        break;
      case 'save-replay': {
        const id = run.id;
        target.disabled = true;
        try {
          await api(`/runs/${id}/replay`, {});
          if (run?.id === id) run.replay_saved = true;
          toast('Saved to Replays.');
        } finally { renderPage(); }
        break;
      }
      case 'download': {
        const replay = await api(`/runs/${run.id}/replay`);
        const url = URL.createObjectURL(
          new Blob([JSON.stringify(replay, null, 2)], { type: 'application/json' }),
        );
        const a = document.createElement('a');
        a.href = url;
        a.download = `tango-${run.id}.json`;
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        break;
      }
      case 'help':
        $('#help-dialog').showModal();
        break;
    }
  } catch (error) {
    toast(error.message);
  }
});

document.addEventListener('change', (event) => {
  if (event.target.name === 'mode' && event.target.closest('#setup-form')) syncSetup();
});

document.addEventListener('submit', async (event) => {
  event.preventDefault();
  const form = event.target,
    button = form.querySelector('button[type="submit"]');
  if (button) button.disabled = true;
  try {
    const data = Object.fromEntries(new FormData(form));
    if (form.id === 'setup-form') {
      playing = false;
      if (currentRequest) await currentRequest.catch(() => {});
      if (run && ['running', 'paused'].includes(run.status))
        await api(`/runs/${run.id}/control`, { action: 'stop' });
      run = await api('/runs', {
        mode: data.mode,
        models: data.mode === 'battle' ? [data.model, data.challenger] : [data.model],
        seed: Number(data.seed),
        task_count: Number(data.task_count),
        horizon: Number(data.horizon),
        arrival_rate: Number(data.arrival_rate),
      });
      $('#setup-dialog').close();
      playing = true;
      await navigate(data.mode === 'battle' ? 'battle' : 'office');
      toast(
        data.mode === 'manual'
          ? 'You’re in charge. Add Tango’s first task.'
          : 'Tango clocked in. Let’s do this.',
      );
    } else if (form.id === 'task-form') {
      if (currentRequest) await currentRequest.catch(() => {});
      run = await api(`/runs/${run.id}/tasks`, {
        kind: data.kind,
        deadline: Number(data.deadline),
        destination_index: Number(data.destination_index),
      });
      $('#task-dialog').close();
      renderPage();
      toast('Task added. Tango is on it.');
    } else if (form.id === 'leaderboard-filter') await loadLeaderboard();
  } catch (error) {
    const errorNode = form.querySelector('.form-error');
    if (errorNode) errorNode.textContent = error.message;
    else toast(error.message);
  } finally {
    if (button) button.disabled = false;
  }
});

async function init() {
  $('#app').innerHTML = `<div class="boot-screen">
    <img src="/assets/favicon.svg" alt="" />
    <h1>Unlocking the office…</h1>
  </div>`;
  try {
    [office, models] = await Promise.all([api('/office'), api('/models')]);
    viewer = replayViewer(api, office, escape, toast);
    window.addEventListener('hashchange', () => {
      const next = location.hash.slice(1);
      if (Object.hasOwn(pageNames, next) && next !== page) {
        navigate(next).catch(e => toast(e.message));
      }
    });
    for (const id of ['setup-dialog', 'task-dialog', 'help-dialog']) {
      const d = document.createElement('dialog');
      d.id = id;
      document.body.append(d);
    }
    $('#help-dialog').innerHTML = `<div class="dialog-header">
        <div>
          <div class="eyebrow">THE EMPLOYEE HANDBOOK</div>
          <h2>Beep. Let’s make this easy.</h2>
        </div>
        <button
          class="icon-button"
          data-action="close-dialog"
          aria-label="Close help">
          ${icon('close')}
        </button>
      </div>
      <div class="help-content">
        <p>
          <strong>Pick a model and start a shift.</strong> Tango takes one action per
          tick. Furniture blocks movement; the highlighted tile is the current task’s
          service location.
        </p>
        <p>
          <strong>Office jobs:</strong> deliver documents, clean spills, repair
          printers and bring coffee. Tango carries one item at a time and needs to
          recharge.
        </p>
        <p>
          <strong>Scoring:</strong> +10 per task (+15 for repair), up to +2 for speed.
          Every tick costs 0.05. Invalid actions cost 0.5, missed deadlines 5, and an
          empty battery 10.
        </p>
        <p>
          <strong>Three ways to play:</strong> generated arrivals, your manually added
          jobs, or a fair battle on one shared schedule. Maximum 15 tasks per run.
        </p>
        <p>
          Completed results are saved. The leaderboard groups matching settings. The
          model picker shows agents that are ready to run.
        </p>
      </div>`;
    const initial = location.hash.slice(1);
    await navigate(
      Object.hasOwn(pageNames, initial)
        ? initial
        : 'office',
    );
    const stored = localStorage.getItem('tango-active-run');
    if (stored) {
      try {
        run = await api(`/runs/${stored}`);
        playing = false;
        if (run.status === 'running' && page !== 'replays') await control('pause');
        renderPage();
      } catch {
        localStorage.removeItem('tango-active-run');
      }
    }
    pump();
  } catch (error) {
    $('#app').innerHTML = `<div class="boot-screen">
      <h1>The office is offline.</h1>
      <p>${escape(error.message)}</p>
      <button class="button primary" onclick="location.reload()">Try again</button>
    </div>`;
  }
}
window.addEventListener('beforeunload', () => {
  if (run) localStorage.setItem('tango-active-run', run.id);
});
init();
