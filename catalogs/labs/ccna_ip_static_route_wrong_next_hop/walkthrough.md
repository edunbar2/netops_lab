# “The other office went dark after a change”

## See the problem for yourself

Ask PC1 to ping PC2 (`192.168.20.100`). A ping with no replies takes about 13 seconds.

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

All four messages were lost (`100% packet loss`). (`ping` and `-c` are explained in “I can print, but no websites open”.)

### Why this matters

You now have a failing test to repeat after your fix.

## Find how far you get

Check that PC1 can reach its own gateway (`192.168.10.1`), then trace the path toward PC2 (`192.168.20.100`).

On PC1:

```
ping -c 4 192.168.10.1
traceroute -n -w 2 -q 1 -m 4 192.168.20.100
```

### What you should see

`ping -c 4 192.168.10.1` succeeds with `4 packets transmitted, 4 packets received, 0% packet loss` and `ttl=255`.

From `traceroute`:

```text
traceroute to 192.168.20.100 (192.168.20.100), 4 hops max, 46 byte packets
 1  192.168.10.1  1.313 ms
 2  192.168.10.1  1.170 ms !H
```

(`traceroute` and `!H` are explained in “I can’t reach the shared folder on the other side” and “We can’t reach the other office”.) Traffic reaches R1 (`192.168.10.1`), and R1 replies `!H` because it has no usable route to `192.168.20.100`.

### Why this matters

PC1’s local network works, and the `!H` points straight at R1.

## Look at the static route

Compare R1’s active static routes with what is saved in its running configuration, check R1’s port addresses, and ping both next-hop addresses.

On R1:

```
show ip route static
show running-config | include ip route
show ip interface brief
ping 10.12.12.99
ping 10.12.12.2
```

### How it works

(`| include` is explained in “Which router is this switch connected to?”, and `show ip interface brief` in “I can print, but no websites open”.)

- `show ip route static` lists only the static routes that are currently active in the routing table.
- The next hop of a static route must be on a network the router can get to (the lesson “How routers pick a route” shows why). Here `10.12.12.99` is outside every network R1 knows, so the line stays in the running configuration, but the router leaves it **out** of the routing table. That is why checking both commands exposes the fault.

### What you should see

From `show ip route static`, leaving out the code legend:

```text
Gateway of last resort is not set
```

No static routes are installed.

From `show running-config | include ip route`:

```text
ip route 192.168.20.0 255.255.255.0 10.12.12.99
```

The route **is** configured, but it points to `10.12.12.99`.

From `show ip interface brief`, showing only the active ports:

```text
Interface    IP-Address    Status  Protocol
Ethernet0/0  10.12.12.1    up      up
Ethernet0/1  192.168.10.1  up      up
Loopback0    1.1.1.1       up      up
```

From `ping 10.12.12.99` (takes about 10 seconds):

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.12.12.99, timeout is 2 seconds:
.....
Success rate is 0 percent (0/5)
```

From `ping 10.12.12.2`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.12.12.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

Nothing answers at `10.12.12.99` (`0/5`), while R2 answers at `10.12.12.2` (`5/5`).

### Why this matters

Because `10.12.12.99` is unreachable, R1 ignores the configured static route—so traffic dies at R1 with `!H`.

## Replace the route

Remove the wrong static route on R1, add the right one pointing to `10.12.12.2`, and check `show ip route static` again.

On R1:

```
configure terminal
no ip route 192.168.20.0 255.255.255.0 10.12.12.99
ip route 192.168.20.0 255.255.255.0 10.12.12.2
end
show ip route static
```

### How it works

(`no`, configuration levels, and `end` are explained in “I can’t reach the shared folder on the other side”, and `ip route` in “We can’t reach the other office”.)

- A router allows more than one static route for the same destination, so typing the right route does not replace the wrong one.
- Put `no` in front of the exact wrong line (`no ip route 192.168.20.0 255.255.255.0 10.12.12.99`) to remove it first, then add the route via `10.12.12.2`.

### What you should see

From `show ip route static`, leaving out the code legend:

```text
Gateway of last resort is not set

S     192.168.20.0/24 [1/0] via 10.12.12.2
```

Because R1 can reach `10.12.12.2` across `Ethernet0/0`, the static route is now active in the table.

### Why this matters

Removing the broken route leaves only the working next hop in R1’s configuration and installs the route right away.

## Prove that it's fixed

Repeat the `ping` and `traceroute` from PC1 to PC2.

On PC1:

```
ping -c 4 192.168.20.100
traceroute -n -w 2 -q 1 -m 4 192.168.20.100
```

### What you should see

From `ping -c 4 192.168.20.100`:

```text
PING 192.168.20.100 (192.168.20.100): 56 data bytes
64 bytes from 192.168.20.100: seq=0 ttl=62 time=2.311 ms
64 bytes from 192.168.20.100: seq=1 ttl=62 time=2.438 ms
64 bytes from 192.168.20.100: seq=2 ttl=62 time=2.751 ms
64 bytes from 192.168.20.100: seq=3 ttl=62 time=2.466 ms

--- 192.168.20.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.311/2.491/2.751 ms
```

All four replies come back with `0% packet loss` and `ttl=62` (crossing R1 and R2).

From `traceroute`:

```text
traceroute to 192.168.20.100 (192.168.20.100), 4 hops max, 46 byte packets
 1  192.168.10.1  1.171 ms
 2  10.12.12.2  1.774 ms
 3  192.168.20.100  2.020 ms
```

The `!H` is gone. Packets go from PC1 to R1 (`192.168.10.1`), across to R2 (`10.12.12.2`), and on to PC2 (`192.168.20.100`).

### Why this matters

A passing ping and a clean three-hop `traceroute` prove the corrected next hop restored end-to-end reachability between the two offices.
