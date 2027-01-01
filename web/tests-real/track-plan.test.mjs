// Offline tests for the track runner's decisions (issue #438).
//
// `node --test tests-real/track-plan.test.mjs`. No server, no browser, no network: the only
// file read is the real track catalog in this repository, to check the real reading order.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import {
  trackItems,
  labMode,
  labOutcome,
  walkthroughOutcome,
  parseOnly,
  itemsToRun,
  asavDevices,
  isAsavLab,
  otherAsavProjects,
  ownProjects,
  consoleDone,
  terminalPrompt,
  linuxPing,
  TERMINAL_RESULTS
} from './track-plan.mjs';

const REPO = join(import.meta.dirname, '..', '..');

// A fixture track: two modules of lessons and labs, and an extra_practice list that must be
// left out of the reading order.
const fixture = {
  name: 'Fixture Track',
  modules: [
    {
      title: 'First Module',
      items: [{ lesson: 'first-lesson' }, { lab: 'first_lab' }, { lab: 'second_lab' }]
    },
    {
      title: 'Second Module',
      items: [{ lab: 'third_lab' }, { lesson: 'second-lesson' }]
    }
  ],
  extra_practice: [{ lab: 'extra_lab' }, { lesson: 'extra-lesson' }]
};

test('trackItems: module order, item order, numbers, nothing from extra_practice', () => {
  assert.deepEqual(trackItems(fixture), [
    { number: 1, kind: 'lesson', id: 'first-lesson' },
    { number: 2, kind: 'lab', id: 'first_lab' },
    { number: 3, kind: 'lab', id: 'second_lab' },
    { number: 4, kind: 'lab', id: 'third_lab' },
    { number: 5, kind: 'lesson', id: 'second-lesson' }
  ]);
});

test('trackItems: an item that is neither a lesson nor a lab throws', () => {
  const broken = { name: 'Broken', modules: [{ title: 'M', items: [{ lesson: 'ok' }, { video: 'nope' }] }] };
  assert.throws(() => trackItems(broken), /module 1 \("M"\), item 2 is neither a lesson nor a lab/);
  const both = { name: 'Both', modules: [{ items: [{ lesson: 'a', lab: 'b' }] }] };
  assert.throws(() => trackItems(both), /is both a lesson \(a\) and a lab \(b\)/);
  assert.throws(() => trackItems({ name: 'No modules' }), /has no modules list/);
});

test('trackItems: the real rhel9-operations track is 13 items in file order', () => {
  const track = JSON.parse(readFileSync(join(REPO, 'catalogs', 'tracks', 'rhel9-operations.json'), 'utf8'));
  const items = trackItems(track);
  assert.deepEqual(items, [
    { number: 1, kind: 'lesson', id: 'how-a-linux-server-gets-its-network-settings' },
    { number: 2, kind: 'lab', id: 'rhel9_nmcli_static_ip_dns' },
    { number: 3, kind: 'lab', id: 'rhel9_vlan_subinterfaces_nmcli' },
    { number: 4, kind: 'lab', id: 'rhel9_chrony_ntp_hardening_and_drift_validation' },
    { number: 5, kind: 'lesson', id: 'how-systemd-runs-services' },
    { number: 6, kind: 'lab', id: 'rhel9_systemd_service_recovery_journalctl' },
    { number: 7, kind: 'lesson', id: 'how-firewalld-uses-zones' },
    { number: 8, kind: 'lab', id: 'rhel9_firewalld_zones_services_richrules' },
    { number: 9, kind: 'lesson', id: 'why-selinux-says-no' },
    { number: 10, kind: 'lab', id: 'rhel9_selinux_httpd_contexts_restorecon' },
    { number: 11, kind: 'lab', id: 'rhel9_rsyslog_remote_forwarding_queue_hardening' },
    { number: 12, kind: 'lesson', id: 'what-a-container-is' },
    { number: 13, kind: 'lab', id: 'rhel9_podman_systemd_container_autostart' }
  ]);
  assert.equal(items.length, 13);
  assert.equal(items.filter((each) => each.kind === 'lesson').length, 5);
  assert.equal(items.filter((each) => each.kind === 'lab').length, 8);
  assert.deepEqual(
    items.map((each) => each.number),
    [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]
  );
});

