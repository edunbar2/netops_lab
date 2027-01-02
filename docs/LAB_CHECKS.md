# Lab checks

A lab with a `checks.json` can be tested automatically on a real GNS3 server. The learning site uses the same file for [Check my work](LEARNING_SITE.md#check-my-work), so the checks are written once.

## Write the checks

`checks.json` sits in the lab's folder, next to `lab.json`:

```json
{
  "settle_seconds": 30,
  "fault": [
    {"device": "R1", "command": "show ip interface brief", "shows": "^Ethernet0/0 .*administratively down"}
  ],
  "checks": [
    {
      "title": "PC1 reaches its gateway",
      "device": "PC1",
      "command": "ping -c 4 192.168.10.1",
      "shows": "[1-9]\\d* packets received",
      "passes_at_start": true
    },
    {
      "title": "PC1 reaches PC2",
      "device": "PC1",
      "command": "ping -c 4 192.168.20.100",
      "shows": "[1-9]\\d* packets received"
    }
  ],
  "solution": [
    {"device": "R1", "commands": ["configure terminal", "interface Ethernet0/0", "no shutdown", "end"]}
  ]
}
```

| Field | What it is |
| --- | --- |
| `fault` | Proves that the starting lab has the intended fault. It may look at the configuration |
| `checks` | What works in the solved lab. Each one fails at the start, unless it says `passes_at_start` |
| `solution` | Commands, typed exactly as they stand |
| `settle_seconds` | How long the network needs after a start or a change. Default: 60. A trial waits this long, at most 30 seconds unless `--full-wait` is given, before it confirms that the fault is still there. The learning site says "not yet" instead of "wrong" for three times as long |
| `shows`, `lacks` | Regular expressions that the device's answer must match, or must not match |

- **Check the outcome, not the configuration.** A ping or a route lets every valid solution pass.
- **Add checks with `passes_at_start`.** They prove that the rest of the lab works. Without them, a lab that is completely broken would look like one with a good fault. If one of them worked and then fails right before the solution, a trial asks twice more, 10 seconds apart, and fails the lab only if it still does.
- **Learners will read the titles.** Say what works, such as "PC1 reaches PC2", and never what to change. The site must not send anything else from this file to the browser before the lab is finished.
- **Follow the traffic.** List the checks from the PC outwards: its gateway first, then what lies behind. The first one that fails tells the learner where to begin.
- **Order counts** when one check depends on the traffic of another.
- A variant needs its own file, such as `checks_iosv.json`, because its port names can differ.
- Alpine and Rocky Linux end a ping differently: `4 packets received` and `4 received`. So use `[1-9]\\d* received` for a Rocky computer. A command that needs administrator rights there starts with `sudo`.
- On an NX-OS switch, use `ping <address>` without `-c`. The switch prints a line like `5 packets transmitted, 5 packets received, 0.00% packet loss`. Use `"shows": "packets transmitted, [1-9]\\d* packets received"` in JSON for a ping that gets a reply, or `"shows": "packets transmitted, 0 packets received"` for one that gets none.
- Checks can ask Cisco IOS devices, Cisco Nexus switches running NX-OS, and Linux computers. They can't ask an ASAv.
- A lab can be solved on an ASAv. The trial types the solution over telnet from a router on the firewall's inside network, because the ASAv's own console is a picture that can't be read. Its checks still ask routers and computers, so that **Check my work** can ask them too. A fault can be proved on the ASAv itself.

`python tools/validate_catalog.py --strict` finds mistakes in the file's form.

## Review the checks without a server

```bash
python tools/review_checks.py ccna_nf_interface_shutdown
```

It works out the configurations that the lab builder would push, and reports when:

- the solution, typed on the starting lab, doesn't give the finished lab: a wrong device, port or value, something missing, or something extra
- a fault that is proved from the running configuration isn't there at the start, or is still there at the end
- a ping goes to an address that the lab doesn't have, or its pattern can't match what that device prints
- a check reads the configuration, or no check has `passes_at_start`

The unit tests review every `checks.json` in the catalog, so a wrong one also fails on its pull request. The review understands Cisco IOS and NX-OS configurations only roughly. It says what it could not judge, such as commands typed on a computer. It can't tell whether the fault really breaks the network, what a live `show` command prints, or how long the network needs. Only a trial on a server does.

## Try a lab

```bash
python tools/try_labs.py --server http://gns3.example:3080 ccna_nf_interface_shutdown
```

It builds the lab, confirms the fault, applies the solution, confirms that everything works, and removes the project, also when something fails. It only removes projects that it made. Labs run one at a time, unless `--at-once` says otherwise. None is started while the server uses more than 80% of its memory. Other commands, the learning site and runs on other computers can use the same server at the same time. A lab that got the same IOL device number as another one gets new devices, and a lab waits with starting its devices until the server has the memory for them and for the labs ahead of it. `--remove-leftovers` leaves the projects that another run is still using, and takes about half a minute to tell. `--all` tries every lab that has checks.

Before each release, try them all with `--all --full-wait`. It waits the whole `settle_seconds` of every lab, so it also catches a fault that goes away by itself after more than 30 seconds. Without it, such a lab passes.

The labs that are likely to take longest start first: those with the highest `settle_seconds`, then those with the most devices.

With `--at-once 3`, up to three labs are tried side by side, each in a process of its own. The runner still lets GNS3 create the devices of only one lab at a time. Another lab starts next to those only if the memory that its devices can take fits within the limit, together with a quarter of what the devices of the labs that are still starting can take. They seldom take all of it, and part of it is already in use. If they did take all of it, the server could end up above the limit. No more than 8 labs are starting at any moment, because booting devices keep the processor busy. A lab that runs alone only needs the server to be under the limit when it starts. So the number is a maximum, and a server that is short of memory runs fewer. Neither of the two looks at how busy the processor is. If labs fail side by side that work alone, use a lower number.

## Try every lab, night after night

```bash
python tools/nightly_labs.py --server http://gns3.example:3080 --owner night --minutes 360 --state night/
```

It tries the labs one after the other and needs nobody to watch it.

- It starts with the labs that were never tried, then those that waited longest. So it goes on where the last run stopped. Of the labs last tried on the same day, the likely slowest start first.
- A lab that fails doesn't stop the others. After three labs in a row that could not be tested, the run ends, because then the server is the problem.
- When the server is full or away, it waits and tries again every 5 minutes.
- When the minutes are over, it removes the lab in progress and stops. It starts no lab that would probably need longer.
- A lab that takes more than 45 minutes is given up as "not tested", and the run goes on with the next one.
- A lab counts as working only if everything went through, including its removal. If the server or a device stops answering, or the run is cut off, it is "not tested", also if it worked before.
- It removes only projects whose exact names it wrote down before it made them. When the run is killed, its labs notice and remove their projects. If they can't, the next run removes them first. Each of those labs gets one more try, and then waits its turn. Other projects are never touched, and the summary names those that look like leftovers.

The `--state` folder has to be kept between the runs, and only one run at a time may use it. It holds `summary.md` with the latest result of every lab, and in `logs` the full log of each lab that did not work the last time.

## Test a pull request

1. Add the label `lab-test` to the pull request.
2. GitHub marks the newest commit with the pending status `lab-test`, and takes the label off again.
3. A machine that can reach the GNS3 server looks for that status, runs `tools/try_labs.py --changed-files`, and sets the result.

If the label stays on and no status appears, look at **Lab test request** on the Actions page. "Startup failure" means that the setting below is missing.

Reload the page before you add the label: it stands for the newest commit at that moment, which can be newer than the one on your screen.

A later push is a new commit without the status, so it is not tested until the label is added again. Only the repository's owner can ask for a test, and only for branches of this repository. The code of a pull request from a fork would run inside the network of the lab server, so copy such a branch into the repository after you have read it.

A machine that looks for requests has to check that `github-actions[bot]` set the status and that the branch is in this repository, and it has to test exactly that commit. Run its tests in a place without tokens or other secrets.

GitHub never connects to the lab server. Without a machine that looks for requests, the status stays pending.

### Allow the label's workflow on GitHub

Since 2 December 2026, GitHub blocks the event `pull_request_target` in public repositories, and `lab-test-request.yml` needs it to set the status. The owner has to allow it once, also in a public copy of this repository:

1. On the repository's page, open **Settings**, and under **Actions** choose **Policies**.
2. Create a policy with a name such as `Lab test label`, and set its enforcement status to **Active**.
3. Let it apply only to the workflow `.github/workflows/lab-test-request.yml`.
4. Under **Restrict events**, allow `pull_request_target`.
5. Save it, and add the label `lab-test` again. A run that was blocked doesn't start by itself.

The event is risky when a workflow runs the code of a pull request, because it has a token that can write. This workflow never checks that code out. Keep it that way, and don't allow the event for all workflows. GitHub describes the setting in [Governing execution of GitHub Actions workflows](https://docs.github.com/en/actions/how-tos/administer/control-workflow-execution), and the risk in [Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target).
