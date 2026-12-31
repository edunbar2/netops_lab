# CCNP Guided Build: QoS Classification, Marking, and Policy Application

## Check the test traffic

`DIST1` already sends one probe out `Ethernet0/0` to `WAN1` (`10.100.12.2`) every 30 seconds for each traffic type: `101` for voice (UDP `16384`), `102` for critical data (TCP `443`), and `103` for default traffic (ICMP, which matches neither access list later). Probe `102` shows “Socket connect error” because nothing listens on TCP `443`. That is expected and you don’t have to fix it, because its packets still leave the interface.

On DIST1:

```
show ip sla summary
show policy-map interface Ethernet0/0
```

### What you should see

All three probes (`101`, `102`, and `103`) are running, and no policy is attached to `Ethernet0/0` yet.

## Match the traffic

Create two named extended access lists on `DIST1` to identify the traffic: `VOICE-TRAFFIC` for UDP ports `16384`–`32767` (any source to any destination) and `CRITICAL-TRAFFIC` for TCP port `443` (any source to any destination). Then verify them with `show access-lists`.

On DIST1:

```
show access-lists
```

### Commands to enter

The lists describe each kind of traffic by its protocol and port.

On DIST1:

```
configure terminal
ip access-list extended VOICE-TRAFFIC
permit udp any any range 16384 32767
ip access-list extended CRITICAL-TRAFFIC
permit tcp any any eq 443
end
```

### What you should see

Both access lists exist with the right ports.

## Create the class maps

Create two class maps on `DIST1` — `VOICE` and `CRITICAL-DATA` — and match each one to its access list by name. Then verify with `show class-map`.

On DIST1:

```
show class-map
```

### How it works

`match-any` tells the class to match a packet if it fits any condition listed inside the class. (Here each class has one `match` line, referencing an extended access list by name.)

### Commands to enter

A policy works with classes, not with access lists.

On DIST1:

```
configure terminal
class-map match-any VOICE
match access-group name VOICE-TRAFFIC
class-map match-any CRITICAL-DATA
match access-group name CRITICAL-TRAFFIC
end
```

### What you should see

Each class map points to its access list.

### Why this matters

Keeping classification (class maps) separate from actions (policy maps) lets you reuse the same classes across different interfaces or policies.

## Create the policy map

Create the policy map `WAN-EDGE-OUT` on `DIST1`. For `VOICE`, give it a strict priority queue of 20% and mark DSCP `ef`. For `CRITICAL-DATA`, guarantee 30% bandwidth and mark DSCP `af31`. For `class-default`, enable fair queuing and mark DSCP `default`. Then check it with `show policy-map`.

On DIST1:

```
show policy-map
```

### How it works

- The policy evaluates classes from top to bottom. `class-default` is built in and catches everything the earlier classes did not match.
- `priority percent 20` puts voice in a low-latency queue capped at 20% of the link so it cannot starve other traffic during congestion.
- `bandwidth percent 30` guarantees 30% of the link to `CRITICAL-DATA` (leaving room alongside `VOICE`’s 20% for other traffic), and `fair-queue` divides leftover bandwidth fairly among flows in `class-default`.
- `set dscp default` sets DSCP `0` (best effort), and `af31` marks important data as Assured Forwarding 31.

### Commands to enter

Voice goes first with a limit, important data gets a guaranteed share, and the rest shares what is left.

On DIST1:

```
configure terminal
policy-map WAN-EDGE-OUT
class VOICE
priority percent 20
set dscp ef
class CRITICAL-DATA
bandwidth percent 30
set dscp af31
class class-default
fair-queue
set dscp default
end
```

### What you should see

The policy map shows the three classes with the required actions.

## Attach the policy

Apply `WAN-EDGE-OUT` outbound (`output`) on `Ethernet0/0`, the interface facing `WAN1`, then check with `show policy-map interface Ethernet0/0`. Priority and bandwidth queuing work only in the outbound direction, because congestion happens when packets wait to leave an interface.

On DIST1:

```
show policy-map interface Ethernet0/0
```

### Commands to enter

The policy does nothing until it is on an interface.

On DIST1:

```
configure terminal
interface Ethernet0/0
service-policy output WAN-EDGE-OUT
end
```

### What you should see

The interface shows WAN-EDGE-OUT as its output policy.

## Verify the counters

Clear the counters on `DIST1`. The router asks you to confirm, so press Enter before you send the second command. Then wait about a minute so all three 30-second probes run again, and check each class. If any class still reads `0`, wait another 30 seconds and repeat the second command.

On DIST1:

```
clear counters Ethernet0/0
<!-- wait 60 -->
```

On DIST1:

```
show policy-map interface Ethernet0/0
```

### What you should see

All three classes (`VOICE`, `CRITICAL-DATA`, and `class-default`) count packets above zero, and DSCP marking (`ef`, `af31`, and `default`) is shown for each.
