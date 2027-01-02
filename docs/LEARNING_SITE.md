# The learning site

The learning site runs in a browser. A learner picks a track, reads a lesson, starts a lab, works in its consoles, and removes it from GNS3 again, all on one site. It is the start of release 0.5.0.

Six tracks have a path: CCNA Foundations, CCNP ENCOR, CCNP ENARSI, Network Troubleshooting, Secure Enclave Networking and RHEL9 Operations. Every lab is in a path or in a track’s extra practice. So far 31 of the 237 labs have written steps. The others start in Challenge mode.

A learner can join several tracks under **My tracks** and leave them again. Starting a lab or finishing a lesson joins its track too. **My tracks** in the header shows where each one stands. The home page leads with the track used last, lists only the three used last, and a lab that is in two tracks counts as done in both. Leaving a track keeps the progress.

Each track shows how much of every module is done, the time left, and a **suggested next** lab or lesson with the reason for it. The suggestion goes on from what the learner did last:

- A lab that was finished without being solved is suggested again, until they work on something else. The track page keeps listing it under **Not solved yet**.
- Otherwise it is the next item in the path that isn't done. What was skipped earlier is suggested once the end of the path is reached.
- After the path come its extra practice and the tracks it leads to.

A lab that is removed before its devices are ready doesn't count as tried. The rules are in `_suggest` in `netops_labs/learning/student_view.py`, and the sentences are in `web/src/lib/progress.ts`.

A track can have a **skill check**: a few quick questions about each module, which suggest where to start. CCNA Foundations has the first one, with 18 questions.

- A module counts as known with at most one question missed. The suggestion starts at the first module that isn't known, and leaves the known ones until after the extra practice.
- It is only a suggestion. Nothing is locked, known modules don't count as done, and a learner who works in one anyway gets its next item suggested as usual.
- The result can be replaced by taking the check again, or dropped. The site saves which modules were known, not the answers.

## Start it

You need Python 3.10 or later, Node.js 22 or later, and a GNS3 2.2 server.

```bash
python -m pip install -r install/requirements-web.txt
cd web
npm ci
npm run build
cd ..
python -m netops_labs.web --server http://your-gns3-server
```

Then open <http://127.0.0.1:8600>. Without `--server`, the site uses the server from the app's settings.

- `--host 0.0.0.0 --allowed-host labs.example` lets other computers open the site at `http://labs.example:8600`. There are no accounts yet, so anyone who can open it can use its labs. Only do this on a network you trust.
- `--backup-dir` names a folder for nightly copies of the database. [What the site needs from storage](STORAGE.md) explains backups and restoring.
- `--instance home` gives the site a short name, which is part of the names of its labs. Use it when two sites share a GNS3 server.
- `--data-dir` says where progress and notes are kept. The default is `data/` in the app's own folder.

Each option can also come from the environment, such as `NETOPS_BACKUP_DIR`. `--help` shows the names. To run the site in a container, see [Run the learning site on Kubernetes](../deploy/kubernetes/README.md).

To name the servers in the settings, use a list. Each lab remembers the server it was started on. New labs use the first one.

```json
"gns3_servers": [
  {"id": "main", "name": "Main server", "url": "http://gns3.example"}
]
```

## Try the newest version on a Mac or Linux computer

One command gets the newest `main`, builds it and runs it. It needs Git and Python 3.10 or later. It brings its own copy of Node.js, so you don't have to install that. Name your GNS3 server the first time only.

```bash
bash tools/run_latest.sh --server http://your-gns3-server
```

| To | Run |
| --- | --- |
| Run the newest `main` | `bash tools/run_latest.sh` |
| Try pull request 32 before it is merged | `bash tools/run_latest.sh 32` |
| Stop | Control-C |

Then open <http://127.0.0.1:8600>. Only this computer can open it.

