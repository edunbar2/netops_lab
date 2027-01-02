# How two routers share one gateway

Reading time: 3 minutes

Most computers store only one **default gateway**, the local router IP they use to reach other networks. If that router fails, every host using it loses access off the local network. It is a **single point of failure**.

Think of a shared front-desk phone line staffed by two receptionists. Each receptionist has a private extension, yet callers dial one main number. **Hot Standby Router Protocol (HSRP)** works the same way. Two or more routers share a **virtual IP address** and a **virtual MAC address** (for HSRP version 1, `0000.0c07.ac01` in group 1; version 2 uses `0000.0c9f.f001` for group 1 and supports more groups). Hosts point to that virtual IP, unaware of which router answers.

One router is **active** and forwards all gateway traffic. One router is **standby**, ready to step in. They do not share calls half and half; the standby stays quiet until needed. Each router has a **priority** (default `100`, range `0` to `255`). Higher priority wins the active role, and the highest real interface IP breaks ties.

```networks
title: Two routers sharing one front-desk gateway on a LAN
Clients | 192.0.2.0/24 | Default gateway 192.0.2.1 (virtual IP) | MAC 0000.0c07.ac01
R1 (active) | Real IP 192.0.2.2 | Priority 110 | Preempt on | Tracks uplink to 198.51.100.0/30
R2 (standby) | Real IP 192.0.2.3 | Priority 100 | Preempt on | Uplink to 203.0.113.0/30
caption: Hosts keep using 192.0.2.1; R1 and R2 decide behind the scenes who answers it. This diagram shows preempt enabled on both routers.
```

To confirm who is on duty, the active and standby routers check in with **hello** messages every `3` seconds by default. If the standby hears nothing for the **hold time** (`10` seconds by default), it assumes the active router is gone and takes over.

What if R1 stays healthy on the LAN, so hellos still flow, yet its uplink to `198.51.100.0/30` fails? Hosts would keep sending traffic to a dead end. **Interface tracking** fixes that: R1 watches its uplink and lowers its priority. The default decrement of `10` is not enough here (110 minus 10 ties R2’s 100), so R1 needs a decrement of `20`, dropping to `90` so R2 has the higher priority. Still, R2 will not grab the active role from a still-answering router unless **preempt** is turned on for R2. By default, HSRP keeps preempt off, so a lower-priority active router keeps answering until it stops sending hellos or a higher-priority peer has preempt enabled.

HSRP is Cisco-proprietary. **VRRP** (Virtual Router Redundancy Protocol) is the open-standard equivalent; it keeps one active router (formerly called master) with backups, and turns preemption on by default. **GLBP** (Gateway Load Balancing Protocol), another Cisco-proprietary option, lets multiple routers share gateway traffic at the same time instead of leaving a backup idle.

## Words to know

- **Single point of failure:** one device whose outage disconnects the whole subnet.
- **Virtual IP and virtual MAC:** shared addresses hosts use as their gateway, regardless of which router is active.
- **Priority:** a score (default `100`) deciding which router becomes active; highest wins.
- **Preempt:** lets a higher-priority router take over from a still-answering active router.
- **Hello and hold timers:** how often routers check in (`3` seconds) and how long standby waits before failover (`10` seconds).
- **Interface tracking:** lowering priority when a watched uplink goes down.

## Check yourself

### Why is a single default gateway router a risk for a local network?

- [ ] Switches cannot learn a router’s MAC address without two routers
- [x] If that router fails, hosts lose their path off the subnet
- [ ] Computers automatically send packets to every switch port instead

Hosts usually hold one default gateway address. When that single router goes down, traffic for other networks has nowhere to go.

### In HSRP, what shared addresses keep hosts unaware when the standby router takes over?

- [ ] Both routers share the same physical interface IP and real MAC
- [x] Both routers share a virtual IP address and a virtual MAC address
- [ ] Both routers share only a DNS server address

Each router keeps its own real IP, while hosts send off-subnet frames to the shared virtual IP and virtual MAC.

### R1 is active with priority 110 and tracks its uplink, dropping to 90 on failure. R2 is standby with priority 100 and preempt off. R1’s uplink fails while hellos continue. What happens?

- [ ] R2 takes over immediately because its priority is higher
- [ ] Both routers stop answering the virtual IP address
- [x] R1 stays active because preempt is off on R2

Preempt lets a higher-priority standby take over from a still-answering active router. With preempt off on R2, R1 keeps the active role.

### How does GLBP differ from HSRP and VRRP?

- [x] GLBP lets multiple routers forward gateway traffic at the same time
- [ ] GLBP removes the need for a virtual gateway IP address
- [ ] GLBP is the IETF open standard that replaces HSRP

HSRP and VRRP keep one router active and backups idle, while GLBP shares forwarding across multiple routers.
