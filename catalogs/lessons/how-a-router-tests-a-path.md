# How a router tests a path

Reading time: 3 minutes

Suppose a delivery company has two highways out of town. Looking out the window and seeing your driveway gate open does not prove the main highway is clear ten miles ahead: a bridge could be out beyond the next exit. Routers face that exact blind spot. A wide-area network (WAN) interface stays **up/up** as long as the cable to the local ISP modem stays healthy, even if a fiber cut inside the provider’s core turns that path into a black hole.

Without active testing, a static route or first-hop gateway keeps shoving packets down the broken ISP link because the local interface still looks fine. **IP SLA (IP Service Level Agreement)** fixes that blind spot by sending a scout car down the road on a steady schedule.

An IP SLA failover design connects three building blocks in a simple chain:

1. **Active probe (IP SLA operation):** you configure the router to send real test traffic, most commonly an **ICMP echo** (ping) every few seconds, toward a reachable IP address past the primary ISP (such as `203.0.113.10`). You must also **schedule** the operation (for example, starting now and running forever), because an unscheduled probe never sends a single packet. Picking the right target matters too: pointing a probe at a mistyped or unreachable address makes the test fail continuously, triggering failover even when the primary path is healthy.
2. **Tracked object:** you create a **track object** that watches the reachability state of that specific IP SLA operation number and translates probe results into a clean **up** or **down** flag. If the track object watches the wrong SLA number, it never reflects the real probe.
3. **Conditional routing or gateway failover:** you attach that tracked object to a decision point. On a **static route**, attaching the track object removes the primary route the moment the track goes down, letting a **floating static route** (a backup route with a higher administrative distance—how much the router trusts a route source; lower wins) take over through the secondary ISP. On a first-hop redundancy protocol like **HSRP** (Hot Standby Router Protocol, which shares one gateway address between two routers), the track object lowers the active router’s priority so the standby router seamlessly takes over as default gateway.

```networks
title: Active probing and automatic failover with IP SLA
Edge Router | Primary ISP 198.51.100.1 | IP SLA ICMP echo tests 203.0.113.10
Track Object | Watches IP SLA reachability | Turns probe status into Up or Down
Failover Action | Primary static route tracked | Backup ISP 198.51.100.9 takes over when Down
caption: When scheduled probes stop returning, the tracked object goes down and traffic shifts automatically.
```

Once the provider fixes the upstream outage and probes start succeeding again, the tracked object flips back to **up**, and the router smoothly restores traffic to the primary path without anyone touching a keyboard.

## Words to know

- **IP SLA:** a router feature that actively sends scheduled test probes (like ICMP echo) to verify path reachability or performance.
- **IP SLA schedule:** the setting that starts an IP SLA operation and controls how long it keeps running.
- **Tracked object:** a status object that monitors an IP SLA probe and reports a simple up or down state to other features.
- **Floating static route:** a backup static route with a higher administrative distance that takes over only when the primary route disappears.
- **Conditional failover:** automatically switching routes or gateway priority based on a tracked object’s state.

## Check yourself

### Why is an interface staying up/up not enough to guarantee end-to-end internet reachability?

- [ ] Routers turn off interfaces automatically whenever ping traffic passes through them
- [x] The local cable and next-hop link can stay up even when an outage deeper inside the provider network drops traffic
- [ ] Static routes ignore interface status completely and never remove routes when a cable is unplugged

Link status only confirms the immediate local connection is physically and logically alive. An upstream failure further along the path still creates a black hole unless the router actively tests reachability.

### What happens if you configure an IP SLA operation but forget to schedule it?

- [x] The probe never runs, so it cannot verify path reachability
- [ ] The router automatically starts the probe every 60 seconds using defaults
- [ ] The router shuts down the primary WAN interface immediately

Defining an IP SLA operation only describes what to test. Scheduling the operation is what actually starts the probes and keeps them running.

### What happens to the tracked object and traffic once a failed upstream link recovers and IP SLA probes succeed again?

- [ ] The router leaves the tracked object down permanently until an administrator reboots it
- [x] The tracked object returns to up, allowing the tracked primary route to return automatically
- [ ] The IP SLA operation deletes the backup floating static route from the configuration

Because IP SLA keeps probing on schedule, successful replies flip the tracked object back to up so the tracked primary static route can return to the routing table automatically.

### How does a tracked object cause a backup static route to take over when an IP SLA probe fails?

- [ ] It rewrites the ISP’s routing table across the internet
- [ ] It disables the IP SLA probe so the router stops checking reachability
- [x] When the tracked object goes down, the tracked primary static route is removed, allowing a higher-distance floating static route to become active

Binding a primary static route to a tracked object pulls that route from the routing table when probes fail, exposing the backup floating static route immediately.