- Everything is in `~/.netops-labs-latest`. The command changes nothing in your clone, so your own work and branches are safe. It copies `config/app_config.local.json` and `config/template_overrides.local.json` from the clone if they exist.
- Progress stays between runs, also when you switch between `main` and a pull request. Labs are named `NetOpsLabs_latest_…` on the GNS3 server, and keep running when you stop the site.
- The database is copied to the `backups` folder before a different version starts. If a pull request changed the database, `main` may refuse to open it. Go back to a copy with `NETOPS_RESTORE=learning-latest-….sqlite3 bash tools/run_latest.sh`, with the name of the file.
- A pull request's code runs on your computer. Only try the ones you trust.
- To remove it all, finish your labs and delete the folder.

## Work on it without a GNS3 server

A pretend GNS3 server stands in for the real one. The devices of the VLAN lab answer its commands, and the devices of other labs only accept their settings. Run each line in its own terminal:

```bash
python -m tests.support.stand_in_server
python -m netops_labs.web --server http://127.0.0.1:38000
cd web && npm run dev
```

Vite prints the address to open, and shows changes to the pages at once.

Checks:

```bash
python -m unittest discover -s tests    # The service. Also needs httpx.
cd web
npm run check                           # Types and accessibility.
npm run build && npm test               # The whole path in a browser.
```

`npm test` needs Playwright's browser (`npx playwright install chromium`), or the path of another Chromium in `CHROMIUM_PATH`.

## Run the browser checks against a real GNS3 server

`npm test` uses the pretend server. The specs in `web/tests-real/` use a real one, built and started for them:

```bash
cd web
NETOPS_GNS3_SERVER=http://<server> npm run test:real
```

`NETOPS_GNS3_SERVER` is the only place the server's address comes from; there is no default, and `npm run test:real` stops with exit code 2 when it is not set. The run then builds the pages, starts the site on port 8602 with a fresh temporary data folder and `--instance browser`, and runs the specs one at a time. It needs `npm ci` in `web/`, Playwright's browser, and a `python3` that has the site's packages (`install/requirements-web.txt`).

- It runs only between 07:00 and 23:30 in New York, worked out with `America/New_York` rather than the computer's own clock. Outside those hours it refuses to start; at 23:30 it stops, cleans up and exits 2.
- It refuses to start while the server has a project named `NetOpsLabsTrial_*` or `NetOpsLabs_browser_*`, and names that project in the message.
- It remembers the server's project list before the run. Afterwards it removes every lab the run made (`NetOpsLabs_browser_*` only, and the run adds no other) also when a spec fails, times out, or the run is stopped with Ctrl+C, and then checks the project list is what it was. If anything is left over or missing, the run fails and prints the difference.
- Exit code 0 means every item passed or was not run, 1 that a check failed, and 2 that the run could not start or finish. A spec whose title starts with `N:` counts as item N; the ten items of issue #259 are listed 1 to 10. An item is `not run` when it has no spec, or when its spec skips itself at run time because the thing it needs is not there: item 9 looks for a lab with no check at run time and skips when the catalog has none any more, so the results say `not run` and give the reason, never passed or failed. A `not run` item does not fail the run: 0 needs every item to have passed or been not run, and a run in which no item ran at all exits 2.
- `web/browser-results/` holds everything it writes: `results.md` and `results.json` (the commit, then items 1 to 10 as passed, failed with the message, or not run), Playwright's own `report.json`, a screenshot of each failure under `artifacts/`, and `site.log`. It is gitignored, so results, screenshots, logs and traces are never committed, and traces are off. The server's address is written as `<server>` in all of it and in everything the run prints.

## Play a whole track against a real GNS3 server

`npm run test:track -- <track>` plays one track, one learner, item by item, in a real browser: every lesson and every lab the track lists in `catalogs/tracks/<track>.json`, in that order. It is the track runner, and its spec titles each test `<number>: <kind> <id>`:

```bash
cd web
NETOPS_GNS3_SERVER=http://<server> npm run test:track -- rhel9-operations
```

It needs what `npm run test:real` needs (`npm ci` in `web/`, Playwright's browser, a `python3` with the site's packages from `install/requirements-web.txt`) and `NETOPS_GNS3_SERVER`: there is no default, and the run stops with exit code 2 when it is not set. The server's address is written as `<server>` in everything it prints and writes.

