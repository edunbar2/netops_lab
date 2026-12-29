# NetOps Labs

**Hands-on infrastructure training for networking, Linux, and security.**

NetOps Labs builds troubleshooting and configuration labs on a GNS3 server. You take them in the browser on the [learning site](docs/LEARNING_SITE.md), or create them from the command line. Planned releases, tracks and features are in the [Roadmap](docs/ROADMAP.md).

The desktop app (the Qt and Tk windows) has been removed. Lab folders it generated, and the settings files in `config/`, still work.

## Quick start: learning site

On a Mac or Linux computer with Git and Python 3.10 or later:

```bash
bash tools/run_latest.sh --server http://your-gns3-server
```

Then open <http://127.0.0.1:8600>. Control-C stops it. [The learning site](docs/LEARNING_SITE.md) covers other ways to run it, and [deploy/kubernetes](deploy/kubernetes/README.md) covers containers.

## Where things are

| Directory | What it holds |
| --- | --- |
| `netops_labs/` | The app. `catalog`, `gns3`, `consoles`, `labs` and `workspace` make up the lab generator; `learning` and `web` are the service behind the learning site. |
| `web/` | The pages of the learning site. |
| `launchers/` | Start files for the command line on macOS, Linux and Windows. |
| `install/` | First-run setup and the requirements files. |
| `tools/` | Catalog checks and `run_latest.sh`. |
| `catalogs/`, `config_templates/`, `config/` | Lab definitions, device templates and settings. |
| `tests/` | Tests, and a script that compares the generator with an earlier copy. |

## What this project provides

- A data-driven catalog of GNS3 topologies and lab scenarios.
- Troubleshooting and configure-from-requirements labs, with guided study plans.
- A learning site with tracks, lessons, written steps, hints and live consoles.
- A command line for listing scenarios, generating projects and running catalog checks.
- Cisco IOS/IOL/IOSv configuration push over telnet.
- Endpoint auto-push for VPCS, Alpine, RHEL9, and Rocky 9 templates.
- Lab documents: requirements, hints, expected results, verification steps, grading criteria, answer keys and a `student_brief.md`.
- Template preflight checks that catch adapter-count mismatches before a project is created.

## Requirements

### GNS3

- GNS3 server reachable over HTTP.
- GNS3 templates matching the catalog template keys.
- Telnet consoles enabled for automatic configuration push.
- Adequate CPU and memory for the selected images.

### Python

Python 3 is required. For first-run setup, use the installer:

```bash
python3 install/install.py
```

For manual dependency installation only:

```bash
python3 -m pip install -r install/requirements.txt
```

On Ubuntu or Linux systems where Python 3 is located at `/usr/bin/python3`, the included Linux launcher uses that path directly.

## Recommended GNS3 templates

The catalog supports multiple image families. The current recommended baseline is:

```text
iol2_64    Layer 2 switching (64-bit), 8 Ethernet adapters
iol2       Older 32-bit switch; no bundled lab uses it
iol3       Routing, at least 8 Ethernet adapters for large/capstone labs
iosv       Legacy router fallback, 4 adapters
iosvl2     Switching with HSRP, port-channels or DHCP snooping, 16 adapters
asav       Firewall/security labs, 8 adapters
cat8000v   IOS-XE edge/router labs, 8 adapters
csr1000v   IOS-XE router labs, 8 adapters
nxosv9000  NX-OS/vPC labs, 10 adapters
vpcs       Endpoint auto-configuration
alpine     Linux endpoint auto-push support
rhel9      Linux endpoint auto-push support
rocky9     Server of the RHEL9 Operations labs, see docs/ROCKY9_LAB_IMAGE.md
```

