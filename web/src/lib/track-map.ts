/**
 * Where each track stands on the home page, read from left to right.
 * A track that is missing here is still shown, under "More tracks".
 */
export const START_HERE = 'it-foundations';
export const START_TOPICS = ['IP addresses', 'DNS and DHCP', 'Web servers', 'Reading logs', 'Writing a good ticket'];

/** The first track leads into all three rows. */
export const FOUNDATION_ROWS: [string, string][] = [
  ['linux-foundations', 'rhel9-operations'],
  ['troubleshooting-foundations', 'network-troubleshooting'],
  ['security-foundations', 'secure-enclave-networking']
];
export const NETWORKING_ROW: [string, string, string] = ['ccna-foundations', 'ccnp-encor', 'ccnp-enarsi'];
export const NETWORKING_EXTRA = 'network-automation';

export const ON_THE_MAP = [START_HERE, ...FOUNDATION_ROWS.flat(), ...NETWORKING_ROW, NETWORKING_EXTRA];
