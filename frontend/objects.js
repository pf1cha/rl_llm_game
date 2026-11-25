import { p, poly, block } from './geometry.js';

const line = (a, b, color = '#536e87', width = 1.1) =>
  `<path
    d="M${a}L${b}"
    fill="none"
    stroke="${color}"
    stroke-width="${width}"
    stroke-linecap="round" />`;

function paper(x, y, z, width = 0.28, depth = 0.28) {
  return (
    block(x, y, width, depth, 1.7, '#fffdf2', '#dedfd5', '#cecfca', z) +
    line(
      p(x + 0.05, y + 0.1, z + 2),
      p(x + width - 0.04, y + 0.1, z + 2),
      '#9ca6ab',
      0.8,
    ) +
    line(
      p(x + 0.05, y + 0.17, z + 2),
      p(x + width - 0.04, y + 0.17, z + 2),
      '#b7bec1',
      0.7,
    )
  );
}

function seat(cx, cy) {
  return `<ellipse
      cx="${cx}"
      cy="${cy + 5}"
      rx="17"
      ry="8"
      fill="#243f56"
      opacity=".14" />
    <path
      d="M${cx - 13} ${cy - 4}v9q13 12 27 0v-9"
      fill="#859db2"
      stroke="#60778e"
      stroke-width=".8" />
    <path
      d="M${cx - 12} ${cy}q-12-9-13-29q-1-19 15-22q16-3 24 10l-4 32-22 9"
      fill="#cdbfb0"
      stroke="#9e938a"
      stroke-width="1" />
    <path
      d="M${cx - 10} ${cy - 5}q-10-13-10-25q0-15 12-16q14-2 17 9l-3 25"
      fill="#eee1cd" />
    <ellipse
      cx="${cx + 1}"
      cy="${cy - 3}"
      rx="15"
      ry="8"
      fill="#7d9cb5"
      stroke="#657d94"
      stroke-width=".8" />
    <path
      d="M${cx - 12} ${cy - 5}q13 8 25 0"
      fill="none"
      stroke="#afc2ce"
      stroke-width="1.3" />`;
}

function worker(x, y, index) {
  const [cx, cy] = p(x + 0.5, y + 0.5);
  const shirt = index % 2 ? '#88abc9' : '#e4decb';

  return (
    seat(cx, cy) +
    `<g
      transform="translate(${cx} ${cy})"
      stroke-linejoin="round"
      stroke-linecap="round">
      <path
        d="M-9-19q10-4 18 0l8 13-6 5-11-11-7 1"
        fill="#45627b"
        stroke="#30485e"
        stroke-width="1" />
      <path d="M0-14l11 8 3 11" fill="none" stroke="#36516b" stroke-width="7" />
      <path d="M13 5l6 2m-3-10 6 2" stroke="#393b43" stroke-width="5" />
      <path
        d="M-11-20q-3-17 5-22q9-4 16 3l3 18q-11 8-24 1"
        fill="${shirt}"
        stroke="#7b8892"
        stroke-width=".8" />
      <path
        d="M-8-32l-1 10 9 4m10-13 3 10 4 2"
        fill="none"
        stroke="#e9bda2"
        stroke-width="4.5" />
      <path d="M-3-43v5q4 4 8 0v-5" fill="#e9bda2" />
      <ellipse
        cx="1"
        cy="-54"
        rx="18"
        ry="18"
        fill="#58463f"
        stroke="#443a38"
        stroke-width="1" />
      <path
        d="M-13-58q3-12 17-11q15 2 14 17l-1 8q-4 10-16 9q-13-1-14-11z"
        fill="#f0c9af"
        stroke="#b58b77"
        stroke-width=".8" />
      <ellipse cx="-13" cy="-49" rx="3" ry="4" fill="#e9bda2" />
      <path
        d="M-15-52q-9-16 3-22q8-5 15 0q14-2 16 10q1 6-2 9l-4-9q-10 7-21 1l-2 11z"
        fill="#604b42"
        stroke="#493b37"
        stroke-width="1" />
      <path d="M-11-67q6-7 15-3" fill="none" stroke="#816455" stroke-width="1.4" />
      <ellipse cx="-3" cy="-51" rx="1.6" ry="2.1" fill="#403c3e" />
      <ellipse cx="10" cy="-51" rx="1.6" ry="2.1" fill="#403c3e" />
      <path d="M1-43q3.5 4 7 0" fill="none" stroke="#965e53" stroke-width="1.4" />
      <ellipse cx="-7" cy="-45" rx="3" ry="1.6" fill="#e7a795" opacity=".55" />
      <ellipse cx="13" cy="-45" rx="2.5" ry="1.5" fill="#e7a795" opacity=".55" />
    </g>`
  );
}

