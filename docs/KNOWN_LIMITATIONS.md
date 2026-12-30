# Known Limitations

This project is a practical GNS3 lab generator, not a complete replacement for official Cisco training, production design review, or hardware-specific validation.

## Controller-heavy technologies

The 1.0.0 release intentionally does not implement full deployments for:

```text
SD-WAN controllers
Catalyst Center / SD-Access controllers
ISE / TrustSec controller workflows
```

Related concepts may be represented through interpretation, architecture, or simulated workflows, but not full controller-based labs.

## Endpoint automation

VPCS endpoint auto-configuration is supported when using `--host-type vpcs`.

Alpine and RHEL9 endpoint console push is supported in 1.1.0, but Linux images can vary in login prompts, shell readiness, sudo/root behavior, and console timing. Generated setup files remain available for manual application.

## Image-specific behavior

Cisco images can differ by version and platform. Some commands may need minor adjustment depending on whether the lab uses IOL, IOSv, IOS-XE, ASAv, or NX-OSv.

## IOL2-64 stops at once

The 64-bit layer 2 image stops with return code -6, and prints nothing on its console, when the GNS3 server can look up the name `xml.cisco.com`. Older GNS3 VMs list that name in `/etc/hosts`. To check, run this in the server's shell:

```bash
getent hosts xml.cisco.com
```

If it prints an address, keep a copy of `/etc/hosts`, then comment out the line that names `xml.cisco.com`.

## IOL2-64 does not enforce DHCP snooping

The image (tested with IOS XE 17.16.1a) accepts the DHCP snooping commands and reports snooping as on, but lets every DHCP answer through. Labs that need DHCP snooping must use IOSvL2. It also refuses `storm-control` and `mls qos trust`.

## IOL2-64 command rejections in the campus labs

Issue #285 server testing found three more differences on DIST1 with the `iol2_64` template:

- **HSRP Gateway Redundancy Baseline:** the switch rejects `track 10 interface Ethernet0/0 line-protocol`, which the lab needs to lower HSRP priority when the uplink goes down. This does not rule out HSRP without tracking.
- **EEM Interface Event:** the switch rejects `event manager applet WATCH_WRONG_LINK`, the applet's syslog pattern and action lines, and `show event manager policy registered`. The lab cannot seed or display the faulty policy.
- **Change Window Checkpoint and Rollback:** the switch rejects `path flash0:DIST1-archive` under `archive`. No alternate archive path was verified on this image.

These three labs use `campus_dual_core_iosvl2` to keep their original exercises intact.

## Template dependencies

The catalog expects matching GNS3 template names and IDs. The generator performs preflight checks, but users may still need to update the local catalog template metadata when moving to a new GNS3 environment.

## Automated grading

The project generates requirements, expected results, verification commands, grading criteria, and answer keys. It does not yet include a formal automated grading engine.

## Exam scope

The 1.0.0 curriculum is ENCOR-focused and non-controller-focused. It includes CCNA and ENARSI overlap tags, but those exams are not the primary completeness target for this release.