test('labMode: walkthrough beats checks, checks beats questions, none is needs-a-look', () => {
  assert.equal(labMode({ walkthrough: true, checks: true, questions: false }), 'walkthrough');
  assert.equal(labMode({ walkthrough: false, checks: true, questions: false }), 'checks');
  assert.equal(labMode({ walkthrough: false, checks: false, questions: true }), 'questions');
  assert.equal(labMode({ walkthrough: false, checks: false, questions: false }), 'needs-a-look');
  assert.equal(labMode({ walkthrough: true, checks: false, questions: true }), 'walkthrough');
  assert.equal(labMode({ walkthrough: false, checks: true, questions: true }), 'checks');
  assert.equal(labMode({}), 'needs-a-look');
});

test('walkthroughOutcome: checks.json judges it, else questions.md, else needs a look', () => {
  // Shape 1: a walkthrough lab with checks.json ends with its checks.
  assert.equal(walkthroughOutcome({ walkthrough: true, checks: true, questions: false }), 'checks');
  // A walkthrough lab with both files: checks win, as labMode already decides for a lab with no
  // walkthrough.
  assert.equal(walkthroughOutcome({ walkthrough: true, checks: true, questions: true }), 'checks');
  // Shape 2: a walkthrough lab with questions.md and no checks.json ends with its questions.
  assert.equal(walkthroughOutcome({ walkthrough: true, checks: false, questions: true }), 'questions');
  // Shape 3: a walkthrough lab with neither is one a person has to look at.
  assert.equal(walkthroughOutcome({ walkthrough: true, checks: false, questions: false }), 'needs-a-look');
  assert.equal(walkthroughOutcome({}), 'needs-a-look');
  assert.equal(walkthroughOutcome(null), 'needs-a-look');
});

test('labOutcome: a walkthrough lab ends with what follows its steps; the other modes end with themselves', () => {
  const checks = { walkthrough: true, checks: true, questions: false };
  const questions = { walkthrough: true, checks: false, questions: true };
  const neither = { walkthrough: true, checks: false, questions: false };
  // All three shapes keep labMode 'walkthrough'; the outcome is the judge after the steps.
  assert.equal(labMode(checks), 'walkthrough');
  assert.equal(labOutcome(labMode(checks), checks), 'checks');
  assert.equal(labMode(questions), 'walkthrough');
  assert.equal(labOutcome(labMode(questions), questions), 'questions');
  assert.equal(labMode(neither), 'walkthrough');
  assert.equal(labOutcome(labMode(neither), neither), 'needs-a-look');
  // Both files on a walkthrough lab: checks win.
  const both = { walkthrough: true, checks: true, questions: true };
  assert.equal(labOutcome(labMode(both), both), 'checks');
  // A lab with no walkthrough is ended by its mode, unchanged.
  assert.equal(labOutcome('checks', { checks: true, questions: true }), 'checks');
  assert.equal(labOutcome('questions', { questions: true }), 'questions');
  assert.equal(labOutcome('needs-a-look', {}), 'needs-a-look');
  // Anything that is not a lab mode is named in the error.
  assert.throws(() => labOutcome('lesson', {}), /"lesson" is not a lab mode/);
});

const items = trackItems(fixture); // 5 items: 1 lesson, 2 lab, 3 lab, 4 lab, 5 lesson
const numbers = (list) => list.map((each) => each.number);

test('itemsToRun: no records runs every item', () => {
  assert.deepEqual(numbers(itemsToRun(items, undefined)), [1, 2, 3, 4, 5]);
  assert.deepEqual(numbers(itemsToRun(items, [])), [1, 2, 3, 4, 5]);
  assert.deepEqual(numbers(itemsToRun(items, {})), [1, 2, 3, 4, 5]);
});

test('itemsToRun: items 1..4 done resumes at 5', () => {
  const records = [
    { item: 1, result: 'passed' },
    { item: 2, result: 'passed' },
    { item: 3, result: 'failed' },
    { item: 4, result: 'needs a look' }
  ];
  assert.deepEqual(numbers(itemsToRun(items, records)), [5]);
  // The same answers keyed by item number.
  assert.deepEqual(numbers(itemsToRun(items, { 1: 'passed', 2: 'passed', 3: 'failed', 4: 'needs a look' })), [5]);
});

