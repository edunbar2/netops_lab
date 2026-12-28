# “I can’t reach the shared folder on the other side”

## See the problem for yourself

Before you change anything, make the failure happen yourself. Ask PC1 to ping PC2 (`192.168.20.100`). A ping with no replies takes a few seconds to finish, so wait until the prompt comes back.

On PC1:

```
ping -c 4 192.168.20.100
```

### What you should see

```text
PING 192.168.20.100 (192.168.20.100): 56 data bytes

--- 192.168.20.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) Four messages went out and none came back.

### Why this matters

You now have a failing test to repeat after your fix.

## Find how far you get

Test each PC’s local gateway, check PC1’s routing table, and then trace the path from PC1 toward PC2 to see where traffic stops.

On PC1:

```
ping -c 4 192.168.10.1
```

On PC2:

```
ping -c 4 192.168.20.1
```

On PC1:

```
ip route
traceroute -n -w 2 -q 1 -m 4 192.168.20.100
```

### How it works

(`ip route` is explained in “I can print, but no websites open”.)

`traceroute` lists each router (hop) along the path to a destination by sending probes that expire one hop further each time. Each router replies with its own address.

- `-n` prints numeric IP addresses instead of looking up names.
- `-w 2` waits up to `2` seconds for a reply at each hop.
- `-q 1` sends `1` probe per hop, keeping the output short.
- `-m 4` stops after at most `4` hops.
- `192.168.20.100` is the destination (PC2).

### What you should see

Both gateway pings succeed with `4 packets transmitted, 4 packets received, 0% packet loss` and `ttl=255`.

From `ip route` on PC1:

```text
default via 192.168.10.1 dev eth0
192.168.10.0/24 dev eth0 scope link  src 192.168.10.100
```

PC1 already has the right default gateway (`192.168.10.1`), so this is not the same problem as the first lab.

From `traceroute` on PC1:

```text
traceroute to 192.168.20.100 (192.168.20.100), 4 hops max, 46 byte packets
 1  192.168.10.1  1.309 ms
 2  192.168.10.1  1.111 ms !H
```

- Line `1` reaches `192.168.10.1` (R1).
- Line `2` comes back from `192.168.10.1` again with `!H`. That `!H` means R1 answered that it has no way to reach `192.168.20.100`.

### Why this matters

Both PCs reach their own routers, and PC1’s default route is right. `traceroute` points straight at R1 as the place where traffic stops, so check R1 next.

## Look at the router's interfaces

Check R1’s ports, look closely at the link to R2 (`Ethernet0/0`), and inspect R1’s routing table.

On R1:

```
show ip interface brief
show interfaces Ethernet0/0
show ip route
```

### How it works

(`show` commands, the `#` prompt, and `show ip interface brief` are explained in “I can print, but no websites open”.)

- `show interfaces Ethernet0/0` shows full details for that one interface. You only need the first few lines here.
- `show ip route` shows the router’s routing table: the networks it knows how to reach and where to send traffic for them. It begins with a legend of letter codes:
  - `C` (connected): a network plugged straight into an active port on this router.
  - `L` (local): the router’s own exact `/32` address on that active port.
  - `S` (static): a route entered by hand in the router’s configuration.

### What you should see

From `show ip interface brief`, leaving out the unused ports between `Ethernet0/2` and `Loopback0`:

```text
Interface              IP-Address      OK? Method Status                Protocol
Ethernet0/0            10.12.12.1      YES manual administratively down down
Ethernet0/1            192.168.10.1    YES manual up                    up
Ethernet0/2            unassigned      YES NVRAM  administratively down down
Loopback0              1.1.1.1         YES manual up                    up
```

- `Status` is the state of the port itself (power, cable, or whether someone turned it off).
- `Protocol` is the line protocol state: whether data can actually pass across the link. A working interface says `up` in both columns.
- `up` means turned on and working.
- `down` means not working right now (for example, a cable problem or the other end is off).
- `administratively down` means someone turned the port off in the configuration.

`Ethernet0/0` has the address `10.12.12.1`, yet it is `administratively down` and `down`. `Ethernet0/1` and `Loopback0` are both `up` and `up`.

From the top of `show interfaces Ethernet0/0`:

```text
Ethernet0/0 is administratively down, line protocol is down
  Hardware is AmdP2, address is aabb.cc00.0a00 (bia aabb.cc00.0a00)
  Description: to R2
  Internet address is 10.12.12.1/30
```

- The first line confirms `Ethernet0/0` is turned off in the configuration, so its line protocol is `down` too.
- `Description: to R2` shows this is the link to R2.
- `Internet address is 10.12.12.1/30` shows its IPv4 address.
- You can ignore the `Hardware` line and all the counters below these lines here.

From `show ip route`, leaving out most of the code legend:

```text
Codes: L - local, C - connected, S - static, R - RIP, M - mobile, B - BGP

Gateway of last resort is not set

      1.0.0.0/32 is subnetted, 1 subnets
C        1.1.1.1 is directly connected, Loopback0
      192.168.10.0/24 is variably subnetted, 2 subnets, 2 masks
C        192.168.10.0/24 is directly connected, Ethernet0/1
L        192.168.10.1/32 is directly connected, Ethernet0/1
```

Both `Ethernet0/0`’s network (`10.12.12.0/30`) and the route to `192.168.20.0/24` are missing. While the link is off, R1 cannot reach the next router (`10.12.12.2`), so the route to `192.168.20.0/24` is not in the table.

### Why this matters

You have found the cause: `Ethernet0/0`, the link to R2, is turned off on R1. That also removes the route to PC2’s network from R1’s routing table, which explains the `!H` in `traceroute`.

## Turn the interface on

Turn `Ethernet0/0` back on. That is the only change you need.

