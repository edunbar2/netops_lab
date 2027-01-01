# How devices report what they do

Reading time: 3 minutes

Picture a hospital security desk watching dozens of wings. Three things keep the desk informed: automatic alarms ring the desk the instant a door props open (**push**), guards make regular rounds asking each station for its status (**pull**), and every wall clock matches one master time source so incident logs actually line up. Network devices report their health in much the same way using **Syslog**, **SNMP**, and **NTP**.

**Syslog** is a **push** system. Whenever an interface drops, a neighbor resets, or a login fails, the device sends a short text message over **UDP** (a fast delivery method with no confirmation) **port 514** to a syslog server. Pointing at the wrong collector IP sends those alerts nowhere. Every message carries a severity from **`0` to `7`**, where **lower numbers mean more urgent problems**: `0` emergency, `3` error, `4` warning, `5` notification, `6` informational, and `7` debugging. Setting a **trap level** (such as `4`) sends that level *and every more severe number* (`0` to `4`), dropping noisier messages (`5` to `7`). Set it too strictly (such as `2`), and routine errors never reach the collector.

**SNMP (Simple Network Management Protocol)** handles both **pull** and **push**. A monitoring server polls devices over **UDP port 161** to collect counters like CPU load or interface errors, while devices can push urgent alerts (traps or informs) back to the manager on **UDP port 162**. **SNMPv2c** relies on **community strings** sent in cleartext (unencrypted plain text) (acting like shared passwords that must match on both ends), whereas **SNMPv3** can add per-user authentication and encryption so credentials and data stay protected. Engineers also apply **access control lists (ACLs)** to SNMP so only approved monitoring servers can query a device; if the ACL omits the collector’s IP, polling fails even when the community string matches.

```networks
title: Telemetry and time sync between a router and management servers
Network Router 10.10.0.1 | Syslog Server 192.0.2.10 | Push alerts on UDP 514 (levels 0 to 4)
Network Router 10.10.0.1 | SNMP Manager 192.0.2.20 | Poll UDP 161, traps UDP 162 (ACL permitted)
Network Router 10.10.0.1 | NTP Server 192.0.2.30 | Sync clocks on UDP 123 (Stratum 2)
caption: Syslog and SNMP deliver events and metrics, while NTP keeps timestamps aligned across devices.
```

Finally, **NTP (Network Time Protocol)** runs over **UDP port 123** to keep every device’s clock accurate. NTP organizes clocks into **stratum** tiers from `1` to `15`: a **Stratum 1** server connects directly to an authoritative reference clock (like GPS), each downstream hop adds one to its stratum, and `16` means unsynchronized. If one router points to the wrong NTP server and drifts ten minutes behind, correlating its syslog outage messages with another switch’s alerts becomes guesswork.

## Words to know

- **Push vs pull monitoring:** devices sending alerts automatically versus a server polling devices on a schedule.
- **Syslog (UDP 514):** push logging with severities `0` (most severe) to `7` (debugging).
- **Syslog trap level:** threshold sending that severity and all lower, more severe levels.
- **SNMP (UDP 161 / 162):** polling counters on 161 and pushing traps on 162.
- **SNMPv2c vs SNMPv3:** cleartext community strings versus per-user authentication and encryption.
- **NTP and stratum (UDP 123):** time synchronization and hop-distance tier (`1` to `15`) from a reference clock.

## Check yourself

### A router’s syslog trap level is set to 4 (warnings). Which severity levels will it send to the syslog server?

- [ ] Only severity 4 and higher numbers (4, 5, 6, and 7)
- [x] Severity 4 and all lower, more severe numbers (0, 1, 2, 3, and 4)
- [ ] Only severity 4 messages and nothing else

In syslog, lower numbers represent more severe events. Setting a trap level of 4 forwards levels 0 through 4 while filtering out less severe levels 5, 6, and 7.

### Which UDP ports does SNMP use for manager polling requests and for agent-sent traps?

- [x] UDP 161 for polling requests and UDP 162 for traps
- [ ] UDP 514 for polling requests and UDP 123 for traps
- [ ] UDP 162 for polling requests and UDP 161 for traps

Managers query SNMP agents on UDP port 161, while agents push asynchronous traps and informs to the manager on UDP port 162.

### How does SNMPv3 improve security compared with SNMPv2c?

- [ ] It switches SNMP traffic from UDP to TCP port 514
- [ ] It replaces monitoring servers with local NTP stratum clocks
- [x] It can add per-user authentication and encryption instead of relying on cleartext community strings

SNMPv2c sends shared community strings in cleartext, while SNMPv3 supports authentication and encryption per user to protect credentials and management data.

### Why is NTP essential when troubleshooting with syslog across multiple routers and switches?

- [ ] NTP encrypts syslog messages before they leave the router
- [x] NTP aligns device clocks so timestamps on logs from different devices match accurately
- [ ] NTP automatically lowers the syslog trap level during outages

Without synchronized clocks from NTP, events from the same outage carry different timestamps on different devices, making root-cause timelines hard to piece together.
