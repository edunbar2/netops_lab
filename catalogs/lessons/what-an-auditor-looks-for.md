# What an auditor looks for

Reading time: 3 minutes

When an audit arrives or an incident hits at 2 a.m., saying “I think we locked that switch down” is not enough. Auditors want verifiable proof: consistent controls on every device and trustworthy records showing what happened and when.

Think of an audit-ready network like a hospital pharmacy. Every wall clock shows the same time so entries line up, every action goes into a locked central logbook instead of loose sticky notes, and every cabinet follows the same checklist rather than someone’s memory.

The first pillar is **synchronized time** via **NTP** (Network Time Protocol). Routers, switches, firewalls, and servers stamp logs using their local clocks. If your firewall is seven minutes fast and your switch is ten minutes slow, tracing an attacker’s path across devices becomes guesswork. Syncing every device to an authoritative NTP server (RFC 5905, supporting standards like NIST SP 800-53) aligns timestamps into one accurate timeline. A single typo in the NTP server IP leaves a device drifting quietly out of sync.

The second pillar is **centralized logging** with **syslog**. Local RAM log buffers act like a tiny whiteboard: full buffers overwrite old entries, reboots erase memory, and attackers who breach a device can wipe local logs. Streaming events off every device via syslog to a **central log collector** preserves an independent audit trail that survives reboots, buffer wraps, and tampering. Watch one catch: standard UDP syslog is fire-and-forget. Sending logs to the wrong collector IP drops them silently with no router error, so always confirm messages arrive on the collector.

The third pillar is a **golden baseline** built on **least privilege**. Auditors verify that every device enforces the same documented hardening standard instead of hand-crafted one-off configs:

- **Encrypted administration:** SSH enabled and plaintext Telnet disabled.
- **Restricted management:** admin logins permitted only from dedicated management subnets.
- **Tight traffic rules:** ACLs allowing only needed ports and networks, with unused ports shut down.

```networks
title: Audit-ready time, logging, and baseline design
Network devices | Routers, switches, firewalls | Golden baseline | SSH only and strict ACLs
NTP server | 10.20.10.60 | Syncs device clocks | One shared timeline
Syslog collector | 10.20.10.50 | Stores central logs | Survives reboots and tampering
caption: Shared time, off-device logs, and consistent baselines turn daily operations into audit proof.
```

Put all three together and audits become straightforward instead of stressful. Your golden baseline proves what security standard every device enforces, centralized syslog preserves every alert and configuration change safely off the box, and NTP proves the exact order in which those events occurred.

## Words to know

- **NTP (Network Time Protocol):** the protocol syncing clocks across network devices to an authoritative source.
- **Syslog:** a standard protocol sending device event and security messages to a central server.
- **Central log collector:** a dedicated server gathering and protecting logs from across the network.
- **Golden baseline:** a documented, repeatable security configuration applied across devices of the same role.
- **Least privilege:** granting users, services, and paths only the minimum access needed for the job.

## Check yourself

### Why do auditors insist on NTP synchronization across routers, switches, and firewalls?

- [ ] Because switches cannot forward Ethernet frames without an NTP server
- [x] So timestamps from different devices line up into one accurate timeline during audits and investigations
- [ ] Because NTP automatically encrypts syslog messages on the wire

Without synchronized clocks, log entries from separate devices disagree on when events happened, making it hard to trace an incident reliably.

### Why is a device’s local RAM log buffer not enough for audit records?

- [x] Local buffers overwrite old entries when full, erase on reboot, and can be cleared if the device is compromised
- [ ] Local buffers can only record physical cable disconnects
- [ ] Local buffers block SSH logins once they reach half capacity

Streaming logs to a central collector keeps records intact even if a device reboots, wraps its memory buffer, or suffers unauthorized access.

### A router has the wrong IP address configured for its UDP syslog host. Why might the router itself show no delivery error?

- [ ] Because routers automatically discover the real syslog server using ARP
- [ ] Because syslog only sends messages once per week
- [x] Because standard UDP syslog sends log messages without waiting for an acknowledgment from the collector

UDP syslog is fire-and-forget. If the configured host address is wrong, messages are silently lost unless you verify that the collector is receiving them.

### Which setup best demonstrates least privilege and a golden baseline on network devices?

- [ ] Enabling Telnet on every interface so any host can troubleshoot quickly
- [ ] Letting each engineer invent a different password and ACL style on every switch
- [x] Allowing encrypted SSH only from the management subnet, disabling Telnet, and applying the same documented hardening rules everywhere

A golden baseline enforces consistent, documented hardening across devices, and least privilege limits management and data traffic to only what is needed.
