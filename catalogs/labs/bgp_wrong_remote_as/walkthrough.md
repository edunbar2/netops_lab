# “Our provider connection is up, but nothing goes through it”

## See the problem for yourself

Check that `COMPA_EDGE1` can reach `ISP1`’s address on the shared link (`198.51.100.5`), then look at `COMPA_EDGE1`’s BGP neighbor summary.

On COMPA_EDGE1:

```
ping 198.51.100.5
show ip bgp summary
```

### How it works

(`ping` from a router is explained in “I can’t reach the shared folder on the other side”, and how BGP uses AS numbers, TCP port 179, and Open messages to reach `Established` in “How networks trade routes with BGP”.)

- `show ip bgp summary` prints one summary line at the top with this router’s BGP router ID and its own `local AS number`.
- The table at the bottom has one row per configured BGP neighbor:
  - `Neighbor` is the peer’s IP address.
  - `V` is the BGP version (`4`).
  - `AS` is the AS number this router expects the peer to use.
  - `MsgRcvd` and `MsgSent` count BGP messages received and sent.
  - `Up/Down` shows how long the session has been in its current state.
  - `State/PfxRcd` shows a word (such as `Idle`, `Active`, or `Closing`) while the session is down. Once the session is `Established`, this column shows a **number**: how many prefixes the peer has sent.

### What you should see

From `ping 198.51.100.5`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 198.51.100.5, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

From `show ip bgp summary`:

```text
BGP router identifier 10.255.10.1, local AS number 65100
BGP table version is 1, main routing table version 1
7 network entries using 1736 bytes of memory
7 path entries using 952 bytes of memory
4/0 BGP path/bestpath attribute entries using 1184 bytes of memory
0 BGP route-map cache entries using 0 bytes of memory
0 BGP filter-list cache entries using 0 bytes of memory
BGP using 3872 total bytes of memory
BGP activity 7/0 prefixes, 7/0 paths, scan interval 60 secs
7 networks peaked at 06:03:22 Dec 31 2026 UTC (00:00:38.762 ago)

Neighbor        V           AS MsgRcvd MsgSent   TblVer  InQ OutQ Up/Down  State/PfxRcd
198.51.100.5    4        65001       2       2        1    0    0 00:00:03 Closing
```

All five pings succeed (`100 percent (5/5)`). In `show ip bgp summary`, `COMPA_EDGE1` is in `local AS number 65100` and expects `198.51.100.5` to be in AS `65001`. Here `State/PfxRcd` says `Closing` after exchanging 2 messages each way. Because the router keeps retrying and closing the session, that state changes from moment to moment — you may see `Idle` or `Active` instead of `Closing`.

### Why this matters

The link and IP addresses work, so the problem is inside BGP itself. Next, check the BGP configuration on `COMPA_EDGE1`.

## Look at what the router was told about ISP1

Display the BGP section of `COMPA_EDGE1`’s running configuration.

On COMPA_EDGE1:

```
show running-config | section router bgp
```

### What you should see

(`| section` is explained in “The new branch can’t reach head office”.)

```text
router bgp 65100
 bgp log-neighbor-changes
 network 10.255.10.1 mask 255.255.255.255
 redistribute ospf 10
 neighbor 198.51.100.5 remote-as 65001
```

A BGP log message, such as a `%BGP-4-MSGDUMP` hex dump, may print in the middle of this output. Ignore it.

`router bgp 65100` matches `COMPA_EDGE1`’s own AS number. The line `neighbor 198.51.100.5 remote-as 65001` tells `COMPA_EDGE1` that `ISP1` should be in AS `65001`. (Ignore `network` and `redistribute ospf 10` for now — they share internal routes once the session comes up.)

### Why this matters

You now see the exact AS number `COMPA_EDGE1` expects. Compare it with the AS number `ISP1` actually uses.

## Check what ISP1 really is

Run `show ip bgp summary` on `ISP1` to see `ISP1`’s own AS number and how it sees its neighbors.

On ISP1:

```
show ip bgp summary
```

### What you should see

