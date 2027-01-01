// Offline tests for the track runner's decisions (issue #438).
//
// `node --test tests-real/track-plan.test.mjs`. No server, no browser, no network: the only
// file read is the real track catalog in this repository, to check the real reading order.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { trackItems, labMode, parseOnly, itemsToRun, TERMINAL_RESULTS } from './track-plan.mjs';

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