test("itemsToRun: a recorded 'not run' is retried, a recorded failed is not", () => {
  const records = { 1: 'passed', 2: 'not run', 3: 'failed', 4: 'needs a look', 5: 'passed' };
  assert.deepEqual(numbers(itemsToRun(items, records)), [2]);
  assert.ok(TERMINAL_RESULTS.includes('failed'));
  assert.ok(!TERMINAL_RESULTS.includes('not run'));
});

test('itemsToRun: only plays just those items, in track order, whatever the records say', () => {
  const records = { 1: 'passed', 2: 'passed', 3: 'passed', 4: 'passed', 5: 'passed' };
  assert.deepEqual(numbers(itemsToRun(items, records, '4,2')), [2, 4]);
  assert.deepEqual(numbers(itemsToRun(items, records, ['5', '5'])), [5]);
  assert.deepEqual(numbers(itemsToRun(items, records, ['1'])), [1]);
  assert.throws(() => itemsToRun(items, records, '6'), /item 6 is not in this track/);
  assert.throws(() => itemsToRun(items, records, '0'), /item 0 is not in this track/);
});

test('parseOnly: numbers, sorting, dedupe, and the numbers that are not item numbers', () => {
  assert.deepEqual(parseOnly('4,5,6', 13), [4, 5, 6]);
  assert.deepEqual(parseOnly('5', 13), [5]);
  assert.deepEqual(parseOnly(['5', '4'], 13), [4, 5]);
  assert.deepEqual(parseOnly('3,3', 13), [3]);
  assert.deepEqual(parseOnly(' 9 , 2 ', 13), [2, 9]);
  assert.throws(() => parseOnly('0', 13), /item 0 is not in this track: it has items 1 to 13/);
  assert.throws(() => parseOnly('14', 13), /item 14 is not in this track: it has items 1 to 13/);
  assert.throws(() => parseOnly('garbage', 13), /"garbage" is not an item number/);
  assert.throws(() => parseOnly('4,x', 13), /"x" is not an item number/);
  assert.throws(() => parseOnly('', 13), /is not an item number/);
  assert.throws(() => parseOnly('4.5', 13), /"4.5" is not an item number/);
});

// ---------------------------------------------------------------------------------------
// The ASAv rule: which labs hold the firewall, and which open projects are one

const ASAV_LABS = ['senk_asav_inside_outside_nat'];

test('asavDevices / isAsavLab: a topology with an ASAv template is an ASAv lab; a router lab is not', () => {
  const templates = {
    asav: { name: 'Cisco ASAv' },
    iol3: { name: 'Cisco IOSvL3' },
    host: { name: 'Linux host' }
  };
  const withAsav = { nodes: { EDGE1: { template: 'iol3' }, ASAV1: { template: 'asav' }, PC: { template: 'host' } } };
  assert.deepEqual(asavDevices(withAsav, templates), ['ASAV1']);
  assert.equal(isAsavLab(withAsav, templates), true);

  const plain = { nodes: { EDGE: { template: 'iol3' }, USER: { template: 'host' } } };
  assert.deepEqual(asavDevices(plain, templates), []);
  assert.equal(isAsavLab(plain, templates), false);

  // A template whose name says ASAv counts even under another key.
  assert.equal(isAsavLab({ nodes: { FW: { template: 'fw9' } } }, { fw9: { name: 'Cisco ASAv 9.18' } }), true);
  // Nothing to go on: no nodes, no topology, no templates.
  assert.equal(isAsavLab({}, templates), false);
  assert.equal(isAsavLab(null, templates), false);
  assert.equal(isAsavLab(withAsav, undefined), true);
});

test('the real catalog: senk_asav_inside_outside_nat holds an ASAv, a plain router lab does not', () => {
  const templates = JSON.parse(readFileSync(join(REPO, 'catalogs', 'device_templates.json'), 'utf8'));
  const topologyOf = (id) =>
    JSON.parse(
      readFileSync(
        join(REPO, 'catalogs', 'topologies', `${JSON.parse(readFileSync(join(REPO, 'catalogs', 'labs', id, 'lab.json'), 'utf8')).topology}.json`),
        'utf8'
      )
    );
  for (const id of ASAV_LABS) {
    assert.equal(isAsavLab(topologyOf(id), templates), true, `${id} holds an ASAv`);
  }
  assert.equal(isAsavLab(topologyOf('rhel9_nmcli_static_ip_dns'), templates), false);
  assert.equal(isAsavLab(topologyOf('ccna_svc_ntp_wrong_server'), templates), false);
});

