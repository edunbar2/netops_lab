# “Campus PCs can’t reach our services on the new address”

## See the problem for yourself

Test both the IPv4 and IPv6 addresses of the services server from `USER_PC`.

On USER_PC:

```
ping -c 4 10.60.40.101
ping -c 4 2001:db8:60:40::101
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”.)

From the IPv4 ping:

```text
PING 10.60.40.101 (10.60.40.101): 56 data bytes
64 bytes from 10.60.40.101: seq=0 ttl=62 time=1.181 ms
64 bytes from 10.60.40.101: seq=1 ttl=62 time=1.138 ms
64 bytes from 10.60.40.101: seq=2 ttl=62 time=1.440 ms
64 bytes from 10.60.40.101: seq=3 ttl=62 time=1.457 ms

--- 10.60.40.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.138/1.304/1.457 ms
```

From the IPv6 ping:

```text
PING 2001:db8:60:40::101 (2001:db8:60:40::101): 56 data bytes

--- 2001:db8:60:40::101 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

IPv4 reaches `10.60.40.101` with `0% packet loss`, while IPv6 to `2001:db8:60:40::101` loses all four packets (`100% packet loss`).

### Why this matters

Because IPv4 works end to end, the cabling and hosts are up; the fault affects only IPv6 traffic.

## Find the path the user PC takes

Confirm `USER_PC` reaches its gateway (`10.60.20.1`), then check `R2`’s IPv6 route to the services subnet and its IPv6 access lists.

On USER_PC:

```
ping -c 4 10.60.20.1
```

On R2:

```
show ipv6 route 2001:db8:60:40::/64
show ipv6 access-list
```

### How it works

(How access lists evaluate lines top-down and stop at the first match is explained in the lesson *How an access list decides*.)

- `show ipv6 access-list` prints named IPv6 ACLs. Unlike IPv4 ACLs, IPv6 rules use prefix lengths like `/64` instead of wildcard masks, and put the sequence number at the end of each line (`sequence 10`).
- The `(N matches)` count shows how many packets hit that rule.

### What you should see

From `USER_PC`:

```text
PING 10.60.20.1 (10.60.20.1): 56 data bytes
64 bytes from 10.60.20.1: seq=0 ttl=255 time=0.643 ms
64 bytes from 10.60.20.1: seq=1 ttl=255 time=0.795 ms
64 bytes from 10.60.20.1: seq=2 ttl=255 time=0.792 ms
64 bytes from 10.60.20.1: seq=3 ttl=255 time=0.890 ms

--- 10.60.20.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 0.643/0.780/0.890 ms
```

From `R2` (`show ipv6 route <prefix>` is explained in “Nobody can reach our services server on the new address”):

```text
Routing entry for 2001:DB8:60:40::/64
  Known via "ospf 10", distance 110, metric 20, type intra area
  Route count is 1/1, share count 0
  Routing paths:
    FE80::A8BB:CCFF:FE00:1400, Ethernet0/1
      Route metric is 20, traffic share count is 1
      From FE80::A8BB:CCFF:FE00:1400
      Last updated 00:00:53 ago
```

From `show ipv6 access-list`:

```text
IPv6 access list USERS_V6_IN
    deny ipv6 2001:DB8:60:20::/64 2001:DB8:60:40::/64 (4 matches) sequence 10
    permit ipv6 any any (14 matches) sequence 20
```

`R2` has an OSPF route to `2001:DB8:60:40::/64`, but sequence `10` of `USERS_V6_IN` explicitly denies IPv6 traffic from `2001:DB8:60:20::/64` to `2001:DB8:60:40::/64`, and it already shows `(4 matches)`—one for each ping packet `USER_PC` sent.

### Why this matters

The route is valid, and the hit counter proves sequence `10` is dropping `USER_PC`’s IPv6 packets before they ever reach the `permit ipv6 any any` line at sequence `20`.

## Look at the filter on the user interface

Check how `USERS_V6_IN` is applied on `R2`’s `Ethernet0/2` interface.

On R2:

```
show running-config interface Ethernet0/2
```

### How it works

- `ipv6 traffic-filter <name> in` is the IPv6 equivalent of IPv4’s `ip access-group`. It attaches a named IPv6 ACL to an interface in the `in` or `out` direction.

### What you should see

```text
interface Ethernet0/2
 description Campus users LAN
 ip address 10.60.20.1 255.255.255.0
 ipv6 address 2001:DB8:60:20::1/64
 ipv6 traffic-filter USERS_V6_IN in
 ipv6 ospf 10 area 0
end
```

(`show running-config interface` is explained in “Since I moved desks, nothing works”.)

`ipv6 traffic-filter USERS_V6_IN in` filters packets entering `R2` from the campus users LAN (`2001:DB8:60:20::/64`).

### Why this matters

This confirms which interface and direction apply the blocking ACL before removing it.

## Remove the filter and the access list

Detach `USERS_V6_IN` from `Ethernet0/2`, exit back to global configuration, and remove the ACL definition. Wait about 60 seconds after returning to `R2#` before checking.

On R2:

```
configure terminal
interface Ethernet0/2
no ipv6 traffic-filter USERS_V6_IN in
exit
no ipv6 access-list USERS_V6_IN
end
<!-- wait 60 -->
```

### How it works

- `no ipv6 traffic-filter USERS_V6_IN in` stops `R2` from filtering inbound IPv6 traffic on `Ethernet0/2`.
- `exit` returns to global configuration so `no ipv6 access-list USERS_V6_IN` can delete the unused ACL.

### What you should see

The prompt returns to `R2#`. Wait about 60 seconds before testing.

### Why this matters

Removing both the interface binding and the ACL removes the block cleanly without leaving stale security rules behind.

## Prove that it’s fixed

Verify that `R2`’s IPv6 configuration no longer contains the filter, and repeat the IPv6 ping from `USER_PC`.

On R2:

```
show running-config | include ipv6
```

On USER_PC:

```
ping -c 4 2001:db8:60:40::101
```

### What you should see

After waiting on `R2`, the change message appears by itself (your timestamp will differ):

```text
*Dec 31 17:26:46.502: %SYS-5-CONFIG_I: Configured from console by console
```

From `show running-config | include ipv6`:

```text
ipv6 unicast-routing
ipv6 cef
 ipv6 address 2001:DB8:60:2::2/128
 ipv6 ospf 10 area 0
 ipv6 address 2001:DB8:60:12::2/64
 ipv6 ospf 10 area 0
 ipv6 address 2001:DB8:60:24::1/64
 ipv6 ospf 10 area 0
 ipv6 address 2001:DB8:60:20::1/64
 ipv6 ospf 10 area 0
ipv6 router ospf 10
```

From `USER_PC`:

```text
PING 2001:db8:60:40::101 (2001:db8:60:40::101): 56 data bytes
64 bytes from 2001:db8:60:40::101: seq=0 ttl=62 time=5.531 ms
64 bytes from 2001:db8:60:40::101: seq=1 ttl=62 time=1.567 ms
64 bytes from 2001:db8:60:40::101: seq=2 ttl=62 time=1.446 ms
64 bytes from 2001:db8:60:40::101: seq=3 ttl=62 time=1.640 ms

--- 2001:db8:60:40::101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.446/2.546/5.531 ms
```

`USERS_V6_IN` and `ipv6 traffic-filter` are both gone from `R2`, and all four IPv6 pings from `USER_PC` to `2001:db8:60:40::101` succeed (`0% packet loss`).

### Why this matters

Matching the test that failed before the change confirms IPv6 traffic between the user and services subnets now flows normally.
