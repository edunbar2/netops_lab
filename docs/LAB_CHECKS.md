# Lab checks

A lab with a `checks.json` can be tested automatically on a real GNS3 server. The same file is meant for "Check My Work" on the learning site in 5.1, so the checks are written once.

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
| `settle_seconds` | How long the network needs after a start or a change. Default: 60 |
| `shows`, `lacks` | Regular expressions that the device's answer must match, or must not match |

- **Check the outcome, not the configuration.** A ping or a route lets every valid solution pass.
- **Add checks with `passes_at_start`.** They prove that the rest of the lab works. Without them, a lab that is completely broken would look like one with a good fault.
- **Learners will read the titles.** Say what works, such as "PC1 reaches PC2", and never what to change. The site must not send anything else from this file to the browser before the lab is finished.
- **Order counts** when one check depends on the traffic of another.
- A variant needs its own file, such as `checks_iosv.json`, because its port names can differ.
- Checks can ask Cisco IOS devices and Linux computers. ASAv and NX-OS are not supported yet.

`python tools/validate_catalog.py --strict` finds mistakes in the file.

## Try a lab

```bash
python tools/try_labs.py --server http://gns3.example:3080 ccna_nf_interface_shutdown
```

It builds the lab, confirms the fault, applies the solution, confirms that everything works, and removes the project, also when something fails. It only removes projects that it made. Labs run one at a time, and none is started while the server uses more than 80% of its memory. Before each lab, it looks whether another lab is being built, because GNS3 can mix up IOL devices that are created at the same moment. It waits while an open project with stopped devices keeps changing, for up to 4 minutes. Projects where nothing changes delay a run by 20 seconds at most. `--all` tries every lab that has checks.

## Test a pull request

1. Add the label `lab-test` to the pull request.
2. GitHub marks the newest commit with the pending status `lab-test`, and takes the label off again.
3. A machine that can reach the GNS3 server looks for that status, runs `tools/try_labs.py --changed-files`, and sets the result.

Reload the page before you add the label: it stands for the newest commit at that moment, which can be newer than the one on your screen.

A later push is a new commit without the status, so it is not tested until the label is added again. Only the repository's owner can ask for a test, and only for branches of this repository. The code of a pull request from a fork would run inside the network of the lab server, so copy such a branch into the repository after you have read it.

A machine that looks for requests has to check that `github-actions[bot]` set the status and that the branch is in this repository, and it has to test exactly that commit. Run its tests in a place without tokens or other secrets.

GitHub never connects to the lab server. Without a machine that looks for requests, the status stays pending.
