# “The app works on IPv4, but not on IPv6”

## Check that IPv4 works

Start by confirming that IPv4 traffic still works between the two networks. Ask PC1 to ping PC2 (`192.168.20.100`).

On PC1:

```
ping -c 4 192.168.20.100
```

### What you should see

```text
PING 192.168.20.100 (192.168.20.100): 56 data bytes
64 bytes from 192.168.20.100: seq=0 ttl=62 time=2.688 ms
64 bytes from 192.168.20.100: seq=1 ttl=62 time=2.829 ms
64 bytes from 192.168.20.100: seq=2 ttl=62 time=2.823 ms
64 bytes from 192.168.20.100: seq=3 ttl=62 time=2.822 ms

--- 192.168.20.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.688/2.790/2.829 ms
```

All four replies came back with `0% packet loss` and `ttl=62` (crossing R1 and R2). (`ping` and `-c` are explained in “I can print, but no websites open”.)

### Why this matters

IPv4 reaches PC2 cleanly, so the cables, ports, and IPv4 routes all work. That narrows the fault down to IPv6.

## See the IPv6 problem

Now test the IPv6 address of R2’s LAN port (`2001:db8:20::1`) from R1.

On R1:

```
ping ipv6 2001:db8:20::1
```

### What you should see

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 2001:DB8:20::1, timeout is 2 seconds:

% No valid route for destination
Success rate is 0 percent (0/1)
```

(`ping ipv6` is explained in “The two sites can’t reach each other over IPv6”.) R1 prints `% No valid route for destination` and stops after one try (`0/1`) instead of sending all five probes.

### Why this matters

You now have a failing IPv6 test—and R1 already told you it has no route to `2001:db8:20::1`.

## Look at the router's IPv6 addresses and routes

Check R1’s IPv6 addresses, compare R1’s and R2’s IPv6 routing tables, and test whether R1 can reach R2 over the link between them (`2001:db8:12::2`).

On R1:

```
show ipv6 interface brief
show ipv6 route
```

On R2:

```
show ipv6 route
```

On R1:

```
ping ipv6 2001:db8:12::2
```

### How it works

(`show ipv6 interface brief` is explained in “The two sites can’t reach each other over IPv6”, and `show ip route` in “I can’t reach the shared folder on the other side”.)

- `show ipv6 route` prints the router’s IPv6 routing table. Routers keep IPv4 and IPv6 routes in separate tables, so a working IPv4 route does not help IPv6.
- `C` (connected), `L` (local), and `S` (static) mean the same as in IPv4, except local host routes end in `/128` (one exact IPv6 address).
- `LC` marks the local address of a loopback interface (`Loopback0`), and `FF00::/8` via `Null0` is a built-in entry for IPv6 multicast traffic.

### What you should see

From R1’s `show ipv6 interface brief`, showing only the active ports (the unused ports show `[administratively down/down]` and `unassigned`):

```text
Ethernet0/0            [up/up]
    FE80::A8BB:CCFF:FE00:500
    2001:DB8:12::1
Ethernet0/1            [up/up]
    FE80::A8BB:CCFF:FE00:510
    2001:DB8:10::1
Loopback0              [up/up]
    FE80::A8BB:CCFF:FE00:500
    2001:DB8:1::1
```

From R1’s `show ipv6 route`, leaving out the code legend:

```text
IPv6 Routing Table - default - 6 entries
LC  2001:DB8:1::1/128 [0/0]
     via Loopback0, receive
C   2001:DB8:10::/64 [0/0]
     via Ethernet0/1, directly connected
L   2001:DB8:10::1/128 [0/0]
     via Ethernet0/1, receive
C   2001:DB8:12::/64 [0/0]
     via Ethernet0/0, directly connected
L   2001:DB8:12::1/128 [0/0]
     via Ethernet0/0, receive
L   FF00::/8 [0/0]
     via Null0, receive
```

R1 has no entry for `2001:DB8:20::/64`.

From R2’s `show ipv6 route`, leaving out the code legend:

```text
IPv6 Routing Table - default - 7 entries
LC  2001:DB8:2::2/128 [0/0]
     via Loopback0, receive
S   2001:DB8:10::/64 [1/0]
     via 2001:DB8:12::1
