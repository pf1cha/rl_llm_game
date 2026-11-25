import { p, poly } from './geometry.js';
import {
  fixture,
  robotArt,
  chargingPad,
  spill,
  carriedItemArt,
} from './objects.js?v=4';
export { robotArt } from './objects.js?v=4';
const esc = (text) =>
  String(text).replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );

export function officeSVG(office, state, { variant = false, compact = false } = {}) {
  const robot = state?.position || office.start;
  const active = (state?.jobs || []).filter(
    (j) => !['completed', 'failed'].includes(j.status),
  );
  const held = active.find((j) => j.id === state?.inventory);
  const target =
    held?.destination ||
    active.slice().sort((a, b) => a.deadline - b.deadline || a.id - b.id)[0]?.source;
  const robotName = variant ? 'Mango' : 'Tango';
  const location = `at column ${robot[0]}, row ${robot[1]}.`;
  let art = `<svg
    viewBox="78 0 764 570"
    role="img"
    aria-label="10 by 10 blue office. ${robotName} ${location}"
    class="office-svg">
    <defs>
      <filter id="room-shadow-${variant}">
        <feGaussianBlur stdDeviation="12" />
      </filter>
      <linearGradient id="floor-${variant}" x2="1" y2="1">
        <stop stop-color="#eff6fa" />
        <stop offset="1" stop-color="#dceaf3" />
      </linearGradient>
    </defs>
    <ellipse
      cx="460"
      cy="380"
      rx="287"
      ry="131"
      fill="#406c90"
      opacity=".15"
      filter="url(#room-shadow-${variant})" />
    ${poly([p(0, 0), p(10, 0), p(10, 10), p(0, 10)], '#82a9c1')}
    ${poly([p(0, 10), p(10, 10), p(10, 10, -17), p(0, 10, -17)], '#8faec3')}
    ${poly([p(10, 0), p(10, 10), p(10, 10, -17), p(10, 0, -17)], '#7197b2')}
    ${poly([p(0, 0, 66), p(10, 0, 66), p(10, 0), p(0, 0)], '#b3cfe0')}
    ${poly([p(0, 0, 66), p(0, 10, 66), p(0, 10), p(0, 0)], '#c9dfeb')}
    ${poly([p(0, 0, 70), p(10, 0, 70), p(10, 0, 66), p(0, 0, 66)], '#d9eaf3')}
    ${poly([p(0, 0, 70), p(0, 10, 70), p(0, 10, 66), p(0, 0, 66)], '#edf5f9')}`;
  art += poly(
    [p(2, 0, 56), p(4, 0, 56), p(4, 0, 18), p(2, 0, 18)],
    '#e5f5fb',
    'stroke="#91b7cf" stroke-width="3"',
  );
  art += `<path d="M${p(3, 0, 56)}L${p(3, 0, 18)}" stroke="#a8c9dc" stroke-width="3"/>`;
  for (let y = 0; y < 10; y++)
    for (let x = 0; x < 10; x++) {
      art += poly(
        [p(x, y), p(x + 1, y), p(x + 1, y + 1), p(x, y + 1)],
        (x + y) % 2 ? '#e5eff5' : '#edf4f8',
        'stroke="#cbdde9" stroke-width=".7"',
      );
    }
  for (const [kind, tile] of Object.entries({
    ...office.services,
    charger: office.charger,
  })) {
    const [cx, cy] = p(tile[0] + 0.5, tile[1] + 0.5);
    art +=
      kind === 'charger'
        ? chargingPad(tile[0], tile[1])
        : `<ellipse
            cx="${cx}"
            cy="${cy}"
            rx="19"
            ry="10"
            fill="#c7e0ef"
            stroke="#90b5cf"
            stroke-width="1" />`;
  }
  for (const job of active.filter((j) => j.kind === 'clean')) {
    art += spill(job.destination[0], job.destination[1]);
  }
  if (target) {
    const [cx, cy] = p(target[0] + 0.5, target[1] + 0.5);
    art += `<ellipse
        cx="${cx}"
        cy="${cy}"
        rx="21"
        ry="11"
        fill="#ffc77a"
        opacity=".6" /><ellipse
        cx="${cx}"
        cy="${cy}"
        rx="16"
        ry="8"
        fill="none"
        stroke="#e58c35"
        stroke-width="1.5"
        stroke-dasharray="3 3" />`;
  }
  const items = office.furniture.map((f, i) => ({
    depth:
      f.position[0] + f.position[1] + (f.size?.[0] || 1) - 1 + (f.size?.[1] || 1) - 1,
    art: `<g><title>${esc(f.label)} · [${f.position}]</title>${fixture(f, i)}</g>`,
  }));
  const [rx, ry] = p(robot[0] + 0.5, robot[1] + 0.5);
  items.push({
    depth: robot[0] + robot[1] + 0.1,
    art: `<g class="tango-position"
      >${robotArt(rx, ry, variant)}${held ? carriedItemArt(held.kind, rx + 24, ry - 25) : ''}</g>`,
  });
  art += items
    .sort((a, b) => a.depth - b.depth)
    .map((i) => i.art)
    .join('');
  if (!compact) {
    for (const [label, tile] of [
      ['MAIL', office.services.documents],
      ['SUPPLIES', office.services.supplies],
      ['COFFEE', office.services.coffee],
      ['PRINT', office.services.printer],
    ]) {
      const [cx, cy] = p(tile[0] + 0.5, tile[1] + 0.5);
      art += `<text
        x="${cx}"
        y="${cy + 24}"
        text-anchor="middle"
        font-size="7.5"
        font-weight="700"
        fill="#527893"
        letter-spacing="1"
        >${label}</text>`;
    }
  }
  return (
    art +
    `<text x="460" y="548" text-anchor="middle"
      fill="#7b9aaf" font-size="10" letter-spacing="3">A LITTLE OFFICE. A BIG DAY.</text>
    </svg>`
  );
}