On R1:

```
configure terminal
interface Ethernet0/0
no shutdown
end
```

### How it works

Cisco routers have configuration levels, and the prompt tells you which one you are on.

- `R1#` is where you inspect status and run checks.
- `configure terminal` moves you to `R1(config)#`, where changes apply to the whole router.
- `interface Ethernet0/0` moves you to `R1(config-if)#`, where changes apply only to `Ethernet0/0`.
- Putting `no` in front of a command removes or reverses it. `shutdown` turns a port off, so `no shutdown` turns it back on.
- `end` takes you straight back to `R1#`.

A change works as soon as you press Enter — that updates the **running** settings. It does not change the **saved** settings yet, so if the router restarts it loads the saved settings again. On a real network, save with `copy running-config startup-config` once you have tested your fix.

### What you should see

The prompt changes as you move down the levels and then returns to `R1#`:

```text
R1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
R1(config)#
R1(config)#interface Ethernet0/0
R1(config-if)#
R1(config-if)#no shutdown
R1(config-if)#
R1(config-if)#end
R1#
```

A few seconds later, log messages appear on their own (your timestamps will differ):

```text
*Dec 28 22:13:51.800: %SYS-5-CONFIG_I: Configured from console by console
*Dec 28 22:13:52.872: %LINK-3-UPDOWN: Interface Ethernet0/0, changed state to up
*Dec 28 22:13:53.872: %LINEPROTO-5-UPDOWN: Line protocol on Interface Ethernet0/0, changed state to up
```

- `%SYS-5-CONFIG_I` notes that someone changed the configuration.
- `%LINK-3-UPDOWN` shows `Ethernet0/0` itself changed state to `up`.
- `%LINEPROTO-5-UPDOWN` shows its line protocol changed state to `up`.

That takes only a few seconds. None of these messages are errors.

### Why this matters

You changed one setting on one interface. Small changes are easy to verify and easy to reverse (`shutdown`).

## Check the router

Confirm that `Ethernet0/0` is up, see what changed in R1’s routing table, and ping R2 (`10.12.12.2`) across the link.

On R1:

```
show ip interface brief
show ip route
ping 10.12.12.2
```

### How it works

`ping` on a Cisco router works differently from Linux:

- You do not need `-c`. The router sends `5` messages and stops on its own.
- Each `!` means one reply came back. A `.` means a reply did not arrive in time.

### What you should see

From `show ip interface brief`, leaving out the unused ports between `Ethernet0/2` and `Loopback0`:

```text
Interface              IP-Address      OK? Method Status                Protocol
Ethernet0/0            10.12.12.1      YES manual up                    up
Ethernet0/1            192.168.10.1    YES manual up                    up
Ethernet0/2            unassigned      YES NVRAM  administratively down down
Loopback0              1.1.1.1         YES manual up                    up
```

`Ethernet0/0` now shows `up` in both `Status` and `Protocol`.

From `show ip route`, leaving out most of the code legend:

```text
Codes: L - local, C - connected, S - static, R - RIP, M - mobile, B - BGP

Gateway of last resort is not set

      1.0.0.0/32 is subnetted, 1 subnets
C        1.1.1.1 is directly connected, Loopback0
      10.0.0.0/8 is variably subnetted, 2 subnets, 2 masks
C        10.12.12.0/30 is directly connected, Ethernet0/0
L        10.12.12.1/32 is directly connected, Ethernet0/0
      192.168.10.0/24 is variably subnetted, 2 subnets, 2 masks
C        192.168.10.0/24 is directly connected, Ethernet0/1
L        192.168.10.1/32 is directly connected, Ethernet0/1
S     192.168.20.0/24 [1/0] via 10.12.12.2
```

- The `C` and `L` entries for `10.12.12.0/30` and `10.12.12.1/32` are back.
- The `S` (static) route `192.168.20.0/24 [1/0] via 10.12.12.2` returned by itself once the link came up. (You can ignore `[1/0]` here.)

From `ping 10.12.12.2`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.12.12.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

Five `!` marks and `Success rate is 100 percent (5/5)` prove R1 can reach R2.

### Why this matters

You did not have to touch the routing table. Bringing `Ethernet0/0` back up restored the route to `192.168.20.0/24` automatically, and R1 can now talk to R2.

## Prove that it's fixed

Repeat the `ping` and `traceroute` from PC1 to PC2 to verify the whole path.

On PC1:

```
ping -c 4 192.168.20.100
traceroute -n -w 2 -q 1 -m 4 192.168.20.100
```

### What you should see

From `ping -c 4 192.168.20.100`:

```text
64 bytes from 192.168.20.100: seq=0 ttl=62 time=2.987 ms
64 bytes from 192.168.20.100: seq=1 ttl=62 time=2.643 ms
64 bytes from 192.168.20.100: seq=2 ttl=62 time=2.630 ms
64 bytes from 192.168.20.100: seq=3 ttl=62 time=2.651 ms

--- 192.168.20.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.630/2.727/2.987 ms
```

All four replies came back with `0% packet loss` and `ttl=62` (two routers crossed).

From `traceroute -n -w 2 -q 1 -m 4 192.168.20.100`:

```text
traceroute to 192.168.20.100 (192.168.20.100), 4 hops max, 46 byte packets
 1  192.168.10.1  1.349 ms
 2  10.12.12.2  1.961 ms
 3  192.168.20.100  2.131 ms
```

The `!H` is gone. Traffic goes from PC1 to R1 (`192.168.10.1`), across to R2 (`10.12.12.2`), and on to PC2 (`192.168.20.100`).

### Why this matters

Checking R1 alone is not enough. A passing ping and a clean three-hop `traceroute` from PC1 prove PC1 can now reach PC2.