test('otherAsavProjects: another run\'s ASAv lab is a wait; this run\'s own and other labs are not', () => {
  const own = 'NetOpsLabs_track-rhel9-oper_';
  const names = [
    `${own}senk_asav_inside_outside_nat_1a2b3c4d`, // this run's own ASAv lab
    `${own}rhel9_nmcli_static_ip_dns_9f8e7d6c`, // this run's own other lab
    'NetOpsLabs_browser_senk_asav_inside_outside_nat_1234abcd', // npm run test:real's
    'NetOpsLabs_other_run_ccna_security_asav_nat_aabbccdd_senk_asav_inside_outside_nat', // another track's
    'NetOpsLabsTrial_x_senk_asav_inside_outside_nat', // a trial run's
    'NetOpsLabs_browser_rhel9_nmcli_static_ip_dns_00000000', // an ASAv-free lab
    'MyProject_senk_asav_inside_outside_nat' // no NetOpsLabs prefix at all, but the lab is there
  ];
  assert.deepEqual(otherAsavProjects(names, own, ASAV_LABS), [
    'NetOpsLabs_browser_senk_asav_inside_outside_nat_1234abcd',
    'NetOpsLabs_other_run_ccna_security_asav_nat_aabbccdd_senk_asav_inside_outside_nat',
    'NetOpsLabsTrial_x_senk_asav_inside_outside_nat',
    'MyProject_senk_asav_inside_outside_nat'
  ]);
  // A name that only carries the id as part of a longer word is not this lab: a project for
  // some other lab whose name happens to start with it.
  assert.deepEqual(otherAsavProjects(['NetOpsLabs_browser_xsenk_asav_inside_outside_nat_1234abcd'], own, ASAV_LABS), []);
  // But an id that is a whole run of words inside a longer name does count: waiting is the safe
  // side of the rule, and the wait ends after 15 minutes.
  assert.equal(
    otherAsavProjects(['NetOpsLabs_browser_senk_asav_inside_outside_nat_extra_1234abcd'], own, ASAV_LABS).length,
    1
  );
  // No own prefix: nothing is this run's, so waiting is the safe answer.
  assert.equal(otherAsavProjects([`${own}senk_asav_inside_outside_nat_1a2b3c4d`], '', ASAV_LABS).length, 1);
  assert.deepEqual(otherAsavProjects([], own, ASAV_LABS), []);
});

// ---------------------------------------------------------------------------------------
// Whose projects are whose: a track run compares only the names that start its own prefix

test('ownProjects: only the names that start this run\'s prefix, from the whole server list', () => {
  const own = 'NetOpsLabs_track-rhel9-oper_';
  const names = [
    `${own}rhel9_nmcli_static_ip_dns_1a2b3c4d`, // this run's own lab
    `${own}senk_asav_inside_outside_nat_5e6f7a8b`, // this run's own ASAv lab
    'NetOpsLabs_browser_rhel9_nmcli_static_ip_dns_00000000', // npm run test:real's
    'NetOpsLabsTrial_x_rhel9_nmcli_static_ip_dns', // a trial run's
    'NetOpsLabs_track-ccna_senk_asav_inside_outside_nat_1234abcd', // another track's
    'NetOpsLabs_handmade_lab', // a person's, made by hand
    'MyProject'
  ].sort();
  assert.deepEqual(ownProjects(names, own), [
    `${own}rhel9_nmcli_static_ip_dns_1a2b3c4d`,
    `${own}senk_asav_inside_outside_nat_5e6f7a8b`
  ]);
});

