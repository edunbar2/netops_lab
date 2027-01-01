# “Calls sound choppy when the network is busy”

## See the policy on the phone VLAN

Check which input QoS policy is attached to VLAN 20’s subinterface (`Ethernet0/1.20`) on `DIST1`, where traffic from `IP_PHONE` enters the router.

On DIST1:

```
show policy-map interface Ethernet0/1.20
```

### How it works

(DSCP `EF`, voice marking, and the trust boundary are explained in the lesson *Why some traffic goes first*.)

- `show policy-map interface <interface>` shows any QoS policy attached to that interface, the classes inside it, and how many packets each class has seen.
- `Service-policy input` means the policy runs on traffic **entering** the interface.
- Under each `Class-map` line, `match-any` means a packet matches if it fits any listed `Match` condition (`any` catches everything left over).
- `5 minute offered rate` and `drop rate` show recent traffic speed and drops; `QoS Set` and `Packets marked` show what mark the router applied and how many packets it changed.

### What you should see

```text
 Ethernet0/1.20 

  Service-policy input: FROM-USERS

    Class-map: class-default (match-any)  
      28 packets, 1730 bytes
      5 minute offered rate 0000 bps, drop rate 0000 bps
      Match: any 
      QoS Set
        dscp default
          Packets marked 28
```

(Your packet and byte counts will differ.)

`Ethernet0/1.20` is using `FROM-USERS` as its input policy. That policy has only `class-default`, which sets every packet to `dscp default` (`0`).

### Why this matters

Because `FROM-USERS` overwrites every mark to `0`, voice packets arriving from `IP_PHONE` lose their `EF` mark at `DIST1` before they ever reach the WAN queue.

## Put the phone policy back on the phone VLAN

Remove `FROM-USERS` from `Ethernet0/1.20` and apply `FROM-PHONE` in its place.

On DIST1:

```
configure terminal
interface Ethernet0/1.20
no service-policy input FROM-USERS
service-policy input FROM-PHONE
end
```

### How it works

- `no service-policy input FROM-USERS` removes the wrong input policy so the new one can take its place (an interface holds only one input policy at a time).
- `service-policy input FROM-PHONE` attaches the policy intended for the voice VLAN, which preserves `dscp ef` and resets everything else to `dscp default`.

### What you should see

The prompt moves into subinterface configuration mode (`DIST1(config-subif)#`) and returns to `DIST1#` after `end`.

### Why this matters

Swapping the input policy on `Ethernet0/1.20` lets `DIST1` trust the phone’s voice mark (`EF`) without opening up the same trust to user PCs on other VLANs.

## Prove that it’s fixed

Check `show policy-map interface Ethernet0/1.20` on `DIST1` again.

On DIST1:

```
show policy-map interface Ethernet0/1.20
```

### What you should see

```text
 Ethernet0/1.20 

  Service-policy input: FROM-PHONE

    Class-map: MARKED-VOICE (match-any)  
      0 packets, 0 bytes
      5 minute offered rate 0000 bps, drop rate 0000 bps
      Match:  dscp ef (46)
        0 packets, 0 bytes
        5 minute rate 0 bps
      QoS Set
        dscp ef
          Packets marked 0

    Class-map: class-default (match-any)  
      0 packets, 0 bytes
      5 minute offered rate 0000 bps, drop rate 0000 bps
      Match: any 
      QoS Set
        dscp default
          Packets marked 0
*Dec 31 17:09:59.228: %SYS-5-CONFIG_I: Configured from console by console
```

(Your timestamp will differ, and the counters start at `0` right after the policy is attached.)

`Ethernet0/1.20` now shows `Service-policy input: FROM-PHONE`. Class `MARKED-VOICE` matches `dscp ef (46)` and keeps `dscp ef`, while `class-default` resets any other traffic to `dscp default`.

### Why this matters

Voice packets from `IP_PHONE` now keep their `EF` mark when they enter `DIST1`, so the WAN port can recognize and prioritize them, while unmarked or improperly marked traffic on the voice VLAN is still reset to `0`.
