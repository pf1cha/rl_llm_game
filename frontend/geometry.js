export const p = (x, y, z = 0) => [460 + (x - y) * 33, 108 + (x + y) * 19 - z];
export const points = (list) => list.map((q) => q.join(',')).join(' ');
export const poly = (list, fill, extra = '') =>
  `<polygon points="${points(list)}" fill="${fill}" ${extra}/>`;

export function block(
  x,
  y,
  width = 0.8,
  depth = 0.8,
  height = 27,
  top = '#a5bdce',
  left = '#7895b0',
  right = '#607c98',
  z = 0,
) {
  const a = p(x, y, z),
    b = p(x + width, y, z),
    c = p(x + width, y + depth, z),
    d = p(x, y + depth, z);
  const up = (q) => [q[0], q[1] - height];
  return (
    `<g stroke="#3b526b" stroke-opacity=".35" stroke-width=".8" stroke-linejoin="round">` +
    poly([d, c, up(c), up(d)], left) +
    poly([b, c, up(c), up(b)], right) +
    poly([up(a), up(b), up(c), up(d)], top) +
    '</g>'
  );
}
