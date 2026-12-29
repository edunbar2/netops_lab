# “We can’t reach the other office”

## See the problem for yourself

Ask PC1 to ping PC2 (`192.168.20.100`) in the other office. Wait until the prompt returns—a ping with no replies takes about 13 seconds.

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

Four messages went out and none came back. (`ping` and `-c` are explained in “I can print, but no websites open”.)

### Why this matters

You now have a failing test to repeat after your fix.

## Find how far you get

Test each PC’s local gateway, then trace the path from PC1 toward PC2.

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
traceroute -n -w 2 -q 1 -m 4 192.168.20.100
```

### How it works

(`traceroute` is explained in “I can’t reach the shared folder on the other side”.) The options keep the trace short and clear:

- `-n` prints IP addresses instead of looking up names.
- `-w 2` waits up to `2` seconds for each reply.
- `-q 1` sends `1` probe per hop.
- `-m 4` stops after at most `4` hops.

### What you should see

Both gateway pings succeed with `4 packets transmitted, 4 packets received, 0% packet loss` and `ttl=255` (PC1 reaches `192.168.10.1`; PC2 reaches `192.168.20.1`).

From `traceroute` on PC1:

```text
traceroute to 192.168.20.100 (192.168.20.100), 4 hops max, 46 byte packets
 1  192.168.10.1  1.305 ms
 2  192.168.10.1  1.052 ms !H
```

- Hop `1` reaches `192.168.10.1` (R1).
- Hop `2` comes back from `192.168.10.1` with `!H`, meaning host unreachable: R1 has no route to `192.168.20.100`.

### Why this matters

Both local networks work. The `!H` points straight at R1 as the place where traffic stops.

## Look at the routing tables

Compare R1’s routing table with R2’s, then test PC2 directly from R1.

On R1:

```
show ip route
```

On R2:

```
show ip route
```

On R1:

```
ping 192.168.20.100
```

### How it works

(`show ip route` is explained in “I can’t reach the shared folder on the other side”, and `ping` from a router sends `5` probes.)

- A line starting with `S` is a static route entered by hand.
- In `[1/0]`, the first number (`1`) is the administrative distance—how much the router trusts a static route (lower wins, as taught in “How routers pick a route”). The second number (`0`) is the metric for a static route pointing to a next hop.

### What you should see

From `show ip route` on R1, leaving out most of the code legend:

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
```

R1 has no route to `192.168.20.0/24`, and `Gateway of last resort is not set`.

From `show ip route` on R2, leaving out the code legend:

```text
Gateway of last resort is not set

      2.0.0.0/32 is subnetted, 1 subnets
C        2.2.2.2 is directly connected, Loopback0
      10.0.0.0/8 is variably subnetted, 2 subnets, 2 masks
C        10.12.12.0/30 is directly connected, Ethernet0/0
L        10.12.12.2/32 is directly connected, Ethernet0/0
S     192.168.10.0/24 [1/0] via 10.12.12.1
      192.168.20.0/24 is variably subnetted, 2 subnets, 2 masks
C        192.168.20.0/24 is directly connected, Ethernet0/1
L        192.168.20.1/32 is directly connected, Ethernet0/1
```

R2 already has a static route back to PC1’s office: `S     192.168.10.0/24 [1/0] via 10.12.12.1`. Notice R1 and R2 share `10.12.12.0/30`, with R1 at `10.12.12.1` and R2 at `10.12.12.2`.

From `ping 192.168.20.100` on R1 (takes about 10 seconds):

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 192.168.20.100, timeout is 2 seconds:
.....
Success rate is 0 percent (0/5)
```

Five dots and `0/5` confirm R1 itself cannot reach PC2.

### Why this matters

The problem is one-sided: R2 already knows the way back to `192.168.10.0/24`, while R1 has no route to `192.168.20.0/24`.

## Add the missing route

Add a static route on R1 for `192.168.20.0/24`, then inspect R1’s routing table again.

On R1:

```
configure terminal
ip route 192.168.20.0 255.255.255.0 10.12.12.2
end
show ip route
```

### How it works

(Configuration levels, `end`, and running versus saved settings are explained in “I can’t reach the shared folder on the other side”.)

`ip route` adds a static route using three values:

- `192.168.20.0` is the destination network (PC2’s office).
- `255.255.255.0` is the subnet mask (the same as `/24`).
- `10.12.12.2` is the next hop—R2’s address on the shared link.

### What you should see

From `show ip route` on R1, leaving out the code legend:

```text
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

The new line `S     192.168.20.0/24 [1/0] via 10.12.12.2` appears at the bottom. (`%SYS-5-CONFIG_I` also appears right after, noting the configuration changed.)

### Why this matters

Adding this one static route on R1 completes the path in both directions without touching R2 or either PC.

## Prove that it's fixed

Repeat the ping from PC1 to PC2, test the return trip from PC2 to PC1, and run the same traceroute from PC1.

On PC1:

```
ping -c 4 192.168.20.100
```

On PC2:

```
ping -c 4 192.168.10.100
```

On PC1:

```
traceroute -n -w 2 -q 1 -m 4 192.168.20.100
```

### What you should see

From PC1:

```text
64 bytes from 192.168.20.100: seq=0 ttl=62 time=3.341 ms
64 bytes from 192.168.20.100: seq=1 ttl=62 time=3.004 ms
64 bytes from 192.168.20.100: seq=2 ttl=62 time=2.973 ms
64 bytes from 192.168.20.100: seq=3 ttl=62 time=4.387 ms

--- 192.168.20.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.973/3.426/4.387 ms
```

From PC2:

```text
64 bytes from 192.168.10.100: seq=0 ttl=62 time=2.784 ms
64 bytes from 192.168.10.100: seq=1 ttl=62 time=3.134 ms
64 bytes from 192.168.10.100: seq=2 ttl=62 time=2.706 ms
64 bytes from 192.168.10.100: seq=3 ttl=62 time=2.757 ms

--- 192.168.10.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.706/2.845/3.134 ms
```

Both pings show `0% packet loss` and `ttl=62` (crossing both R1 and R2).

From `traceroute` on PC1:

```text
traceroute to 192.168.20.100 (192.168.20.100), 4 hops max, 46 byte packets
 1  192.168.10.1  1.314 ms
 2  10.12.12.2  2.089 ms
 3  192.168.20.100  2.404 ms
```

The `!H` is gone. Traffic goes from PC1 to R1 (`192.168.10.1`), across to R2 (`10.12.12.2`), and on to PC2 (`192.168.20.100`).

### Why this matters

Checking R1’s table only confirms what you typed. Passing pings both ways and a clean three-hop `traceroute` prove the two offices can talk.
