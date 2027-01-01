# “Our edge device keeps losing its neighbor”

## See the problem for yourself

Check the OSPF neighbor table on `EDGE1`.

On EDGE1:

```
show ip ospf neighbor
```

### What you should see

(`show ip ospf neighbor` is explained in “The new branch can’t reach head office”.)

The command prints nothing and returns straight to `EDGE1#`. `EDGE1` currently has no OSPF neighbor.

### Why this matters

With no OSPF neighbor, `EDGE1` cannot exchange routes over OSPF. You now have a failing check to repeat after your fix.

## Check that the control-plane list still lets OSPF into the class

Inspect the `CONTROL-PLANE-OSPF` access list on `EDGE1` to confirm OSPF packets are being matched by the CoPP class.

On EDGE1:

```
show access-lists CONTROL-PLANE-OSPF
```

### How it works

(`show access-lists` is explained in “We blocked that traffic, but it still gets through”, and how Control Plane Policing uses access lists, class maps, and policy maps is explained in the lesson *Protecting the router’s own processor*.)

Unlike an access list applied directly to an interface, `CONTROL-PLANE-OSPF` does not allow or drop packets by itself. Here, `permit` only selects OSPF packets so the CoPP class map can put them into its class.

### What you should see

```text
Extended IP access list CONTROL-PLANE-OSPF
    10 permit ospf any any (21 matches)
```

Line `10` permits `ospf any any`, and `(21 matches)` (your count may differ) confirms OSPF traffic is reaching `EDGE1` and entering the class.

### Why this matters

The access list is not the problem. Because OSPF packets are matching `CONTROL-PLANE-OSPF`, the fault must be in what the CoPP policy does with that class.

## Find the action for the routing class

Check the policy attached to `EDGE1`’s control plane.

On EDGE1:

```
show policy-map control-plane
```

### How it works

(`show policy-map` and `match-any` are explained in “Voice enters its class, yet calls still suffer delay”, and CoPP policing in *Protecting the router’s own processor*.)

- `show policy-map control-plane` shows the `Service-policy input:` attached to the router’s control plane, along with packet counters and actions for each class.
- Under `police:`, `cir 64000 bps` is the Committed Information Rate (the allowed steady rate, 64,000 bits per second), and `bc 2000 bytes` is the normal burst size (2,000 bytes).
- `conformed` counts packets within that rate, and `exceeded` counts packets above it. Each has its own action (`transmit` or `drop`).

### What you should see

```text
 Control Plane

  Service-policy input: CONTROL-PLANE-POLICY

    Class-map: CONTROL-PLANE-ROUTING (match-any)
      Match: access-group name CONTROL-PLANE-OSPF
        21 packets, 2390 bytes
        5 minute rate 0 bps
      police:
          cir 64000 bps, bc 2000 bytes
        conformed 21 packets, 2390 bytes; actions:
          drop
        exceeded 0 packets, 0 bytes; actions:
          drop
        conformed 0000 bps, exceeded 0000 bps

    Class-map: class-default (match-any)
      Match: any
```

All `21 packets` (`2390 bytes`; your counts may differ) stayed within the `64000 bps` rate (`conformed`), and `0 packets` exceeded it. Even so, both `conformed` and `exceeded` are set to `drop`, so `EDGE1` throws away every OSPF packet aimed at its CPU.

### Why this matters

A policer should let conforming traffic through and only drop excess bursts. Setting `drop` for conforming packets blocks OSPF completely.

## Let the conforming OSPF traffic transmit

Replace the policer line under `CONTROL-PLANE-ROUTING` so conforming packets are transmitted while excess bursts are still dropped. Wait about 60 seconds before checking the neighbor table.

On EDGE1:

```
configure terminal
policy-map CONTROL-PLANE-POLICY
class CONTROL-PLANE-ROUTING
no police 64000 conform-action drop exceed-action drop
police 64000 conform-action transmit exceed-action drop
end
<!-- wait 60 -->
```

### How it works

(`policy-map` and `class` configuration modes are explained in “Voice enters its class, yet calls still suffer delay”.)

- `no police 64000 conform-action drop exceed-action drop` removes the broken policer rule.
- `police 64000 conform-action transmit exceed-action drop` keeps the `64000` bps limit and `exceed-action drop`, while changing `conform-action` to `transmit`. Typing `police` opens police configuration mode (`EDGE1(config-pmap-c-police)#`), and `end` returns straight to `EDGE1#`.

### What you should see

```text
EDGE1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE1(config)#policy-map CONTROL-PLANE-POLICY
EDGE1(config-pmap)#class CONTROL-PLANE-ROUTING
EDGE1(config-pmap-c)#no police 64000 conform-action drop exceed-action drop
EDGE1(config-pmap-c)#police 64000 conform-action transmit exceed-action drop
EDGE1(config-pmap-c-police)#end
```

While you wait, `%SYS-5-CONFIG_I` confirms the configuration change, and an `%OSPF-5-ADJCHG` message shows neighbor `2.2.2.2` on `Ethernet0/0` moving from `LOADING` to `FULL` (timestamps will differ).

### Why this matters

Fixing only `conform-action` restores OSPF while keeping rate-limit protection in place if traffic ever exceeds `64000` bps.

## Prove that it's fixed

Check `show ip ospf neighbor` on `EDGE1` again.

On EDGE1:

```
show ip ospf neighbor
```

### What you should see

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
2.2.2.2           1   FULL/DR         00:00:38    10.80.1.2       Ethernet0/0
```

Neighbor `2.2.2.2` (`10.80.1.2` on `Ethernet0/0`) is now `FULL/DR` (`Dead Time` will vary).

### Why this matters

A `FULL/DR` neighbor proves OSPF messages now pass the CoPP policer and reach `EDGE1`’s CPU.