function plant(x, y) {
  const [cx, cy] = p(x + 0.5, y + 0.5);
  return `<ellipse
      cx="${cx + 1}"
      cy="${cy + 4}"
      rx="19"
      ry="9"
      fill="#35536c"
      opacity=".14" />
    <path
      d="M${cx - 16} ${cy - 18}q-1 27 15 28q19 0 17-28"
      fill="#a888ba"
      stroke="#77698e"
      stroke-width="1" />
    <path
      d="M${cx - 12} ${cy - 10}q-1 15 9 16"
      fill="none"
      stroke="#c7a7d4"
      stroke-width="3"
      stroke-linecap="round" />
    <ellipse cx="${cx}" cy="${cy - 18}" rx="17" ry="7" fill="#74637f" />
    <path
      d="M${cx - 18} ${cy - 21}q-10-9 0-16q-5-12 7-13q4-13 13-5q12-6 15 5
         q14 0 10 12q8 8-2 15q-6 14-17 9q-17 8-26-7"
      fill="#78a456"
      stroke="#587d46"
      stroke-width="1" />
    <path
      d="M${cx - 14} ${cy - 36}q8-12 17-8m3 9 8-5"
      fill="none"
      stroke="#94b66d"
      stroke-width="3"
      stroke-linecap="round" />
    ${[
      [-10, -29],
      [9, -26],
      [4, -46],
    ]
      .map(
        ([dx, dy]) =>
          `<g fill="#e5b0bc"
            ><circle cx="${cx + dx - 2}" cy="${cy + dy}" r="2.5" /><circle
              cx="${cx + dx + 2}"
              cy="${cy + dy}"
              r="2.5" /><circle cx="${cx + dx}" cy="${cy + dy - 2}" r="2.5" /><circle
              cx="${cx + dx}"
              cy="${cy + dy + 2}"
              r="2.5" /><circle
              cx="${cx + dx}"
              cy="${cy + dy}"
              r="1.5"
              fill="#efdba5"
          /></g>`,
      )
      .join('')}`;
}

function desk(x, y) {
  let art = block(x + 0.08, y + 0.08, 0.25, 0.8, 23, '#9bb5c5', '#8ba5b7', '#718da5');
  art += block(x + 0.68, y + 0.12, 0.25, 0.74, 23, '#a2b9c7', '#90a7b9', '#748ca5');
  const shape = [
    [0.05, 0.05],
    [0.95, 0.05],
    [0.95, 0.95],
    [0.55, 0.95],
    [0.55, 0.52],
    [0.05, 0.52],
  ].map(([dx, dy]) => p(x + dx, y + dy, 27));
  art += poly(
    shape,
    '#bed2d8',
    'stroke="#78919f" stroke-width="1" stroke-linejoin="round"',
  );
  art +=
    line(p(x + 0.72, y + 0.87, 17), p(x + 0.9, y + 0.87, 17), '#526b81', 1.4) +
    line(p(x + 0.72, y + 0.87, 8), p(x + 0.9, y + 0.87, 8), '#526b81', 1.4);
  const [cx, cy] = p(x + 0.52, y + 0.22, 27);
  art += `<path
      d="M${cx} ${cy - 3}v-9"
      stroke="#4d657d"
      stroke-width="2.5" /><path
      d="M${cx - 11} ${cy - 30}l22 10v20l-22-10z"
      fill="#5d708a"
      stroke="#455a73"
      stroke-width="1" /><path
      d="M${cx - 8} ${cy - 26}l16 7v13l-16-7z"
      fill="#b0d4df" />`;
  art += block(x + 0.34, y + 0.42, 0.3, 0.12, 1, '#697a92', '#50647a', '#45596f', 28);
  art +=
    paper(x + 0.08, y + 0.15, 28, 0.22, 0.22) +
    paper(x + 0.71, y + 0.52, 28, 0.18, 0.25);
  return art;
}

