# “Internal sites work, but the internet doesn’t”

## See the problem for yourself

Ask USER to ping the outside test server (`198.51.100.100`). Wait until the prompt returns—a ping with no replies takes about 13 seconds.

On USER:

```
ping -c 4 198.51.100.100
```

### What you should see

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

Four messages went out and none came back. (`ping` and `-c` are explained in “I can print, but no websites open”.)

### Why this matters

You now have a failing test to repeat after your fix.

## Find how far you get

Check that USER can still reach its local gateway (`EDGE`, at `192.168.50.1`).

On USER:

```
ping -c 4 192.168.50.1
```

### What you should see

```text
64 bytes from 192.168.50.1: seq=0 ttl=255 time=1.445 ms
64 bytes from 192.168.50.1: seq=1 ttl=255 time=1.501 ms
64 bytes from 192.168.50.1: seq=2 ttl=255 time=1.401 ms
64 bytes from 192.168.50.1: seq=3 ttl=255 time=1.471 ms

--- 192.168.50.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.401/1.454/1.501 ms
```

All four replies come back with `0% packet loss` and `ttl=255`.

### Why this matters

USER reaches `EDGE` cleanly, so the inside network is working. Check `EDGE` next.

## Look at the edge router's routes

Inspect `EDGE`’s routing table, check its running config for static routes, then ping the ISP router (`203.0.113.1`) and the outside test server (`198.51.100.100`).

On EDGE:

```
show ip route
show running-config | include ip route
ping 203.0.113.1
ping 198.51.100.100
```

### How it works

(`show ip route` and router `ping` are explained in “I can’t reach the shared folder on the other side”; `| include` is explained in “Which router is this switch connected to?”.)

- **Gateway of last resort** is Cisco’s name for a router’s default route: the next hop used when no more specific route matches a destination.
- Testing `203.0.113.1` (the ISP across `203.0.113.0/30`) separately from `198.51.100.100` checks whether the ISP link itself works.

### What you should see

From `show ip route` on `EDGE`, leaving out the code legend:

```text
Gateway of last resort is not set

      5.0.0.0/32 is subnetted, 1 subnets
C        5.5.5.5 is directly connected, Loopback0
      192.168.50.0/24 is variably subnetted, 2 subnets, 2 masks
C        192.168.50.0/24 is directly connected, Ethernet0/0
L        192.168.50.1/32 is directly connected, Ethernet0/0
      192.168.51.0/24 is variably subnetted, 2 subnets, 2 masks
C        192.168.51.0/24 is directly connected, Ethernet0/2
L        192.168.51.1/32 is directly connected, Ethernet0/2
      203.0.113.0/24 is variably subnetted, 2 subnets, 2 masks
C        203.0.113.0/30 is directly connected, Ethernet0/1
L        203.0.113.2/32 is directly connected, Ethernet0/1
```

`Gateway of last resort is not set`, and no route covers `198.51.100.100`.

`show running-config | include ip route` prints nothing at all—no static routes are configured.

From `ping 203.0.113.1`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 203.0.113.1, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

From `ping 198.51.100.100` (takes about 10 seconds):

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 198.51.100.100, timeout is 2 seconds:
.....
Success rate is 0 percent (0/5)
```

`EDGE` reaches the ISP (`5/5`), yet cannot reach `198.51.100.100` (`0/5`).

### Why this matters

The ISP link works, and `EDGE` simply has no route for outside networks.

## Add the default route

Add a default route pointing to `203.0.113.1`, then inspect `EDGE`’s routing table again.

On EDGE:

```
configure terminal
ip route 0.0.0.0 0.0.0.0 203.0.113.1
end
show ip route
```

### How it works

(`ip route` is explained in “We can’t reach the other office”.)

- Setting both the network and mask to `0.0.0.0` (`0.0.0.0 0.0.0.0`) creates a default route (`0.0.0.0/0`). It matches any destination that has no more specific route and sends it to `203.0.113.1`.
- In `show ip route`, the `*` in `S*` means “candidate default”—a static route the router can use as its gateway of last resort.

### What you should see

From `show ip route` on `EDGE`, leaving out the code legend:

```text
Gateway of last resort is 203.0.113.1 to network 0.0.0.0

S*    0.0.0.0/0 [1/0] via 203.0.113.1
      5.0.0.0/32 is subnetted, 1 subnets
C        5.5.5.5 is directly connected, Loopback0
      192.168.50.0/24 is variably subnetted, 2 subnets, 2 masks
C        192.168.50.0/24 is directly connected, Ethernet0/0
L        192.168.50.1/32 is directly connected, Ethernet0/0
      192.168.51.0/24 is variably subnetted, 2 subnets, 2 masks
C        192.168.51.0/24 is directly connected, Ethernet0/2
L        192.168.51.1/32 is directly connected, Ethernet0/2
      203.0.113.0/24 is variably subnetted, 2 subnets, 2 masks
C        203.0.113.0/30 is directly connected, Ethernet0/1
L        203.0.113.2/32 is directly connected, Ethernet0/1
```

Two things are new: `Gateway of last resort is 203.0.113.1 to network 0.0.0.0` and `S*    0.0.0.0/0 [1/0] via 203.0.113.1`.

### Why this matters

One catch-all route sends all unknown outside traffic to the ISP without listing every network on the internet.

## Prove that it's fixed

Test `198.51.100.100` from `EDGE`, then repeat the original ping from `USER`.

On EDGE:

```
ping 198.51.100.100
```

On USER:

```
ping -c 4 198.51.100.100
```

### What you should see

From `EDGE`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 198.51.100.100, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

(`%SYS-5-CONFIG_I` may appear after the ping; it only notes that the configuration changed.)

From `USER`:

```text
64 bytes from 198.51.100.100: seq=0 ttl=62 time=2.366 ms
64 bytes from 198.51.100.100: seq=1 ttl=62 time=2.252 ms
64 bytes from 198.51.100.100: seq=2 ttl=62 time=2.170 ms
64 bytes from 198.51.100.100: seq=3 ttl=62 time=2.606 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.170/2.348/2.606 ms
```

All four replies come back with `0% packet loss` and `ttl=62` (crossing both `EDGE` and `ISP`).

### Why this matters

Testing from both `EDGE` and `USER` proves traffic leaves the router, crosses the ISP, and returns all the way to the user.
