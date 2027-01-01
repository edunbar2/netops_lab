# “Traffic rules exist, but the WAN path ignores them”

## See the WAN link policy

Check whether `DIST1` has a QoS policy attached to its WAN-facing interface, `Ethernet0/0`.

On DIST1:

```
show policy-map interface Ethernet0/0
```

### How it works

(`show policy-map interface <interface>` is explained in “Calls sound choppy when the network is busy”, and empty output in “Our calls break up when one PC is busy”.)

### What you should see

Nothing is printed after the command, and the prompt returns straight to `DIST1#`. That means no policy is attached to `Ethernet0/0`.

### Why this matters

A policy map does nothing until it is attached to an interface. Even though `WAN-EDGE-OUT` exists on `DIST1`, packets leaving toward `WAN1` are not queued or prioritized by it.

## Apply the WAN policy outbound

Attach `WAN-EDGE-OUT` in the outbound direction on `Ethernet0/0` of `DIST1`.

On DIST1:

```
configure terminal
interface Ethernet0/0
service-policy output WAN-EDGE-OUT
end
```

### How it works

(Congestion and priority queuing are explained in the lesson *Why some traffic goes first*.)

- `service-policy output WAN-EDGE-OUT` attaches the policy to packets **leaving** `Ethernet0/0`.
- Queuing works outbound, because packets wait in queues when more traffic tries to leave an interface than the link can carry.

### What you should see

The prompt moves into interface configuration mode (`DIST1(config-if)#`) and returns to `DIST1#` after `end`.

### Why this matters

Now traffic leaving `DIST1` toward `WAN1` is sorted into the classes defined in `WAN-EDGE-OUT` before it hits the wire.

## Prove that it’s fixed

Check `show policy-map interface Ethernet0/0` on `DIST1` again.

On DIST1:

```
show policy-map interface Ethernet0/0
```

### How it works

In outbound queuing output from `show policy-map interface`:

- `queue stats for all priority classes` summarizes the strict priority queue (`queue limit 64 packets`, current depth, total drops, and no-buffer drops).
- `Priority: 20% (2000 kbps), burst bytes 50000, b/w exceed drops: 0` shows the priority cap for `VOICE` (`dscp ef (46)`).
- `bandwidth 25% (2500 kbps)` and `bandwidth 20% (2000 kbps)` show guaranteed minimum bandwidth shares for `VIDEO` (`dscp af41 (34)`) and `CRITICAL-DATA` (`dscp af31 (26)`).
- `Fair-queue: per-flow queue limit 16 packets` in `class-default` shares leftover bandwidth across flows, adding `flowdrops` to the queue drop counts.

### What you should see

```text
 Ethernet0/0 

  Service-policy output: WAN-EDGE-OUT

    queue stats for all priority classes:
      Queueing
      queue limit 64 packets
      (queue depth/total drops/no-buffer drops) 0/0/0
      (pkts output/bytes output) 0/0

    Class-map: VOICE (match-any)  
      0 packets, 0 bytes
      5 minute offered rate 0000 bps, drop rate 0000 bps
      Match:  dscp ef (46)
        0 packets, 0 bytes
        5 minute rate 0 bps
      Priority: 20% (2000 kbps), burst bytes 50000, b/w exceed drops: 0
      

    Class-map: VIDEO (match-any)  
      0 packets, 0 bytes
      5 minute offered rate 0000 bps, drop rate 0000 bps
      Match:  dscp af41 (34)
        0 packets, 0 bytes
        5 minute rate 0 bps
      Queueing
      queue limit 64 packets
      (queue depth/total drops/no-buffer drops) 0/0/0
      (pkts output/bytes output) 0/0
      bandwidth 25% (2500 kbps)

    Class-map: CRITICAL-DATA (match-any)  
      0 packets, 0 bytes
      5 minute offered rate 0000 bps, drop rate 0000 bps
      Match:  dscp af31 (26)
        0 packets, 0 bytes
        5 minute rate 0 bps
      Queueing
      queue limit 64 packets
      (queue depth/total drops/no-buffer drops) 0/0/0
      (pkts output/bytes output) 0/0
      bandwidth 20% (2000 kbps)

    Class-map: class-default (match-any)  
      0 packets, 0 bytes
      5 minute offered rate 0000 bps, drop rate 0000 bps
      Match: any 
      Queueing
      queue limit 64 packets
      (queue depth/total drops/no-buffer drops/flowdrops) 0/0/0/0
      (pkts output/bytes output) 0/0
      Fair-queue: per-flow queue limit 16 packets
*Dec 31 17:19:48.186: %SYS-5-CONFIG_I: Configured from console by console
```

(Your timestamp will differ, and the counters start at `0` right after the policy is attached.)

`Ethernet0/0` now shows `Service-policy output: WAN-EDGE-OUT` with all four classes (`VOICE`, `VIDEO`, `CRITICAL-DATA`, and `class-default`) enforced.

### Why this matters

The WAN link now enforces the configured priority, bandwidth, and fair-queuing rules whenever traffic leaves `DIST1` toward `WAN1`.