```text
BGP router identifier 203.0.113.1, local AS number 65000
BGP table version is 16, main routing table version 16
15 network entries using 3720 bytes of memory
15 path entries using 2040 bytes of memory
9/9 BGP path/bestpath attribute entries using 2664 bytes of memory
4 BGP AS-PATH entries using 96 bytes of memory
0 BGP route-map cache entries using 0 bytes of memory
0 BGP filter-list cache entries using 0 bytes of memory
BGP using 8520 total bytes of memory
BGP activity 15/0 prefixes, 15/0 paths, scan interval 60 secs
15 networks peaked at 06:03:52 Dec 31 2026 UTC (00:00:14.537 ago)

Neighbor        V           AS MsgRcvd MsgSent   TblVer  InQ OutQ Up/Down  State/PfxRcd
198.51.100.2    4        65000      10       7       16    0    0 00:01:11       10
198.51.100.6    4        65100       0       0        1    0    0 never    Idle
198.51.100.10   4        65200       5      13       16    0    0 00:01:13        2
198.51.100.14   4        65302       5      13       16    0    0 00:01:20        2
```

- `ISP1`’s first line says `local AS number 65000`, not `65001`.
- For `198.51.100.6` (`COMPA_EDGE1`), `ISP1` already expects AS `65100`, which is right, and its state is `Idle` (`never` up).
- `ISP1`’s other three neighbors (`198.51.100.2`, `198.51.100.10`, and `198.51.100.14`) are up and sending `10`, `2`, and `2` prefixes, so `ISP1`’s BGP process itself is healthy.

### Why this matters

`COMPA_EDGE1` is configured with `65001`, while `ISP1` really belongs to AS `65000`. That mismatch is why the session is dropped before it can come up.

## Correct the remote AS

Enter BGP configuration mode on `COMPA_EDGE1`, remove the wrong `remote-as 65001` line, and replace it with `remote-as 65000`. After `end`, wait about 60 seconds for the session to connect and trade routes.

On COMPA_EDGE1:

```
configure terminal
router bgp 65100
no neighbor 198.51.100.5 remote-as 65001
neighbor 198.51.100.5 remote-as 65000
end
<!-- wait 60 -->
```

### How it works

