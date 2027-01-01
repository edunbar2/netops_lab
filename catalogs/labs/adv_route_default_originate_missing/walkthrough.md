# “We can’t reach anything outside our sites”

## See the problem for yourself

Check whether `R1_CORE` has a default route, then ping `203.0.113.1` (`ISP`) from `R4_BRANCH`. A ping with no replies takes about 10 seconds, so wait until the prompt returns.

On R1_CORE:

```
show ip route 0.0.0.0
```

On R4_BRANCH:

```
ping 203.0.113.1
```

### What you should see

(`show ip route 0.0.0.0` is explained in “Nothing in the office can get out to the internet”, and `ping` from a router in “I can’t reach the shared folder on the other side”.)

From `R1_CORE`:

```text
% Network not in table
```

From `R4_BRANCH`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 203.0.113.1, timeout is 2 seconds:
.....
Success rate is 0 percent (0/5)
```

`R1_CORE` has no `0.0.0.0/0` route, and `R4_BRANCH` gets `0 percent (0/5)` pinging `203.0.113.1`.

### Why this matters

You have confirmed the internal routers lack a default route toward the internet edge.

## Find the edge router’s default route

Check `R2_EDGE`’s default route, look for any `default` line in its running configuration, and check `show ip protocols`.

On R2_EDGE:

```
show ip route 0.0.0.0
show running-config | include default
show ip protocols
```

### What you should see

(`show ip protocols` is explained in “The new branch can’t reach head office”, and `| include` in “Which router is this switch connected to?”.)

From `show ip route 0.0.0.0`:

```text
Routing entry for 0.0.0.0/0, supernet
  Known via "static", distance 1, metric 0, candidate default path
  Routing Descriptor Blocks:
  * 203.0.113.1
      Route metric is 0, traffic share count is 1
```

`show running-config | include default` prints nothing at all.

From `show ip protocols`, keeping only the `ospf 10` block (ignoring `application` and `bgp 65010`):

```text
Routing Protocol is "ospf 10"
  Outgoing update filter list for all interfaces is not set
  Incoming update filter list for all interfaces is not set
  Router ID 2.2.2.2
  Number of areas in this router is 1. 1 normal 0 stub 0 nssa
  Maximum path: 4
  Routing for Networks:
    10.140.0.0 0.0.255.255 area 0
  Routing Information Sources:
    Gateway         Distance      Last Update
    4.4.4.4              110      00:00:53
    1.1.1.1              110      00:01:02
    3.3.3.3              110      00:01:02
  Distance: (default is 110)
```

`R2_EDGE` already has a static default route to `203.0.113.1`, yet nothing in its configuration tells OSPF to advertise that default route to the rest of the site.

### Why this matters

As the lesson *Passing routes between protocols* explains, OSPF will not advertise a router’s static default route until you tell it to originate one.

## Look at what the core learns

Check `R1_CORE`’s OSPF routing table and its OSPF summary LSAs to see what internal routers currently receive.

On R1_CORE:

```
show ip route ospf
show ip ospf database summary
```

### What you should see

(`show ip route ospf` is explained in “The new branch can’t reach head office”, `O IA` and `O E2` in “R1_ABR and R3_AREA10 never become neighbors”, and `show ip ospf database summary` in “The routes to one part of our network look wrong”.)

From `show ip route ospf`, leaving out the code legend:

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 13 subnets, 4 masks
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:01:03, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:01:03, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:00:54, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:00:55, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:01:03, Ethernet0/1
O E2     10.140.200.0/24 [110/20] via 10.140.13.2, 00:00:54, Ethernet0/1
O E2     10.140.201.0/24 [110/20] via 10.140.13.2, 00:00:54, Ethernet0/1
O E2     10.140.202.0/24 [110/20] via 10.140.13.2, 00:00:54, Ethernet0/1
```

From `show ip ospf database summary`:

```text
            OSPF Router with ID (1.1.1.1) (Process ID 10)

		Summary Net Link States (Area 0)

  LS age: 106
  Options: (No TOS-capability, DC, Upward)
  LS Type: Summary Links(Network)
  Link State ID: 10.140.100.0 (summary Network Number)
  Advertising Router: 3.3.3.3
  LS Seq Number: 80000001
  Checksum: 0xC077
  Length: 28
  Network Mask: /22
	MTID: 0 	Metric: 1
```

`R1_CORE` learns all internal and redistributed prefixes (`10.140.x.x`), including `O IA 10.140.100.0/22` in the summary database—so OSPF adjacencies are healthy. Only `0.0.0.0/0` is missing, leaving `Gateway of last resort is not set`.

### Why this matters

This rules out broken neighbors or filtering; `R2_EDGE` simply is not originating a default route into OSPF.

## Turn on default origination in OSPF

Add `default-information originate` under `router ospf 10` on `R2_EDGE`, then wait about 60 seconds for the default route to flood through OSPF.

On R2_EDGE:

```
configure terminal
router ospf 10
default-information originate
end
<!-- wait 60 -->
```

### How it works

(`default-information originate` and when `always` is needed are explained in the lesson *Passing routes between protocols*.)

- Because `R2_EDGE` already has a static `0.0.0.0/0` route in its routing table, `default-information originate` (without `always`) advertises `0.0.0.0/0` into OSPF as an external route.

### What you should see

The prompt returns to `R2_EDGE#`. Wait about 60 seconds before checking.

### Why this matters

`R2_EDGE` now shares its default route with every OSPF router inside the network.

## Prove that it’s fixed

Check `R1_CORE`’s OSPF routing table and repeat the ping to `203.0.113.1` from `R4_BRANCH`.

On R1_CORE:

```
show ip route ospf
```

On R4_BRANCH:

```
ping 203.0.113.1
```

### How it works

- `O*E2  0.0.0.0/0 [110/1]` is an OSPF external type 2 default route: `*` marks it as a candidate default route, and `1` is OSPF’s default seed metric for originated default routes.

### What you should see

From `R1_CORE`, leaving out the code legend:

```text
Gateway of last resort is 10.140.12.2 to network 0.0.0.0

O*E2  0.0.0.0/0 [110/1] via 10.140.12.2, 00:01:02, Ethernet0/0
      10.0.0.0/8 is variably subnetted, 13 subnets, 4 masks
O        10.140.2.2/32 [110/11] via 10.140.12.2, 00:02:09, Ethernet0/0
O        10.140.3.3/32 [110/11] via 10.140.13.2, 00:02:09, Ethernet0/1
O        10.140.4.4/32 [110/21] via 10.140.13.2, 00:02:00, Ethernet0/1
O        10.140.34.0/30 [110/20] via 10.140.13.2, 00:02:01, Ethernet0/1
O IA     10.140.100.0/22 [110/11] via 10.140.13.2, 00:02:09, Ethernet0/1
O E2     10.140.200.0/24 [110/20] via 10.140.13.2, 00:02:00, Ethernet0/1
O E2     10.140.201.0/24 [110/20] via 10.140.13.2, 00:02:00, Ethernet0/1
O E2     10.140.202.0/24 [110/20] via 10.140.13.2, 00:02:00, Ethernet0/1
```

From `R4_BRANCH`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 203.0.113.1, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 3/3/4 ms
```

`R1_CORE` now shows `Gateway of last resort is 10.140.12.2 to network 0.0.0.0` (`O*E2  0.0.0.0/0 [110/1]`), and `R4_BRANCH` reaches `203.0.113.1` with `100 percent (5/5)`.

### Why this matters

Internal routers now learn the default route from `R2_EDGE`, restoring reachability outside the sites.