test('ownProjects: a hyphenated instance, a prefix that is only a start of another, and no project at all', () => {
  // The instance carries a hyphen: NetOpsLabs_track-rhel9_ takes that instance's labs and not
  // NetOpsLabs_track-rhel93_'s or NetOpsLabs_track_rhel9_'s.
  const hyphen = 'NetOpsLabs_track-rhel9_';
  const names = [
    'NetOpsLabs_track-rhel9_rhel9_chrony_ntp_hardening_and_drift_validation_aaaa0001',
    'NetOpsLabs_track-rhel93_rhel9_chrony_ntp_hardening_and_drift_validation_aaaa0002',
    'NetOpsLabs_track_rhel9_rhel9_chrony_ntp_hardening_and_drift_validation_aaaa0003'
  ];
  assert.deepEqual(ownProjects(names, hyphen), [names[0]]);

  // The trailing underscore is part of the prefix: `NetOpsLabs_track_` must not take
  // `NetOpsLabs_track-rhel9_*`, and `NetOpsLabs_rhel9` must not take `NetOpsLabs_rhel9_extra_*`.
  assert.deepEqual(ownProjects(['NetOpsLabs_track-rhel9_x', 'NetOpsLabs_track_other_x'], 'NetOpsLabs_track_'), [
    'NetOpsLabs_track_other_x'
  ]);
  assert.deepEqual(ownProjects(['NetOpsLabs_rhel9_extra_x'], 'NetOpsLabs_rhel9'), ['NetOpsLabs_rhel9_extra_x']);

  // Nothing on the server, and nothing this run made.
  assert.deepEqual(ownProjects([], hyphen), []);
  assert.deepEqual(ownProjects(['NetOpsLabs_browser_x', 'NetOpsLabsTrial_y'], hyphen), []);
});

test('ownProjects: an empty or missing prefix owns nothing, and a name that is not text is skipped', () => {
  const names = ['NetOpsLabs_browser_x', 'NetOpsLabs_track-rhel9_y'];
  // A run that names no prefix never takes a project for its own: no comparison of the whole
  // list by accident.
  assert.deepEqual(ownProjects(names, ''), []);
  assert.deepEqual(ownProjects(names, '   '), []);
  assert.deepEqual(ownProjects(names, undefined), []);
  assert.deepEqual(ownProjects(names, null), []);
  // Rubbish in the list does not make the filter throw.
  assert.deepEqual(ownProjects([null, 42, { name: 'NetOpsLabs_track-rhel9_z' }, 'NetOpsLabs_track-rhel9_y'], 'NetOpsLabs_track-rhel9_'), [
    'NetOpsLabs_track-rhel9_y'
  ]);
  assert.deepEqual(ownProjects(null, 'NetOpsLabs_track-rhel9_'), []);
});

// ---------------------------------------------------------------------------------------
// When a console has finished with a command: the decide-if-done decision (issue #438)

// The console text of item 11 of the rhel9-operations track, from the run that failed:
// `/home/edunbar/netops-lab-track-438-tools/data/transcripts/` COLLECTOR, the last two lines.
// BusyBox's shell wrote the job's `punt!` AFTER the prompt that `kill %1` brought back.
const COLLECTOR_AFTER_KILL = 'kill %1\n/ # punt!';

test('terminalPrompt / linuxPing: the prompts and the ping output the runner has always known', () => {
  for (const prompt of ['/ #', '[cloud-user@localhost ~]$', 'R1#', 'VPCS>', '[root@host ~]#']) {
    assert.equal(terminalPrompt.test(prompt), true, `${prompt} is a prompt`);
  }
  // Not a prompt as a whole line: the late job line is the prompt plus output.
  for (const not of ['/ # punt!', 'R1# more', '', '[cloud-user@localhost ~]$ [  OK  ] Finished']) {
    assert.equal(terminalPrompt.test(not), false, `${JSON.stringify(not)} is not a whole-line prompt`);
  }
  // iputils and BusyBox ping lines; a command that merely says "ping" is not one.
  assert.equal(linuxPing.test('PING 10.150.50.1 (10.150.50.1) 56(84) bytes of data.\n'), true);
  assert.equal(linuxPing.test('64 bytes from 10.150.50.1: icmp_seq=1 ttl=64 time=0.5 ms'), true);
  assert.equal(linuxPing.test('[cloud-user@localhost ~]$ ping 10.150.50.1\n'), false);
});

test('consoleDone: a console that ends at a plain prompt is done', () => {
  assert.equal(consoleDone('kill %1\n/ #', 'kill%1'), 'done');
  assert.equal(consoleDone('[cloud-user@localhost ~]$ ip route\ndefault via 10.150.50.1\n[cloud-user@localhost ~]$ ', 'iproute'), 'done');
  // The prompt's own trailing space and the console's trailing blank lines are ignored.
  assert.equal(consoleDone('R1# show ip int brief\nGi0/0 up up\nR1#\n\n\n', 'showipintbrief'), 'done');
});

