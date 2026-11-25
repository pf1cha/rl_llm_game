import { officeSVG } from './office.js?v=4';

const actions = ['North', 'East', 'South', 'West', 'Interact', 'Charge', 'Wait', 'Return item'];
const bookmarks = {
  pickup: 'pickup',
  recharge: 'recharge',
  completion: 'completion',
  deadline: 'missed deadline',
};

export function replayViewer(api, office, escape, toast) {
  let recording = null;
  let tick = 0;
  let lastTick = 0;
  let timer = null;
  let revision = 0;
  let selectedId = '';
  let title = '';

  function pause() {
    clearInterval(timer);
    timer = null;
    const button = document.querySelector('#replay-play');
    if (button) button.textContent = 'Play';
  }

  function leave() {
    pause();
    revision++;
  }

  function draw() {
    const container = document.querySelector('#replay-boards');
    if (!container || !recording) return;
    container.classList.toggle('duel', recording.players.length === 2);
    container.innerHTML = recording.players.map((seat, index) => {
      const localTick = Math.min(tick, seat.frames.length - 1);
      const frame = seat.frames[localTick];
      const jobs = seat.jobs.filter(job => job.release <= localTick).map(job => {
        let status = 'pending';
        if (job.completed_at !== null && job.completed_at <= localTick) status = 'completed';
        else if (job.deadline <= localTick) status = 'failed';
        return { ...job, status };
      });
      const completed = jobs.filter(job => job.status === 'completed').length;
      const state = { ...frame, jobs };
      const svg = officeSVG(office, state, { variant: index === 1, compact: true });
      const action = frame.action === null ? 'Starting position' : actions[frame.action];
      const events = frame.events.map(event => bookmarks[event]).join(', ');
      const ended = localTick === seat.frames.length - 1;
      return `<article class="office-card">
        <header class="replay-caption"><div><strong>${index ? 'Mango' : 'Tango'}</strong>
          <span>${escape(seat.model)}</span></div><b>${frame.score.toFixed(2)} pts</b></header>
        <div class="office-stage">${svg}</div>
        <div class="replay-stats">
          <span>Tick ${localTick}</span><span>Battery ${frame.battery}%</span>
          <span>${completed}/${seat.jobs.length} tasks</span>
          <span>${action ?? 'Invalid action'}${events ? ' · ' + events : ''}</span>
          ${ended ? '<strong>End of recording</strong>' : ''}
        </div></article>`;
    }).join('');
    const range = document.querySelector('#replay-tick');
    range.value = tick;
    document.querySelector('#replay-clock').textContent = `Tick ${tick} / ${lastTick}`;
    document.querySelector('#replay-prev').disabled = tick === 0;
    document.querySelector('#replay-next').disabled = tick === lastTick;
    document.querySelectorAll('[data-jump]').forEach(button => {
      button.disabled = nextEvent(button.dataset.jump) === null;
    });
    if (tick === lastTick) pause();
  }

  function nextEvent(kind) {
    for (let i = tick + 1; i <= lastTick; i++) {
      if (recording.players.some(seat => seat.frames[i]?.events.includes(kind))) return i;
    }
    return null;
  }

  function showPlayer() {
    const player = document.querySelector('#replay-player');
    if (!player || !recording) return;
    player.innerHTML = `<h2>${escape(title)}</h2>
      <p>${escape(recording.config.mode)} · Seed ${recording.config.seed}</p>
      <div class="replay-transport">
        <button class="button secondary" id="replay-prev">Previous tick</button>
        <button class="button primary" id="replay-play">Play</button>
        <button class="button secondary" id="replay-next">Next tick</button>
        <strong id="replay-clock"></strong>
      </div>
      <input id="replay-tick" type="range" min="0" max="${lastTick}"
        value="${tick}" aria-label="Replay timeline">
      <div class="replay-jumps">
        ${Object.entries(bookmarks).map(([key, label]) =>
          `<button class="text-button" data-jump="${key}">Next ${label}</button>`
        ).join('')}
      </div><div id="replay-boards"></div>`;
    const seek = value => { pause(); tick = value; draw(); };
    player.querySelector('#replay-tick').oninput = event => seek(Number(event.target.value));
    player.querySelector('#replay-prev').onclick = () => seek(Math.max(0, tick - 1));
    player.querySelector('#replay-next').onclick = () => seek(Math.min(lastTick, tick + 1));
    const play = player.querySelector('#replay-play');
    play.disabled = lastTick === 0;
    play.onclick = () => {
      if (timer) return pause();
      if (tick === lastTick) { tick = 0; draw(); }
      play.textContent = 'Pause';
      timer = setInterval(() => { tick++; draw(); }, 350);
    };
    player.querySelectorAll('[data-jump]').forEach(button => {
      button.onclick = () => {
        const next = nextEvent(button.dataset.jump);
        if (next !== null) seek(next);
      };
    });
    draw();
  }

  async function open(load, label, id = '') {
    pause();
    const token = ++revision;
    const status = document.querySelector('#replay-status');
    status.textContent = 'Loading replay…';
    try {
      const data = await load();
      if (token !== revision) return;
      const result = await api('/replays/preview', data);
      if (token !== revision) return;
      recording = result;
      selectedId = id;
      title = label;
      tick = 0;
      lastTick = Math.max(...result.players.map(seat => seat.frames.length - 1));
      document.querySelector('#saved-replay').value = id;
      status.textContent = '';
      showPlayer();
    } catch (error) {
      if (token !== revision) return;
      document.querySelector('#saved-replay').value = selectedId;
      status.textContent = error.message;
    }
  }

  async function mount(root) {
    leave();
    const token = revision;
    root.innerHTML = `<section class="replay-page">
      <header><h1>Replays</h1><p>Watch a saved shift or open a downloaded replay.</p></header>
      <div class="replay-picker">
        <label>Saved replay<select id="saved-replay"><option value="">Select a shift</option>
        </select></label>
        <label class="button secondary">Open replay file
          <input type="file" id="replay-file" accept=".json,application/json"></label>
      </div><p id="replay-status" role="status"></p><div id="replay-player"></div></section>`;
    showPlayer();
    const select = root.querySelector('#saved-replay');
    root.querySelector('#replay-file').onchange = event => {
      const file = event.target.files[0];
      event.target.value = '';
      if (!file) return;
      open(async () => {
        if (file.size > 8 * 1024 * 1024) throw new Error('Choose a replay smaller than 8 MB.');
        try { return JSON.parse(await file.text()); }
        catch { throw new Error('Choose a Robot Intern Arena replay in JSON format.'); }
      }, file.name);
    };
    try {
      const saved = await api('/replays');
      if (!root.contains(select)) return;
      for (const item of saved) {
        const date = new Date(item.saved_at).toLocaleString();
        const label = `${item.players.join(' vs ')} · seed ${item.seed} · ${date}`;
        select.add(new Option(label, item.id));
      }
      select.value = selectedId;
      if (!saved.length && !recording && token === revision) {
        root.querySelector('#replay-status').textContent =
          'Your library is empty. Use Save replay in a shift’s results to keep it here.';
      }
      select.onchange = () => {
        if (!select.value) { select.value = selectedId; return; }
        const id = select.value;
        open(() => api(`/runs/${id}/replay`), select.selectedOptions[0].text, id);
      };
    } catch (error) {
      if (root.contains(select)) toast(error.message);
    }
  }

  return { mount, leave };
}