function shelf(x, y, width, depth) {
  const w = width - 0.16,
    d = depth - 0.16;
  let art = block(x + 0.08, y + 0.1, w, 0.13, 56, '#72879a', '#526b81', '#465b70');
  art += block(x + 0.08, y + 0.08, 0.12, d, 57, '#c4a384', '#ae8c70', '#94775f');
  art += block(x + width - 0.2, y + 0.08, 0.12, d, 57, '#c4a384', '#ae8c70', '#94775f');
  for (const z of [2, 28])
    art += block(x + 0.08, y + 0.08, w, d, 3, '#a5aeb2', '#8a8e91', '#747d86', z);
  art += block(
    x + 0.07,
    y + 0.07,
    w + 0.02,
    d + 0.02,
    4,
    '#738797',
    '#566c80',
    '#465e75',
    57,
  );

  for (const z of [2, 28]) {
    for (let i = 0; i < 4; i++) {
      const bx = x + 0.25 + i * 0.18;
      art += block(
        bx,
        y + 0.69,
        0.13,
        0.2,
        18,
        ['#7b9db9', '#d4b3ae', '#f1e9d4', '#8799ad'][i],
        ['#5b80a5', '#b79392', '#d9d1b8', '#697c96'][i],
        '#465e79',
        z + 3,
      );
      art += line(
        p(bx + 0.04, y + 0.9, z + 8),
        p(bx + 0.1, y + 0.9, z + 8),
        '#eee7d7',
        2,
      );
    }
    for (let i = 0; i < 4; i++)
      art += paper(x + 1.11, y + 0.62, z + 3 + i * 2, 0.46, 0.27);
  }
  return art;
}

function printer(x, y, width, depth) {
  let art = block(
    x + 0.08,
    y + 0.08,
    width - 0.16,
    depth - 0.16,
    26,
    '#454c5a',
    '#3e4553',
    '#303847',
  );
  art += block(
    x + 0.12,
    y + 0.3,
    width - 0.24,
    depth - 0.55,
    22,
    '#e7e8e6',
    '#bfc6cc',
    '#a9b2c0',
    27,
  );
  art += block(
    x + 0.08,
    y + 0.12,
    width - 0.16,
    0.5,
    5,
    '#717f90',
    '#5c6b7e',
    '#4e5e73',
    47,
  );
  const [cx, cy] = p(x + 0.55, y + 0.25, 50);
  art += `<path
      d="M${cx - 8} ${cy - 1}l5-24 23 11-6 25z"
      fill="#fbfbf3"
      stroke="#87909e"
      stroke-width="1.1" />
    <path
      d="M${cx - 1} ${cy - 17}l10 5m-11 0 10 5"
      stroke="#c2c8ca"
      stroke-width="1" />`;
  art += block(
    x + 0.12,
    y + depth - 0.72,
    width - 0.24,
    0.61,
    5,
    '#596477',
    '#414c60',
    '#354052',
    29,
  );
  art += paper(x + 0.23, y + depth - 0.65, 35, width - 0.46, 0.42);
  const [lightx, lighty] = p(x + 0.92, y + 0.6, 42);
  art += `<circle cx="${lightx}" cy="${lighty}" r="2" fill="#e8c387"/>`;
  return art;
}

function cabinet(x, y) {
  let art = block(x + 0.12, y + 0.12, 0.76, 0.76, 61, '#8195a6', '#60798f', '#4e657e');
  art += poly(
    [
      p(x + 0.17, y + 0.89, 3),
      p(x + 0.82, y + 0.89, 3),
      p(x + 0.82, y + 0.89, 56),
      p(x + 0.17, y + 0.89, 56),
    ],
    '#70869b',
    'stroke="#405a75" stroke-width="1"',
  );
  art += line(p(x + 0.5, y + 0.9, 5), p(x + 0.5, y + 0.9, 55), '#455f79', 1.1);
  art +=
    line(p(x + 0.43, y + 0.91, 27), p(x + 0.43, y + 0.91, 35), '#3e556b', 1.8) +
    line(p(x + 0.57, y + 0.91, 27), p(x + 0.57, y + 0.91, 35), '#3e556b', 1.8);
  return art;
}

