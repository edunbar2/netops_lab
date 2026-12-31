# “Nobody can reach our services server on the new address”

## See the problem

Check which IPv6 routes R1 has learned through OSPF, check SVC_SRV’s default route, and test two IPv6 pings from R1: one to the services LAN gateway (`2001:db8:60:40::1`) and one to R4’s loopback (`2001:db8:60:4::4`).

On R1:

```
show ipv6 route ospf
```

On SVC_SRV:

```
ip -6 route
```

On R1:

```
ping ipv6 2001:db8:60:40::1
ping ipv6 2001:db8:60:4::4
```

### How it works

(`ip -6 route` is explained in “Some sites work, but the new IPv6 app won’t open”, `ping ipv6` in “The two sites can’t reach each other over IPv6”, and `show ipv6 route` in “The app works on IPv4, but not on IPv6”.)

- `show ipv6 route ospf` shows only the IPv6 routes learned from OSPFv3, leaving out connected and local routes.
- `% No valid route for destination` in `ping ipv6` means the router has no route at all for that address, so it stops without sending a packet (`0/1`).

### What you should see

From R1’s `show ipv6 route ospf` (the code legend is left out):

```text
IPv6 Routing Table - default - 13 entries
O   2001:DB8:60:2::2/128 [110/10]
     via FE80::A8BB:CCFF:FE00:200, Ethernet0/0
O   2001:DB8:60:3::3/128 [110/10]
     via FE80::A8BB:CCFF:FE00:300, Ethernet0/1
O   2001:DB8:60:4::4/128 [110/20]
     via FE80::A8BB:CCFF:FE00:200, Ethernet0/0
     via FE80::A8BB:CCFF:FE00:300, Ethernet0/1
O   2001:DB8:60:20::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:200, Ethernet0/0
O   2001:DB8:60:24::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:200, Ethernet0/0
O   2001:DB8:60:30::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:300, Ethernet0/1
O   2001:DB8:60:34::/64 [110/20]
     via FE80::A8BB:CCFF:FE00:300, Ethernet0/1
```

From SVC_SRV’s `ip -6 route`:

```text
2001:db8:60:40::/64 dev eth0  metric 256 
fe80::/64 dev eth0  metric 256 
default via 2001:db8:60:40::1 dev eth0  metric 1024 
default via fe80::a8bb:ccff:fe00:420 dev eth0  metric 1024  expires 0sec
```

From R1’s pings:

```text
% No valid route for destination
Success rate is 0 percent (0/1)
```

```text
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 2/3/7 ms
```

- SVC_SRV belongs to `2001:db8:60:40::/64` and uses `2001:db8:60:40::1` as its gateway.
- R1 can reach R4’s loopback (`2001:db8:60:4::4`) and learns `2001:DB8:60:20::/64` and `2001:DB8:60:30::/64`, but `2001:DB8:60:40::/64` is missing from the table.

### Why this matters

R1 can already reach R4 over IPv6, so the core links and OSPFv3 neighbor relationships work. The missing prefix belongs on R4 itself.

## Check R4’s services LAN settings

List R4’s IPv6 addresses, then compare its services LAN port (`Ethernet0/2`) with a working port (`Ethernet0/0`).

On R4:

```
show ipv6 interface brief
show running-config interface Ethernet0/2
show running-config interface Ethernet0/0
```

### How it works

(`show ipv6 interface brief` is explained in “The two sites can’t reach each other over IPv6”, and `show running-config interface` in “Since I moved desks, nothing works”.)

- `ipv6 enable` turns on IPv6 on a port with only a link-local (`FE80::`) address. That lets OSPFv3 form neighbors on the link, but without a global IPv6 address the router has no subnet prefix to advertise.

### What you should see

From `show ipv6 interface brief` (unused ports `Ethernet0/3` through `Serial9/3`, all `administratively down/down`, are left out):

```text
Ethernet0/0            [up/up]
    FE80::A8BB:CCFF:FE00:400
    2001:DB8:60:24::2
Ethernet0/1            [up/up]
    FE80::A8BB:CCFF:FE00:410
    2001:DB8:60:34::2
Ethernet0/2            [up/up]
    FE80::A8BB:CCFF:FE00:420
Loopback0              [up/up]
    FE80::A8BB:CCFF:FE00:400
    2001:DB8:60:4::4
```

From `show running-config interface Ethernet0/2`:

```text
interface Ethernet0/2
 description Services LAN
 ip address 10.60.40.1 255.255.255.0
 ipv6 enable
 ipv6 ospf 10 area 0
end
```

From `show running-config interface Ethernet0/0`:

```text
interface Ethernet0/0
 description to R2
 ip address 10.60.24.2 255.255.255.252
 ipv6 address 2001:DB8:60:24::2/64
 ipv6 ospf 10 area 0
end
```

- `Ethernet0/2` has its IPv4 address (`10.60.40.1`) and `ipv6 ospf 10 area 0`, so IPv4 works fine.
- Unlike `Ethernet0/0`, `Ethernet0/2` has no global `ipv6 address`—only `ipv6 enable` and its link-local address `FE80::A8BB:CCFF:FE00:420`.

### Why this matters

Because `Ethernet0/2` has no global IPv6 address, R4 has no `2001:db8:60:40::/64` network to advertise into OSPFv3. You have found the cause.

## Restore the IPv6 address on the services LAN

Add SVC_SRV’s gateway address (`2001:db8:60:40::1/64`) to `Ethernet0/2` on R4, then wait about 60 seconds for OSPFv3 to share the route across the network.

On R4:

```
configure terminal
interface Ethernet0/2
ipv6 address 2001:db8:60:40::1/64
end
<!-- wait 60 -->
```

### How it works

(`ipv6 address` is explained in “The two sites can’t reach each other over IPv6”.)

Adding `2001:db8:60:40::1/64` to an interface that already has `ipv6 ospf 10 area 0` makes R4 advertise `2001:db8:60:40::/64` into OSPFv3 automatically.

### What you should see

The prompt returns to `R4#`. Wait about 60 seconds before testing.

### Why this matters

Restoring the missing global IPv6 address gives SVC_SRV its configured gateway and lets R4 advertise the services subnet.

## Prove that it’s fixed

Repeat the failing ping on R1 and inspect the specific IPv6 route for `2001:db8:60:40::/64`.

On R1:

```
ping ipv6 2001:db8:60:40::1
show ipv6 route 2001:db8:60:40::/64
```

### How it works

- `show ipv6 route <prefix>` shows the details for one IPv6 prefix: which protocol learned it, its distance and metric, and every next-hop path.

### What you should see

```text
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 2/2/3 ms
```

```text
Routing entry for 2001:DB8:60:40::/64
  Known via "ospf 10", distance 110, metric 30, type intra area
  Route count is 2/2, share count 0
  Routing paths:
    FE80::A8BB:CCFF:FE00:200, Ethernet0/0
      Route metric is 30, traffic share count is 1
      From FE80::A8BB:CCFF:FE00:200
      Last updated 00:01:01 ago
    FE80::A8BB:CCFF:FE00:300, Ethernet0/1
      Route metric is 30, traffic share count is 1
      From FE80::A8BB:CCFF:FE00:300
      Last updated 00:01:01 ago
```

- All five pings succeed.
- R1 now learns `2001:DB8:60:40::/64` via `ospf 10` over both `Ethernet0/0` (R2) and `Ethernet0/1` (R3).

### Why this matters

The failing ping now passes and the route is present over both equal-cost paths, proving the missing IPv6 address on R4 `Ethernet0/2` was the fault.