(`configure terminal`, `no`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `router bgp 65100` opens BGP configuration mode (`COMPA_EDGE1(config-router)#`) for this router’s AS (`65100`).
- Remove the wrong `remote-as 65001` line with `no`, then add `neighbor 198.51.100.5 remote-as 65000`.
- Because `COMPA_EDGE1` keeps retrying against `ISP1`, BGP log messages may print right on the console before or between your commands. Just keep typing.
- The line `%BGP-3-NOTIFICATION: sent to neighbor 198.51.100.5 passive 2/2 (peer in wrong AS) 2 bytes FDE8` tells you directly why the session failed: `ISP1` sent an AS number that did not match (`FDE8` in hexadecimal is `65000`). Yours may say `active` instead of `passive`, depending on which router opened that connection.
- The `%BGP-4-MSGDUMP` message right under it is a raw hexadecimal dump of that rejected message. You can ignore it.

### What you should see

Timestamps and the exact moment these log messages land will vary:

```text
*Dec 31 06:04:01.836: %BGP-5-NBR_RESET: Neighbor 198.51.100.5 passive reset (BGP Notification sent)
*Dec 31 06:04:01.836: %BGP-5-ADJCHANGE: neighbor 198.51.100.5 passive Down BGP Notification sent
COMPA_EDGE1#
*Dec 31 06:04:02.860: %BGP-5-NBR_RESET: Neighbor 198.51.100.5 active reset (BGP Notification sent)
*Dec 31 06:04:02.860: %BGP-5-ADJCHANGE: neighbor 198.51.100.5 active Down BGP Notification sent
*Dec 31 06:04:02.861: %BGP_SESSION-5-ADJCHANGE: neighbor 198.51.100.5 IPv4 Unicast topology base removed from session  BGP Notification sent
*Dec 31 06:04:03.809: %BGP-3-NOTIFICATION: sent to neighbor 198.51.100.5 passive 2/2 (peer in wrong AS) 2 bytes FDE8
COMPA_EDGE1#
*Dec 31 06:04:03.810: %BGP-4-MSGDUMP: unsupported or mal-formatted message received from 198.51.100.5:
FFFF FFFF FFFF FFFF FFFF FFFF FFFF FFFF 0039 0104 FDE8 00B4 CB00 7101 1C02 0601
0400 0100 0102 0280 0002 0202 0002 0246 0002 0641 0400 00FD E8
COMPA_EDGE1#
COMPA_EDGE1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
COMPA_EDGE1(config)#router bgp 65100
*Dec 31 06:04:07.980: %BGP-5-NBR_RESET: Neighbor 198.51.100.5 passive reset (BGP Notification sent)
*Dec 31 06:04:07.980: %BGP-5-ADJCHANGE: neighbor 198.51.100.5 passive Down BGP Notification sent
COMPA_EDGE1(config-router)#no neighbor 198.51.100.5 remote-as 65001
COMPA_EDGE1(config-router)#neighbor 198.51.100.5 remote-as 65000
COMPA_EDGE1(config-router)#end
*Dec 31 06:04:10.980: %BGP-5-ADJCHANGE: neighbor 198.51.100.5 Up
*Dec 31 06:04:11.719: %SYS-5-CONFIG_I: Configured from console by console
```

After you enter `remote-as 65000`, `%BGP-5-ADJCHANGE: neighbor 198.51.100.5 Up` confirms the BGP session came up. It can take a few seconds to appear, so it may show up during the wait. (`%SYS-5-CONFIG_I` only notes that the configuration changed.)

### Why this matters

Both sides now agree on each other’s AS numbers, so BGP can complete the handshake and start exchanging routes.

## Prove that it’s fixed

Check `show ip bgp summary` again on `COMPA_EDGE1`, then check which routes BGP added to the routing table.

On COMPA_EDGE1:

```
show ip bgp summary
show ip route bgp
```

### How it works

(`show ip route` and `[AD/metric]` are explained in “We can’t reach the other office”, and administrative distance in “Why does our traffic use the slow backup link?”.)

- `show ip route bgp` shows only routes learned through BGP (marked `B`).
- `[20/0]` means administrative distance `20` (the default for eBGP) and metric `0`.

### What you should see

From `show ip bgp summary`:

```text
BGP router identifier 10.255.10.1, local AS number 65100
BGP table version is 16, main routing table version 16
15 network entries using 3720 bytes of memory
15 path entries using 2040 bytes of memory
9/9 BGP path/bestpath attribute entries using 2664 bytes of memory
4 BGP AS-PATH entries using 144 bytes of memory
0 BGP route-map cache entries using 0 bytes of memory
0 BGP filter-list cache entries using 0 bytes of memory
BGP using 8568 total bytes of memory
BGP activity 15/0 prefixes, 15/0 paths, scan interval 60 secs
15 networks peaked at 06:04:10 Dec 31 2026 UTC (00:01:02.877 ago)

Neighbor        V           AS MsgRcvd MsgSent   TblVer  InQ OutQ Up/Down  State/PfxRcd
198.51.100.5    4        65000      19       9       16    0    0 00:01:01        8
```

`AS` is now `65000`, and `State/PfxRcd` shows `8` instead of a state word — the session is `Established` and has received 8 prefixes.

From `show ip route bgp`:

```text
Codes: L - local, C - connected, S - static, R - RIP, M - mobile, B - BGP
       D - EIGRP, EX - EIGRP external, O - OSPF, IA - OSPF inter area
       N1 - OSPF NSSA external type 1, N2 - OSPF NSSA external type 2
       E1 - OSPF external type 1, E2 - OSPF external type 2, m - OMP
       n - NAT, Ni - NAT inside, No - NAT outside, Nd - NAT DIA
       i - IS-IS, su - IS-IS summary, L1 - IS-IS level-1, L2 - IS-IS level-2
       ia - IS-IS inter area, * - candidate default, U - per-user static route
       H - NHRP, G - NHRP registered, g - NHRP registration summary
       o - ODR, P - periodic downloaded static route, l - LISP
       a - application route
       + - replicated route, % - next hop override, p - overrides from PfR
       & - replicated local route overrides by connected

Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 15 subnets, 3 masks
B        10.20.20.0/24 [20/0] via 198.51.100.5, 00:01:02
B        10.31.31.0/24 [20/0] via 198.51.100.5, 00:01:02
B        10.32.32.0/24 [20/0] via 198.51.100.5, 00:01:02
B        10.255.20.1/32 [20/0] via 198.51.100.5, 00:01:02
B        10.255.31.1/32 [20/0] via 198.51.100.5, 00:01:02
B        10.255.32.1/32 [20/0] via 198.51.100.5, 00:01:02
      203.0.113.0/32 is subnetted, 2 subnets
B        203.0.113.1 [20/0] via 198.51.100.5, 00:01:02
B        203.0.113.2 [20/0] via 198.51.100.5, 00:01:02
```

All eight `B` routes are installed in the routing table via `198.51.100.5`, matching the `8` in `State/PfxRcd`.

### Why this matters

An `Established` session with received BGP routes in the routing table proves `COMPA_EDGE1` and `ISP1` are now trading routes properly.