function coffee(x, y) {
  let art = block(x + 0.1, y + 0.1, 0.8, 0.8, 25, '#6d8399', '#4c6580', '#3e546e');
  art += block(x + 0.12, y + 0.12, 0.76, 0.4, 35, '#465f7e', '#324e6f', '#2c4563', 27);
  art += block(x + 0.1, y + 0.1, 0.8, 0.46, 5, '#5e7692', '#425d7b', '#344c68', 62);
  art += block(x + 0.15, y + 0.57, 0.7, 0.28, 2, '#8794a3', '#596d84', '#465c77', 27);
  const [cx, cy] = p(x + 0.5, y + 0.72, 30);
  art += `<path
      d="M${cx - 6} ${cy - 7}v9q6 5 12 0v-9"
      fill="#e7cc9b"
      stroke="#ad8e67"
      stroke-width=".8" /><ellipse
      cx="${cx}"
      cy="${cy - 7}"
      rx="6"
      ry="3"
      fill="#866548" /><path
      d="M${cx + 6} ${cy - 5}q8-1 5 5l-5 1"
      fill="none"
      stroke="#d4b481"
      stroke-width="2" />
    <path d="M${cx} ${cy - 25}v8" stroke="#8293a6" stroke-width="3" /><path
      d="M${cx} ${cy - 12}q-4-5 0-10"
      fill="none"
      stroke="#e3eef1"
      stroke-width="1"
      opacity=".9" />`;
  const [tx, ty] = p(x + 0.34, y + 0.53, 52);
  art += `<path d="M${tx - 4} ${ty}l15 8v5l-15-8z" fill="#7997ab" /><circle
      cx="${tx + 17}"
      cy="${ty + 5}"
      r="2"
      fill="#b9cad1" />`;
  return art;
}

export function chargingPad(x, y) {
  const [cx, cy] = p(x + 0.5, y + 0.5);
  return `<ellipse
      cx="${cx}"
      cy="${cy + 2}"
      rx="23"
      ry="12"
      fill="#568a6e"
      stroke="#48765e"
      stroke-width="1" /><ellipse
      cx="${cx}"
      cy="${cy - 1}"
      rx="23"
      ry="12"
      fill="#9fc984"
      stroke="#629b6b"
      stroke-width="1" /><ellipse
      cx="${cx}"
      cy="${cy - 1}"
      rx="19"
      ry="9"
      fill="#8ab977"
      stroke="#c0dda1"
      stroke-width="1.5" /><path
      d="M${cx + 3} ${cy - 7}l-9 7 6 1-2 5 9-7-6-1z"
      fill="#f6efc2" />`;
}

export function spill(x, y) {
  const [cx, cy] = p(x + 0.5, y + 0.5);
  return (
    `<path d="M${cx - 19} ${cy}q-6-6 4-8q-2-9 11-6q6-4 12 3q14-2 12 7
             q10 9-5 10q-6 7-15 3q-18 2-19-9"
      fill="#e8bd81" stroke="#c99b64" stroke-width="1" opacity=".95"/>` +
    paper(x + 0.1, y + 0.65, 1, 0.28, 0.3)
  );
}

export function fixture(item, index) {
  const [x, y] = item.position,
    [width, depth] = item.size || [1, 1];
  if (item.kind === 'plant') return plant(x, y);
  if (item.kind === 'worker') return worker(x, y, index);
  if (item.kind === 'chair') {
    const [cx, cy] = p(x + 0.5, y + 0.5);
    return seat(cx, cy);
  }
  if (item.kind === 'desk') return desk(x, y);
  if (item.kind === 'shelf') return shelf(x, y, width, depth);
  if (item.kind === 'printer') return printer(x, y, width, depth);
  if (item.kind === 'cabinet') return cabinet(x, y);
  if (item.kind === 'coffee') return coffee(x, y);
  const [cx, cy] = p(x + 0.5, y + 0.5);
  return (
    block(x + 0.14, y + 0.14, 0.72, 0.72, 32) +
    `<rect
      x="${cx - 9}"
      y="${cy - 60}"
      width="18"
      height="28"
      rx="7"
      fill="#aed0df"
      stroke="#759aad"
      stroke-width="1" />`
  );
}

