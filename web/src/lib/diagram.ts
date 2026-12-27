import type { Diagram, Device } from './api';

export interface PlacedDevice extends Device {
  left: number;
  top: number;
}
export interface PlacedPort {
  name: string;
  left: number;
  top: number;
}

/** Fit a value between two edges, or in the middle if every value is the same. */
function fit(value: number, all: number[], from: number, to: number) {
  const low = Math.min(...all);
  const high = Math.max(...all);
  return high === low ? (from + to) / 2 : from + ((value - low) / (high - low)) * (to - from);
}

export function shortPort(name: string) {
  return name
    .replace(/^GigabitEthernet/, 'Gi')
    .replace(/^TenGigabitEthernet/, 'Te')
    .replace(/^Ethernet/, 'e');
}

/** Place the devices in a wide panel, in percent of its size. */
export function placeDevices({ devices, links }: Diagram) {
  const extent = (values: number[]) => Math.max(...values) - Math.min(...values);
  const width = extent(devices.map((device) => device.x));
  const height = extent(devices.map((device) => device.y));
  // Labs are drawn from top to bottom. The panel is wide, so a tall lab is turned on its side.
  const turned = height > width * 0.6;
  const across = devices.map((device) => (turned ? device.y : device.x));
  const down = devices.map((device) => (turned ? device.x : device.y));
  const placed: PlacedDevice[] = devices.map((device, index) => ({
    ...device,
    left: fit(across[index], across, 14, 86),
    top: fit(down[index], down, 25, 75)
  }));

  const byName = new Map(placed.map((device) => [device.name, device]));
  const cables = links.flatMap((link) => {
    const a = byName.get(link.a);
    const b = byName.get(link.b);
    return a && b ? [{ a, b, a_port: link.a_port, b_port: link.b_port }] : [];
  });
  const along = (from: PlacedDevice, to: PlacedDevice, name: string): PlacedPort => ({
    name: shortPort(name),
    left: from.left + (to.left - from.left) * 0.35,
    top: from.top + (to.top - from.top) * 0.35
  });
  const ports = cables.flatMap(({ a, b, a_port, b_port }) => [
    ...(a_port ? [along(a, b, a_port)] : []),
    ...(b_port ? [along(b, a, b_port)] : [])
  ]);
  return { devices: placed, cables, ports };
}