test('consoleDone: a prompt followed by a background job\'s late output is done (#438 item 11)', () => {
  // The exact console tail the run failed on: the prompt came back, the dying job printed after it.
  assert.equal(consoleDone(COLLECTOR_AFTER_KILL, 'kill%1'), 'done');
  // The same tail with the prompt that arrived before the command, as the transcript shows it.
  const transcript = [
    '/ # tail -n 5 /tmp/lab-syslog.log',
    '<133>Jan  1 21:28:36 localhost cloud-user[1979]: forwarding-works',
    '/ # kill %1',
    '/ # punt!'
  ].join('\n');
  assert.equal(consoleDone(transcript, 'kill%1'), 'done');
  // The job printed after the prompt and then went on, or printed on lines of its own: the shell
  // is at its prompt, so the learner's command is finished either way.
  assert.equal(consoleDone('kill %1\n/ # punt!\n/ # ', 'kill%1'), 'done');
  assert.equal(consoleDone('kill %1\n/ #\npunt!', 'kill%1'), 'done');
});

test('consoleDone: a command still running has its echo and no prompt after it', () => {
  assert.equal(consoleDone('sleep 30\n', 'sleep30'), 'running');
  assert.equal(consoleDone('sudo tail -f /var/log/messages\nJan 1 21:28:36 localhost systemd[1]: Started\n', 'sudotail-f/var/log/messages'), 'running');
  // Output that merely looks like a prompt does not end the wait: the prompt has to come after
  // the echo, and this line is the echo's own line.
  assert.equal(consoleDone('/ # kill %1\nstill going\nmore output\n', 'kill%1'), 'running');
});

test('consoleDone: a prompt that came before the echo does not end the wait', () => {
  // A prompt from before the click, or between two commands, is not this command's.
  assert.equal(consoleDone('/ #\nkill %1\n', 'kill%1'), 'running');
  assert.equal(consoleDone('/ #\n/ # kill %1\n/ # punt!', 'kill%1'), 'done');
  assert.equal(consoleDone('/ # kill %1', 'kill%1'), 'running');
  // The echo is not on the console at all yet.
  assert.equal(consoleDone('/ #\n', 'kill%1'), 'no echo');
  assert.equal(consoleDone('', 'kill%1'), 'no echo');
});

test('consoleDone: a Linux ping still printing is ping, and a prompt back after it is done', () => {
  const ping = [
    '[cloud-user@localhost ~]$ ping 10.150.50.1',
    'PING 10.150.50.1 (10.150.50.1) 56(84) bytes of data.',
    '64 bytes from 10.150.50.1: icmp_seq=1 ttl=64 time=0.512 ms',
    ''
  ].join('\n');
  assert.equal(consoleDone(ping, 'ping10.150.50.1', true), 'ping');
  // The same console for a command that may not leave a ping running: it is still running.
  assert.equal(consoleDone(ping, 'ping10.150.50.1'), 'running');
  assert.equal(consoleDone(ping, 'ping10.150.50.1', false), 'running');
  // Ping output, but the prompt came back (a counted ping that has finished): done, not ping.
  const finished = `${ping}[cloud-user@localhost ~]$ `;
  assert.equal(consoleDone(finished, 'ping10.150.50.1', true), 'done');
});

test('consoleDone: an echo that wraps across lines still counts, and nothing to look for means no echo wait', () => {
  // A long command wraps on the console: its echo is matched with the whitespace taken out.
  const wrapped = [
    'sudo tail -n 5 /var/log/mess',
    'ages',
    'Jan  1 21:27:50 localhost systemd[1]: systemd-hostnamed.service: Deactivated successfully.',
    '[cloud-user@localhost ~]$ '
  ].join('\n');
  assert.equal(consoleDone(wrapped, 'sudotail-n5/var/log/messages'), 'done');
  // No echo given (an empty command): the wait is only for the prompt.
  assert.equal(consoleDone('/ #', ''), 'done');
  assert.equal(consoleDone('/ # kill %1', ''), 'running');
});

