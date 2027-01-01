# Automation and assurance incident

This lab has nothing to configure. You are investigating an incident. The facts are in the files on `AUTO_WS` under `/root/lab/api` and `/root/lab/telemetry`. Read them, and answer the questions from what they say.

### Which device and interface has a real operational problem?

- [ ] DIST1's unused interface
- [ ] EDGE1's uplink to DIST1
- [x] BR1's WAN circuit interface
- [ ] EDGE1's internet interface

The interface list in `/root/lab/api/interfaces.json` shows BR1's WAN circuit interface as `up`, but its protocol is `down`. The other options are either up and up or shut on purpose.

### Which event came first?

- [ ] The OSPF neighbor `10.160.13.1` went down
- [ ] The admin login on EDGE1
- [x] The line protocol on BR1's WAN circuit interface changed to down at 10:01
- [ ] The poll of DIST1's unused interface showed down

The events in `/root/lab/api/events.json` are in time order. The BR1 line protocol change at 10:01 is the first. The OSPF neighbor loss at 10:02 is a result of it.

### Which log line shows the OSPF neighbor that went down?

- [ ] `Apr 30 10:04:00 EDGE1 %SEC_LOGIN-5-LOGIN_SUCCESS`
- [x] `Apr 30 10:02:00 BR1 %OSPF-5-ADJCHG`, with neighbor `10.160.13.1` going from FULL to DOWN
- [ ] `Apr 30 10:01:00 BR1 %LINEPROTO-5-UPDOWN`
- [ ] The SNMP poll for DIST1's unused interface

The syslog sample in `/root/lab/telemetry/syslog_sample.log` records the adjacency change at 10:02, from FULL to DOWN, on BR1's WAN circuit interface.

### The SNMP poll in `/root/lab/telemetry/snmp_poll.json` says DIST1's unused interface is down. What should you conclude?

- [x] It is shut on purpose, so it is not the incident
- [ ] It is the cause of the OSPF neighbor loss
- [ ] It must be turned on to restore BR1
- [ ] It means the EDGE1 link is also down

The interface list gives that port the status `administratively down` and the description `unused`. An administrative shutdown is a choice, not a fault.