- **Each run is its own site.** `--instance` names the site's `--instance` (up to 20 lowercase letters, digits and hyphens, never `browser`), `--port` its port (default 8603) and `--data-dir` its folder (default `web/track-data/<instance>`). The default instance is the track id with `track-` in front, cut to 20 characters. Two tracks can therefore run side by side, each on its own port and its own data folder.
- **It plays the items in order.** It builds the pages once, starts the site once, waits for `/api/tracks`, and then runs one Playwright process per item (`node node_modules/@playwright/test/cli.js test --config tests-real/track-config.ts --grep ...`), with the item's track, kind, id and data folder in the `NETOPS_TRACK_*` environment. A failed item, or a browser that crashes, is recorded and the next item plays: it does not stop the run. A stop signal (Ctrl+C) or the 23:30 deadline does stop it; the cleanup and the results still happen.
- **It only touches its own labs.** It refuses to start (exit 2, naming the project) while the server has a project whose name starts `NetOpsLabs_<instance>_`; `NetOpsLabsTrial_*`, another instance's projects and `NetOpsLabs_browser_*` do not stop it. It removes every lab whose name starts its own prefix after each item and at the end — also when an item fails, on Ctrl+C and at 23:30 — and then compares only the names that start `NetOpsLabs_<instance>_` with the ones it noted before the run, printing any difference. After each lab finishes, the item's own spec checks the same names again, so another run's labs or a person's project made during the item never count: two tracks can run side by side and neither fails the other.
- **45 minutes for a lab item.** Each lab item may take 45 minutes in all; the wait for "Open the lab" alone can be 10 minutes, and slow labs (NTP, NX-OS, long walkthroughs) need the rest. A lab whose topology holds an ASAv raises that to 90 minutes, because it may first wait 15 minutes for the firewall to be free. A lesson item finishes in seconds.
- **How each lab is played.** A lesson is read and its quick questions answered. A walkthrough lab is played along its steps, and what finishes it comes from the files it ships: its `checks.json` when it has one (Check my work, "It all works. You solved it!", finish), its `questions.md` when it has questions instead (every question answered in the QuestionsPanel, then finish), and `needs a look` — the screen saved as the item's screenshot for a person to judge — when it has neither. A lab with no walkthrough is played by its files alone, used in this order:
- **A lab with `checks.json`.** It types the `solution` commands of `checks.json` into each device's console — the same console the walkthrough uses — presses Check my work, waits for the site to say it all works, and then finishes.
- **A lab with `questions.md`.** It opens the QuestionsPanel with Check my work and answers every question the way a learner does: one option per question, submitted, a wrong answer tried again with another option until the site says every answer is right; then it finishes. A walkthrough lab with `questions.md` and no `checks.json` is answered the same way after its steps.
- **A lab with no check at all.** It is started, its steps followed if it has any, its screen saved as the item's screenshot, and the item recorded as `needs a look` for a person to judge; the lab is then finished and removed and the site does not count it solved.
- **One ASAv lab at a time.** A lab whose topology holds an ASAv asks the GNS3 server for its project list first and waits while another run has an ASAv lab open (asked every 20 s, for 15 minutes at most). If the firewall is still busy it is not started and is recorded as `not run`; a later run tries it again.
- **07:00-23:30 in New York.** Like `npm run test:real`, worked out with `America/New_York` rather than the computer's own clock: outside those hours the runner refuses to start, and at 23:30 it stops, cleans up and exits 2.
- **`--only` and resume.** `--only 4,5,6` (or `--only 4 --only 5`) plays just those item numbers again, in track order. Without it, a run with the same `--data-dir` continues where the last one stopped: an item whose record in `<data-dir>/items/<number>.json` says `passed`, `failed` or `needs a look` is not played again. `--help` lists the options.
- **Four per-item results.** `passed`; `failed`, with the message; `needs a look` — a lab with no check to judge it, so a person judges the screenshot; and `not run` — an item that has not been played, or whose spec skipped itself and said why. Neither `needs a look` nor `not run` is a failure, and a run in which nothing ran at all exits 2.
- **Exit codes:** 0 when no item failed, 1 when an item failed, and 2 when the run could not start or finish (a bad argument, a track file that is missing, `NETOPS_GNS3_SERVER` unset, outside 07:00-23:30, the site did not start, the run was stopped, a lab that could not be removed, nothing ran at all).
- **Where the results go:** all of it is in `web/track-data/<instance>/`, which is gitignored, so nothing there is ever committed. `results.md` and `results.json` hold one entry per item of the track in order — result, warnings, seconds, the commit, message — with the totals and the exit code in the markdown; both are rewritten after each item, so a run that is killed keeps what finished. The folder also holds `items/<number>.json` (what the spec of that item recorded, and what a resume reads), `report-<number>.json` (Playwright's own report for that item), the site's own output in `site.log` (where it explains a failed GNS3 request), a screenshot per item under `screenshots/`, the lab's transcript under `transcripts/<lab id>.txt`, and Playwright's `artifacts/`.

## Search for a lab

The header of every page has a search box, which opens `/search?q=…`. The page lists the labs whose title, ticket, topic or tags start with every word you typed, and can be narrowed by difficulty, kind and “Guided steps only”. The words and the filters are in the address, so a reload or Back shows the same list again. A result holds only what the site already shows; the topic, the tags, the ticket, the hints and the steps are left out by `netops_labs/learning/student_view.py`, not by the page. `GET /api/search` returns that list.

## Check my work

**Check my work** on the lab page asks the devices whether the lab is solved. It uses the lab's [`checks.json`](LAB_CHECKS.md), so only labs with that file can be checked. The others say so before and after they start.

Just-look labs have no devices to check, so a lab can have `catalogs/labs/<lab>/questions.md` instead of `checks.json`. **Check my work** then asks those questions. The server grades each answer and sends no right answer or explanation to the browser before the learner answers or when the answer is wrong. Getting every answer right counts as solving the lab.

- **The result** lists the titles of the checks, in the order of the file, with what works and what doesn't. A different solution that works also passes, because nothing but the checks decides.
- **The hint** appears only after a check fails. The site then compares the devices with what the lab builder makes for the start and for the finished lab, and with what they showed when the lab was ready. It names an area, such as how SW1 puts its ports into VLANs. Checking again without getting further says a little more, up to the lab's own second and third hints. A mistake that the learner has added gets its own hint, which says that something there has changed. If a device could not be read, for example because it waits at `--More--`, the hint says which one and what to do about it.
- **Time to settle:** after a change, a failed check is asked again for up to `settle_seconds`, at most a minute. If nothing is left to repair and the network has had less than three times `settle_seconds`, the result is "not yet" instead of a failure.
- **The consoles are shared.** A device has only one console, so the site types there while the learner's screen stays as it is. It types only at a prompt. A half-typed command is taken off the line and put back, the configuration mode stays, and what the learner types meanwhile arrives after the answer. If a program is running or a login is open, the result says so and nothing is typed. The commands do stay in the device's own command history.

The words for the areas are in `netops_labs/learning/diagnosis.py`, the check itself is in `netops_labs/web/work_checks.py`, and asking a console is `DeviceConsole.ask` in `netops_labs/web/consoles.py`. Only titles, results and the hint reach the browser. Firewalls (ASAv) and NX-OS switches can't be asked yet.

## Start a lab or a device over

**Start over** on the lab page replaces one device, or builds the whole lab again, without finishing it.
A replaced device is deleted in GNS3 and created anew, so what was saved on it goes too. The other
devices are not touched. Notes are kept. Starting the whole lab over also goes back to the first step.

## Checkpoints

**Checkpoints** on the lab page saves the settings of one router or switch, and puts that device back to them later. The other devices keep running. GNS3's own snapshots can't do this, because the whole lab has to stop for them.

- **Saving** reads the running configuration, the VLANs and the names of the SSH keys through the learner's console, in the way that Check my work does. The console has to be at an enabled prompt (`#`). Nothing is saved if a part can't be read.
- **Putting back** works like starting one device over: a new device takes the place of the old one, and gets the saved settings instead of the lab's own. So it also helps when a device can't be reached any more. It takes as long as starting that device over.
- **What does not come back:** SSH keys are made anew, with 2048 bits. Anything that is neither in the configuration nor a VLAN is gone, such as learned addresses, counters, files, and the difference between the running and the startup configuration.
- **Kept:** the newest five of each device, also when the lab starts over. They go when the lab is finished or discarded.
- **Not yet:** computers, ASAv and NX-OS. A computer's work is in its files, which its settings don't show. Start over still works for all of them.

How a running configuration becomes something that can be typed is in `netops_labs/consoles/ios_checkpoint.py`.

## Devices with a screen instead of a text console

The ASAv firewall only shows its console on a VNC screen. GNS3 2.2 hands text consoles to a browser but
not screens, so the site connects to the screen's port on the GNS3 server itself and draws it with noVNC.
The computer that runs the site must be able to reach those ports, as it already does for text consoles.

Paste with Cmd+V on a Mac, or Ctrl+V elsewhere. The screen has no clipboard, so the site types the pasted
text key by key, which takes a moment for a long block. Each line break presses Enter.

The ASAv gets its configuration from a CD in its drive at the first start (see "The ASAv console" in the README). A router next to it then pings it, and the lab is built once it answers.

## Where things are

| Folder | What it holds |
| --- | --- |
| `web/src/routes/` | The pages: home, track, lesson, lab start, search, and the lab itself. |
| `web/src/lib/components/` | The parts that the pages are made of. |
| `web/src/lib/api.ts` | What the pages can ask the service. |
| `netops_labs/web/` | The service: addresses, live consoles, and checks on who may connect. |
| `netops_labs/learning/` | Running labs, saved progress, and what a learner may see in each mode. |
| `catalogs/tracks/`, `catalogs/lessons/`, `catalogs/skill_checks/` | Paths, lessons, and the questions that suggest where to start. |

Challenge mode never sends the answer, the steps, or unopened hints to the browser. That is decided in `netops_labs/learning/student_view.py`, not in the pages.

## Write a path, a lesson or a lab page

A track is one file in `catalogs/tracks/`. `modules` lists its lessons and labs in order, as `{"lesson": "what-a-vlan-does"}` or `{"lab": "ccna_na_access_vlan_wrong"}`. A track without modules is shown as coming soon. Labs outside the modules go in `extra_practice`. A lab may be in several tracks, but it needs a place in at least one, or `tools/validate_catalog.py` reports an error. [LESSON_PLAN.md](LESSON_PLAN.md) lists the lessons that still have to be written.

A lesson is a Markdown file in `catalogs/lessons/`. Copy `what-a-vlan-does.md` to start one. The questions under “Check yourself” mark the right answer with `[x]`, and the text after the answers is the explanation.

A skill check is a Markdown file in `catalogs/skill_checks/`, named after its track. Copy `ccna-foundations.md` to start one. It needs a heading for each module, spelled and ordered as in the track's file, with at least three questions in each. They are written as in a lesson, and backquotes mark commands. The site adds “I’m not sure” to every question. No code has to change: the track page offers the check as soon as the file is there.

A lab's words for learners are in the `learner` part of its `lab.json`:

| Field | What it is |
| --- | --- |
| `title` | What the user would say, in quotes, or a job title for a longer build lab. |
| `topic` | A word or two. Hidden in Challenge until the end. |
| `teaches`, `lesson`, `outcomes` | What the lab is about, the lesson to read first, and what the learner can do afterwards. |
| `situation` | The ticket. Say what is wrong, never why. |
| `goals` | The learner's job. |

Challenge mode opens the three `hints` of `lab.json` one at a time. Each one suggests where to look or a command to try:

1. Where to look first.
2. A command, and what to notice in its output.
3. The idea that explains it, without the exact fix.

Say “the port to PC1” instead of a port name, because copies of the lab on other devices share the hints. `tools/validate_catalog.py` refuses a lab without three hints, and the old sentences that fit any lab.

The steps for Guided mode are in the lab's `walkthrough.md`. See [the authoring guide](LLM_AUTHORING_GUIDE.md#writing-a-walkthrough).

`python tools/validate_catalog.py --strict` checks all of it.