export function carriedItemArt(kind, x, y) {
  const icons = {
    coffee: `<path
        d="M6-5h3q7 0 5 6q-1 3-7 2"
        fill="none"
        stroke="#b68a59"
        stroke-width="2.5" /><path
        d="M-8-7h16v11q-8 7-16 0z"
        fill="#fff0d4"
        stroke="#b68a59"
        stroke-width="1.2" /><ellipse
        cy="-7"
        rx="8"
        ry="3"
        fill="#865638"
        stroke="#b68a59"
        stroke-width="1" /><path
        d="M-3-12q-3-3 0-6m6 6q-3-3 0-6"
        fill="none"
        stroke="#f9fcff"
        stroke-width="1.8"
        stroke-linecap="round" />`,
    delivery: `<rect
        x="-8"
        y="-6"
        width="17"
        height="12"
        rx="2"
        fill="#fff9e8"
        stroke="#d4b27f" /><path d="M-7-5l8 6 7-6" fill="none" stroke="#d4b27f" />`,
    clean: `<path
        d="M-8-5h16l-2 12H-6z"
        fill="#9ac8dd"
        stroke="#547e9e" /><path
        d="M-6-5v-3a6 6 0 0 1 12 0v3"
        fill="none"
        stroke="#547e9e"
        stroke-width="1.5" /><ellipse cy="-5" rx="8" ry="2.5" fill="#d4e8ef" />`,
    repair: `<rect
        x="-9"
        y="-5"
        width="19"
        height="13"
        rx="2"
        fill="#7897b3"
        stroke="#405f80" /><path
        d="M-4-5v-4h9v4M-9 0h19"
        fill="none"
        stroke="#405f80"
        stroke-width="1.5" /><rect
        x="-1"
        y="-2"
        width="3"
        height="4"
        rx=".5"
        fill="#f4cf86" />`,
  };
  if (!icons[kind]) return '';
  const itemLabel = {
    coffee: 'Coffee cup',
    delivery: 'Envelope',
    clean: 'Cleaning bucket',
    repair: 'Repair toolkit',
  }[kind];
  return `<g
    class="carried-item"
    data-item="${kind}"
    transform="translate(${x} ${y})"
    ><title>
      ${itemLabel}</title>${icons[kind]}</g>`;
}

export function robotArt(x = 0, y = 0, variant = false) {
  const wheelHubs = [6, 15]
    .map(
      (hx) =>
        `<circle
            cx="${hx}"
            cy="8"
            r="4.5"
            fill="#8c98a2"
            stroke="#303c4c"
            stroke-width="1.2" /><circle
            cx="${hx}"
            cy="8"
            r="1.6"
            fill="#3c4a59" />`,
    )
    .join('');
  return `<g transform="translate(${x} ${y})" class="robot-art">
    <ellipse cx="1" cy="7" rx="25" ry="9" fill="#30465b" opacity=".19" />
    <rect
      x="-22"
      y="-9"
      width="44"
      height="13"
      rx="5"
      fill="#4c5865"
      stroke="#303746"
      stroke-width="1" />
    <path
      d="M-17-17q17-8 34 0v15q-17 8-34 0z"
      fill="#65717d"
      stroke="#485160"
      stroke-width="1" />
    ${[-23, 3]
      .map(
        (wx) =>
          `<g class="wheel-track" transform="translate(${wx} -6)">
            <rect
              width="21"
              height="16"
              rx="8"
              fill="#303845"
              stroke="#222b37"
              stroke-width="1.3" />
            <rect
              x="2"
              y="2"
              width="17"
              height="12"
              rx="6"
              fill="#515d6b"
              stroke="#73808c"
              stroke-width=".8" />
            ${wheelHubs}
            <path
              d="M6 0v2m9-2v2M6 14v2m9-2v2M0 7h2m17 0h2"
              stroke="#7f8b95"
              stroke-width="1.2" />
          </g>`,
      )
      .join('')}
    <path
      d="M-18-30q18-9 36 0v18q-18 9-36 0z"
      fill="${variant ? '#f4ae57' : '#f39b43'}"
      stroke="#bb7a3b"
      stroke-width="1" />
    <path d="M-8-14v-8l14-3v10z" fill="#819997" stroke="#566e72" stroke-width=".8" />
    <path
      d="M-22-35q-3-28 16-33q21-6 28 16l1 19q-1 13-21 16q-22 1-24-18z"
      fill="${variant ? '#ffc273' : '#fbb15e'}"
      stroke="#b97d40"
      stroke-width="1.1" />
    <path
      d="M-17-45q-2-16 9-20"
      fill="none"
      stroke="#ffd79b"
      stroke-width="3"
      stroke-linecap="round"
      opacity=".8" />
    <path
      d="M-11-44q16 1 29-13l2 21q-2 11-15 13q-12 2-15-5z"
      fill="#315456"
      stroke="#5c6c5b"
      stroke-width="1.5" />
    <path
      d="M-5-38v4m17-10v4"
      stroke="#8be6cc"
      stroke-width="3.5"
      stroke-linecap="round" />
    <path
      d="M1-31q5 3 9-3"
      fill="none"
      stroke="#8be6cc"
      stroke-width="1.8"
      stroke-linecap="round" />
    <ellipse
      cx="-17"
      cy="-37"
      rx="3.5"
      ry="6"
      fill="#e4a05b"
      stroke="#c48848"
      stroke-width=".8" />
    <path d="M-18-21q13 10 32 1" fill="none" stroke="#d48e48" stroke-width="1" />
  </g>`;
}