C   2001:DB8:12::/64 [0/0]
     via Ethernet0/0, directly connected
L   2001:DB8:12::2/128 [0/0]
     via Ethernet0/0, receive
C   2001:DB8:20::/64 [0/0]
     via Ethernet0/1, directly connected
L   2001:DB8:20::1/128 [0/0]
     via Ethernet0/1, receive
L   FF00::/8 [0/0]
     via Null0, receive
```

R2 already has a static route back to R1’s LAN: `S   2001:DB8:10::/64 [1/0]` via `2001:DB8:12::1`. It also shows R2’s address on the shared link: `2001:DB8:12::2`.

From `ping ipv6 2001:db8:12::2` on R1:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 2001:DB8:12::2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/2/6 ms
```

All five replies come back (`5/5`), proving R1 can reach R2 over IPv6 on their shared link.

### Why this matters

The IPv6 link works, and R2 already knows the way back to `2001:DB8:10::/64`. The missing piece is a static route on R1 to `2001:DB8:20::/64`.

## Add the missing route

Add an IPv6 static route on R1 pointing `2001:db8:20::/64` to R2 (`2001:db8:12::2`), then check R1’s IPv6 routing table again.

On R1:

```
configure terminal
ipv6 route 2001:db8:20::/64 2001:db8:12::2
end
show ipv6 route
```

### How it works

(Configuration levels, `end`, and running versus saved settings are explained in “I can’t reach the shared folder on the other side”, and `ip route` in “We can’t reach the other office”.)

- `ipv6 route` adds an IPv6 static route.
- Unlike IPv4 `ip route`, which uses a dotted mask (`255.255.255.0`), IPv6 puts the prefix length right after a slash: `2001:db8:20::/64`.
- `2001:db8:12::2` is the next hop—R2’s IPv6 address on the shared link.

### What you should see

From R1’s `show ipv6 route`, leaving out the code legend:

```text
IPv6 Routing Table - default - 7 entries
LC  2001:DB8:1::1/128 [0/0]
     via Loopback0, receive
C   2001:DB8:10::/64 [0/0]
     via Ethernet0/1, directly connected
L   2001:DB8:10::1/128 [0/0]
     via Ethernet0/1, receive
C   2001:DB8:12::/64 [0/0]
     via Ethernet0/0, directly connected
L   2001:DB8:12::1/128 [0/0]
     via Ethernet0/0, receive
S   2001:DB8:20::/64 [1/0]
     via 2001:DB8:12::2
L   FF00::/8 [0/0]
     via Null0, receive
```

The new `S` entry for `2001:DB8:20::/64 [1/0]` via `2001:DB8:12::2` is now in the table (`7 entries`). A `%SYS-5-CONFIG_I` message may appear afterward, noting the configuration changed.

### Why this matters

Adding this one static route completes the IPv6 path in both directions without changing R2.

## Prove that it's fixed

Repeat the IPv6 ping from R1 to `2001:db8:20::1`, then run it again using R1’s LAN port (`Ethernet0/1`) as the source.

On R1:

```
ping ipv6 2001:db8:20::1
ping ipv6 2001:db8:20::1 source Ethernet0/1
```

### How it works

- Without `source`, a router sends a ping from the address of the outgoing port—here, `Ethernet0/0` (`2001:DB8:12::1`).
- Adding `source Ethernet0/1` tells R1 to send the ping from `Ethernet0/1`’s IPv6 address (`2001:DB8:10::1`), which sits on R1’s LAN.
- That tests both directions: R1’s new route toward `2001:DB8:20::1`, and R2’s static route back to `2001:DB8:10::/64`.

### What you should see

From `ping ipv6 2001:db8:20::1`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 2001:DB8:20::1, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

From `ping ipv6 2001:db8:20::1 source Ethernet0/1`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 2001:DB8:20::1, timeout is 2 seconds:
Packet sent with a source address of 2001:DB8:10::1
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

Both pings succeed (`5/5`). Notice the extra line confirming `source address of 2001:DB8:10::1`.

### Why this matters

A passing ping from `source Ethernet0/1` proves traffic goes from R1’s LAN network to R2’s LAN network and comes back cleanly.
