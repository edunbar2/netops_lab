# “Voice enters its class, yet calls still suffer delay”

## See the WAN policy on DIST1

Inspect the `WAN-EDGE-OUT` policy map and the class maps on `DIST1`.

On DIST1:

```
show policy-map WAN-EDGE-OUT
show running-config | section class-map
```

### How it works

(Congestion, DSCP `EF`, classification, and priority queuing are explained in the lesson *Why some traffic goes first*, and `| section` in “The new branch can’t reach head office”.)

- `show policy-map WAN-EDGE-OUT` lists every class in that policy and what action (such as `bandwidth`, `priority`, or `fair-queue`) the router applies to it.
- Each `class-map match-any` block matches traffic carrying the listed DSCP label (`ef` for voice, `af41` for video, `af31` for critical data).

### What you should see

From `show policy-map WAN-EDGE-OUT`:

```text
  Policy Map WAN-EDGE-OUT
    Class VOICE
      bandwidth 20 (%)
    Class VIDEO
      bandwidth 25 (%)
    Class CRITICAL-DATA
      bandwidth 20 (%)
    Class class-default
      fair-queue
```

From `show running-config | section class-map`:

```text
class-map match-any CRITICAL-DATA
 match dscp af31 
class-map match-any VIDEO
 match dscp af41 
class-map match-any VOICE
 match dscp ef 
class-map match-any MARKED-VIDEO
 match dscp af41 
class-map match-any MARKED-VOICE
 match dscp ef 
```

`VOICE` correctly matches `dscp ef`, yet inside `WAN-EDGE-OUT` it only gets `bandwidth 20 (%)`—the same kind of share given to `VIDEO` and `CRITICAL-DATA`.

### Why this matters

`bandwidth 20 (%)` guarantees a minimum share of link speed, not low latency. During congestion, voice packets still wait behind other queues instead of going first.

## Give the VOICE class priority queueing

Replace `bandwidth percent 20` under `class VOICE` with `priority percent 20`.

On DIST1:

```
configure terminal
policy-map WAN-EDGE-OUT
class VOICE
no bandwidth percent 20
priority percent 20
end
```

### How it works

- `policy-map WAN-EDGE-OUT` opens policy-map mode (`DIST1(config-pmap)#`), and `class VOICE` enters that class (`DIST1(config-pmap-c)#`).
- Removing `bandwidth percent 20` and adding `priority percent 20` switches `VOICE` to a strict priority queue capped at `20%` of the link.

### What you should see

The prompt returns to `DIST1#`, and `%SYS-5-CONFIG_I` confirms the configuration change.

### Why this matters

A strict priority queue sends voice ahead of `VIDEO`, `CRITICAL-DATA`, and `class-default` whenever the link is congested, reducing delay and jitter for calls.

## Prove that it’s fixed

Check `show policy-map WAN-EDGE-OUT` on `DIST1` again.

On DIST1:

```
show policy-map WAN-EDGE-OUT
```

### What you should see

```text
  Policy Map WAN-EDGE-OUT
    Class VOICE
      priority 20 (%)
    Class VIDEO
      bandwidth 25 (%)
    Class CRITICAL-DATA
      bandwidth 20 (%)
    Class class-default
      fair-queue
```

`Class VOICE` now shows `priority 20 (%)`, while `VIDEO`, `CRITICAL-DATA`, and `class-default` are unchanged. This lab does not send congested voice traffic to measure call delay directly, so checking the policy confirms the priority queue is in place.

### Why this matters

Voice is now guaranteed first-out priority treatment during congestion without taking away the bandwidth shares set for other classes.
