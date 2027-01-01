# “Calls get no better treatment than anything else”

## See the marking on the WAN link and the DIST1 policies

Check which QoS service policy is applied on `WAN1`’s link from `DIST1`, and check the three VLAN subinterfaces on `DIST1`.

On WAN1:

```
show policy-map interface Ethernet0/0
```

On DIST1:

```
show policy-map interface Ethernet0/1.10
show policy-map interface Ethernet0/1.20
show policy-map interface Ethernet0/1.30
```

### How it works

(Classification, marking, DSCP `EF`, and trust boundaries are explained in the lesson *Why some traffic goes first*. Subinterfaces are explained in “I can’t reach the management tools”, and `class-map` and `policy-map` in “Voice enters its class, yet calls still suffer delay”.)

- `show policy-map interface <interface>` displays the QoS policy attached to one interface or subinterface, its packet and byte counters, and what action it takes (`QoS Set`). When no policy is attached, it prints nothing.
- `dscp default` is DSCP `0` (best-effort traffic with no priority mark).

### What you should see

From `show policy-map interface Ethernet0/0` on `WAN1`:

```text
 Ethernet0/0 

  Service-policy input: MARK-VOICE

    Class-map: class-default (match-any)  
      58 packets, 6536 bytes
      5 minute offered rate 0000 bps, drop rate 0000 bps
      Match: any 
      QoS Set
        dscp ef
          Packets marked 58
```

`WAN1` has `MARK-VOICE` attached inbound on `Ethernet0/0`. Its only class is `class-default` (`Match: any`), so it marks every single packet arriving from `DIST1` as `dscp ef` (`Packets marked 58`; your counts will vary).

All three `show policy-map interface` commands on `DIST1` return empty output:

- `Ethernet0/1.10` (user VLAN 10) has no input policy.
- `Ethernet0/1.20` (voice VLAN 20) has no input policy.
- `Ethernet0/1.30` (video VLAN 30) has no input policy.

### Why this matters

By the time traffic reaches `WAN1` on `Ethernet0/0`, user, voice, and video traffic are all mixed on one link. Marking everything `dscp ef` there treats bulk downloads like phone calls, and it happens after traffic has already left `DIST1`’s outbound queue.

## Move the policies to DIST1 and remove the WAN marking

Remove `MARK-VOICE` from `WAN1`, then attach `FROM-USERS`, `FROM-PHONE`, and `FROM-VIDEO` inbound on `DIST1`’s three VLAN subinterfaces.

On WAN1:

```
configure terminal
interface Ethernet0/0
no service-policy input MARK-VOICE
exit
no policy-map MARK-VOICE
end
```

On DIST1:

```
configure terminal
interface Ethernet0/1.10
service-policy input FROM-USERS
interface Ethernet0/1.20
service-policy input FROM-PHONE
interface Ethernet0/1.30
service-policy input FROM-VIDEO
end
```

### How it works

(Configuration levels, `interface`, `no`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `no service-policy input MARK-VOICE` detaches the policy from `Ethernet0/0`.
- `exit` returns to global configuration, and `no policy-map MARK-VOICE` deletes the unused policy map from `WAN1`.
- On `DIST1`, entering a subinterface such as `interface Ethernet0/1.10` opens subinterface mode (`DIST1(config-subif)#`). `service-policy input <name>` attaches each existing policy map to incoming traffic on that VLAN.

### What you should see

On `WAN1`, the prompt moves through `WAN1(config)#`, `WAN1(config-if)#`, back to `WAN1(config)#`, and returns to `WAN1#`. On `DIST1`, it moves into `DIST1(config-subif)#` for each subinterface and returns to `DIST1#`. Each router prints `%SYS-5-CONFIG_I` after you finish.

### Why this matters

Marking now happens where each VLAN still represents one kind of device, before traffic shares the uplink to `WAN1`, and `WAN1` no longer overwrites every packet with `dscp ef`.

## Prove that it’s fixed

Check `Ethernet0/1.10` on `DIST1` and `Ethernet0/0` on `WAN1`.

On DIST1:

```
show policy-map interface Ethernet0/1.10
```

On WAN1:

```
show policy-map interface Ethernet0/0
```

### What you should see

From `show policy-map interface Ethernet0/1.10` on `DIST1` (timestamps and counters will vary):

```text
 Ethernet0/1.10 

  Service-policy input: FROM-USERS

    Class-map: class-default (match-any)  
      3 packets, 184 bytes
      5 minute offered rate 0000 bps, drop rate 0000 bps
      Match: any 
      QoS Set
        dscp default
          Packets marked 3
*Dec 31 17:07:55.137: %SYS-5-CONFIG_I: Configured from console by console
```

`Ethernet0/1.10` now applies `FROM-USERS` inbound and marks packets `dscp default` (`Packets marked 3`). (`%SYS-5-CONFIG_I` appears right after the output confirming your change.) This check only inspects `Ethernet0/1.10`, not `.20` or `.30`.

Before you run the command on `WAN1`, the `%SYS-5-CONFIG_I` message from your earlier change may appear by itself (your timestamp will differ):

```text
*Dec 31 17:07:47.757: %SYS-5-CONFIG_I: Configured from console by console
WAN1#
```

Then `show policy-map interface Ethernet0/0` returns empty output, showing that `MARK-VOICE` is no longer applied on `WAN1`.

### Why this matters

`WAN1` stops treating all traffic as voice, and `DIST1` now enforces marking at the VLAN boundary where traffic enters the routed network.