The `iol2_64` template is named IOL2-64 and uses the image `x86_64_crb_linux_l2-adventerprisek9-ms.iol`, with 1024 MB of memory, 256 KB of NVRAM, 8 Ethernet and 0 serial adapters and a telnet console. If the switch stops a few seconds after every start, see "IOL2-64 stops at once" in [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

The generator checks live GNS3 template data before project creation and reports clear errors when a selected topology needs more Ethernet adapters than a template exposes.

## Command line

Run it with Python, or with the launcher for your system: `launchers/linux/netops-labs-cli.sh`, `launchers/macos/netops-labs-cli.command` or `launchers\windows\netops-labs-cli.bat`.

```bash
python3 -m netops_labs --qa-report
python3 -m netops_labs --coverage
python3 -m netops_labs --list-study-plan encor-skill-checks
```

## Common CLI examples

Generate a lab:

```bash
python3 -m netops_labs --server http://gns3.example.local --scenario l3_ospf_area_mismatch
```

Generate and push Cisco configs:

```bash
python3 -m netops_labs --server http://gns3.example.local --scenario l3_ospf_area_mismatch --push-config
```

Generate with VPCS endpoint push:

```bash
python3 -m netops_labs \
  --server http://gns3.example.local \
  --scenario skill_encor_eigrp_advanced \
  --host-type vpcs \
  --push-config \
  --push-endpoints
```

Generate with Alpine endpoint push:

```bash
python3 -m netops_labs \
  --server http://gns3.example.local \
  --scenario skill_encor_eigrp_advanced \
  --host-type alpine \
  --push-config \
  --push-endpoints \
  --linux-endpoint-username root \
  --linux-endpoint-password ''
```

Generate with RHEL9 endpoint push:

```bash
python3 -m netops_labs \
  --server http://gns3.example.local \
  --scenario skill_encor_eigrp_advanced \
  --host-type rhel9 \
  --push-config \
  --push-endpoints \
  --linux-endpoint-username cloud-user \
  --linux-endpoint-password '<password-if-required>'
```

## Endpoint configuration

Automatic endpoint push is supported for:

```text
VPCS
Alpine
RHEL9
```

VPCS uses the VPCS console command format. Alpine, RHEL9 and Rocky 9 use Linux shell setup scripts generated from the endpoint templates.

### The Alpine lab PC

Some labs run Python on the lab PC, so its template uses the public `python:3.13-alpine` image, which is Alpine Linux with Python. The GNS3 server downloads it from Docker Hub the first time, so there is nothing to build. Create the template once, with your own server address:

```bash
curl -X POST http://your-gns3-server:3080/v2/templates -d '{
  "template_id": "5f64a04c-f9b8-46ac-830d-2e770a90ff95",
  "name": "Alpine Linux Python",
  "template_type": "docker",
  "compute_id": "local",
  "category": "guest",
  "image": "python:3.13-alpine",
  "start_command": "sh",
  "adapters": 1,
  "console_type": "telnet"
}'
```

Keep the start command `sh`. Without it the console opens Python instead of a shell.

If you set up NetOps Labs before, your `config/template_overrides.local.json` may still point at a plain Alpine template. Set its `alpine` `template_id` to the one above.

Alpine nodes log in as `root` without a password. RHEL9 nodes use `default_username` and `default_password` of the `rhel9` template, and Rocky 9 nodes those of `rocky9`, which you can change in `config/template_overrides.local.json`. To use another login for every Linux node, set it with:

```bash
--linux-endpoint-username root --linux-endpoint-password '<password>'
```

If the login fails, the setup script is not run and the problem is reported.

Endpoint push logs are written under:

```text
endpoint_push_logs/
```

Generated endpoint setup files are still written under:

```text
endpoint_setup/
```

## Generated lab output

Each generated lab includes:

```text
configs/                 Starter/faulty configs, retained for compatibility
starter_configs/         Starter configs intended for the learner
clean_configs/           Known-good configs, retained for compatibility
answer_key_configs/      Known-good answer configs
endpoint_setup/          Endpoint setup artifacts
requirements.md          Lab requirements
hints.md                 Learner hints
expected_results.md      Expected success indicators
verification.md          Suggested verification commands
grading_criteria.md      Skill-check grading criteria where applicable
student_brief.md         Learner-facing lab brief with story, approach, hints, and walkthrough
answer_key.md            Root cause, fix summary, and verification guidance
lab_manifest.json        Machine-readable generation metadata
```

## Student brief

The generated `student_brief.md` is the recommended starting point. It includes:

```text
Scenario story
Observed symptoms
Requirements
Suggested approach
Hints
Expected results
Topology links
Verification commands
Generated file map
First-time or stuck walkthrough
```

Use the answer key only after you have completed the lab or made a good-faith troubleshooting attempt.

## CCNA foundation labs

1.3.0 expands the CCNA-focused foundation track with smaller starter topologies and additional lower-difficulty labs across services, security, wireless interpretation, and automation.

Study plans:

```bash
python3 -m netops_labs --list-study-plan ccna-core
python3 -m netops_labs --list-study-plan ccna-complete
```

The CCNA starter topologies are intentionally smaller than the ENCOR topologies so learners can practice one concept at a time.

See `docs/CCNA_COVERAGE.md` for the full list.

## Skill checks

Skill checks are configure-from-requirements labs. The ENCOR skill-check track includes:

```text
IPv6 foundation
IPv4/IPv6 dual-stack
Advanced OSPF
EIGRP advanced routing
BGP edge routing
QoS trust boundary and WAN policy
Security edge policy
Automation and assurance workflow
Enterprise WAN capstone
```

Run:

```bash
python3 -m netops_labs --list-study-plan encor-skill-checks
```

## Troubleshooting

### A lab is created "with problems"

`push_problems.md` in the lab folder lists each command that a router or switch rejected and each device that could not be set up. The full console output is in `push_logs/` and `endpoint_push_logs/`. The exit code stays 0, because the lab itself was created.

### The ASAv console

A new ASAv shows its console on its screen. The app switches the ASAv nodes it creates to VNC, and the site shows that screen in the lab page. Nothing typed there can be checked, so the app puts the lab's configuration on a small CD in the ASAv's drive before its first start, as the file `day0-config`. A router next to the ASAv then pings it, and the lab is ready once it answers, about three minutes after it starts. Its enable password is `admin`.

The CD images are named `netops-day0-*.iso` and stay in the GNS3 server's QEMU images folder, because GNS3 2.2 can't delete images. The same configuration reuses the same file.

### Linux endpoint push does not complete

Confirm the endpoint reached a login prompt or shell and that the username/password are correct. Then check the generated log in `endpoint_push_logs/`.

You can apply the generated setup manually from `endpoint_setup/` if console login behavior differs from the expected Alpine/RHEL9 workflow.

### Template adapter errors

If a lab fails because a template lacks Ethernet adapters, edit the GNS3 template and increase Ethernet adapters. IOL3 should generally have at least 8 Ethernet adapters for the largest topologies.

### Telnet to `0.0.0.0`

When GNS3 reports a console host of `0.0.0.0`, the generator resolves it to the host portion of `--server`.

## Documentation

Useful documents:

```text
docs/LEARNING_SITE.md
docs/DEPLOYMENT_GUIDE.md
docs/ENVIRONMENT_READINESS.md
docs/LINUX_ENDPOINT_AUTO_PUSH.md
docs/ROCKY9_LAB_IMAGE.md
docs/ENCOR_COVERAGE_MATRIX.md
docs/GUIDED_STUDY_PLANS.md
docs/ENCOR_SKILL_CHECKS.md
docs/SKILL_CHECKS.md
docs/ENDPOINT_AUTO_CONFIG_ROADMAP.md
docs/SCENARIO_QA_METADATA.md
docs/CURRICULUM_QA_REPORT.md
docs/RELEASE_1.0_SCOPE.md
docs/ONE_DOT_ZERO_READINESS.md
docs/KNOWN_LIMITATIONS.md
```

Release history is maintained in `CHANGELOG.md`.
