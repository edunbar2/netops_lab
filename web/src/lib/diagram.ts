import type { Diagram, Device } from './api';

export interface PlacedDevice extends Device {
  left: number;
  top: number;
}
/** Give every value its place in line. Values that are close together share one. */
function lineUp(values: number[]) {
  const places = new Map<number, number>();
  let place = -1;
  let start = -Infinity;
  for (const value of [...new Set(values)].sort((a, b) => a - b)) {
    if (value - start > SAME_PLACE) {
      place += 1;
      start = value;
    }
    places.set(value, place);
  }
  return { of: (value: number) => places.get(value)!, count: place + 1 };
}

/** From this many rows on, the devices are drawn flat, so that the lab still fits its panel. */
export const TALL = 4;

/** Catalog positions this close are one row or column. */
const SAME_PLACE = 60;

/** A place in line as percent of the panel, or the middle if there is only one. */
function spread(place: number, count: number, from: number, to: number) {
  return count === 1 ? (from + to) / 2 : from + (place / (count - 1)) * (to - from);
}

export function shortPort(name: string) {
  return name
    .replace(/^GigabitEthernet/, 'Gi')
    .replace(/^TenGigabitEthernet/, 'Te')
    .replace(/^Ethernet/, 'e');
}

/** Place the devices in a wide panel, in percent of its size.
 *
 * Rows and columns are spread evenly, so devices that the catalog draws close together don't end up
 * on top of each other. `columns` and `rows` say how much room the picture needs.
 */
export function placeDevices({ devices, links }: Diagram) {
  const extent = (values: number[]) => Math.max(...values) - Math.min(...values);
  const width = extent(devices.map((device) => device.x));
  const height = extent(devices.map((device) => device.y));
  // Labs are drawn from top to bottom. The panel is wide, so a tall lab is turned on its side.
  const turned = height > width * 0.6;
  const across = lineUp(devices.map((device) => (turned ? device.y : device.x)));
  const down = lineUp(devices.map((device) => (turned ? device.x : device.y)));
  const taken = new Set<string>();
  let rows = down.count;
  const placed: PlacedDevice[] = [];
  const cells = devices.map((device) => {
    const column = across.of(turned ? device.y : device.x);
    let row = down.of(turned ? device.x : device.y);
    // Two devices in one cell: the second moves down to the next free one.
    while (taken.has(`${column},${row}`)) row += 1;
    taken.add(`${column},${row}`);
    rows = Math.max(rows, row + 1);
    return { device, column, row };
  });
  for (const { device, column, row } of cells) {
    placed.push({ ...device, left: spread(column, across.count, 12, 88), top: rows < TALL ? spread(row, rows, 18, 82) : spread(row, rows, 12, 88) });
  }

  const byName = new Map(placed.map((device) => [device.name, device]));
  const cables = links.flatMap((link) => {
    const a = byName.get(link.a);
    const b = byName.get(link.b);
    return a && b ? [{ a, b, a_port: link.a_port, b_port: link.b_port }] : [];
  });
  return { devices: placed, cables, columns: across.count, rows };
}

interface Size {
  width: number;
  height: number;
}

/** Where to write a port's name: beside its cable, just outside the box of its device.
 *
 * The two ends of a cable take different sides, so that their names don't meet. All in pixels, because whether a name is clear of a box depends on the size of the panel.
 */
export function placePort(
  from: PlacedDevice,
  to: PlacedDevice,
  name: string,
  panel: Size,
  box: Size,
  side: -1 | 1
) {
  const x = (from.left * panel.width) / 100;
  const y = (from.top * panel.height) / 100;
  const dx = (to.left * panel.width) / 100 - x;
  const dy = (to.top * panel.height) / 100 - y;
  const length = Math.hypot(dx, dy) || 1;
  const across = Math.abs(dx) / length;
  const down = Math.abs(dy) / length;
  const label = shortPort(name);
  // How far along the cable until a shape of this half size, around the device, is left behind.
  const clear = (halfWidth: number, halfHeight: number) => Math.min(halfWidth / across, halfHeight / down);
  const distance = Math.min(clear(box.width / 2 + label.length * 4 + 4, box.height / 2 + 10), length / 2);
  // Above and below a cable that runs across, left and right of one that runs down.
  const flat = across > down;
  return {
    name: label,
    x: x + (dx / length) * distance + (flat ? 0 : side * (label.length * 4 + 6)),
    y: y + (dy / length) * distance + (flat ? side * 10 : 0)
  };
}
