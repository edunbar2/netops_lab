# “I can print, but no websites open”

## See the problem for yourself

Before you change anything, make the failure happen yourself. Ask PC1 to reach PC2 (`192.168.20.100`), which sits on another network. A ping with no replies takes a few seconds to finish, so wait until the prompt comes back.

On PC1:

```
ping -c 4 192.168.20.100
```

### How it works

`ping` sends a tiny “are you there?” message to another device and waits for a reply. These messages belong to a protocol called ICMP. A reply proves that the path works in both directions.

- `ping` is the tool.
- `-c 4` means “count: send four, then stop”. Without `-c`, a Linux ping runs until you press Ctrl+C.
- `192.168.20.100` is the address you are testing (PC2).

The PC console shows `/ #` before each line. That is the prompt, telling you the PC is ready for a command. Do not type it.

### What you should see

```text
PING 192.168.20.100 (192.168.20.100): 56 data bytes

--- 192.168.20.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

Read the last line first. Four messages went out, none came back, and `100% packet loss` means every message was lost.

### Why this matters

You now have a test that fails. After your fix, you will run the same test again to prove it passes. That is how you know you fixed the real problem.

## Find how far you get

PC1 could not reach PC2, so test each local network on its own. Ask PC1 to ping R1 (`192.168.10.1`), and ask PC2 to ping R2 (`192.168.20.1`).

On PC1:

```
ping -c 4 192.168.10.1
```

On PC2:

```
ping -c 4 192.168.20.1
```

### What you should see

From PC1:

```text
64 bytes from 192.168.10.1: seq=0 ttl=255 time=1.575 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=1.651 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=1.562 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=1.535 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.535/1.580/1.651 ms
```

From PC2:

```text
64 bytes from 192.168.20.1: seq=0 ttl=255 time=1.533 ms
64 bytes from 192.168.20.1: seq=1 ttl=255 time=1.676 ms
64 bytes from 192.168.20.1: seq=2 ttl=255 time=1.865 ms
64 bytes from 192.168.20.1: seq=3 ttl=255 time=1.448 ms

--- 192.168.20.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.448/1.630/1.865 ms
```

- Each `64 bytes from ...` line is one reply.
- `seq` numbers the messages, starting at `0`. A missing number means a lost message.
- `time` is how long the trip there and back took, in milliseconds (`ms`). Your numbers will differ.
- `ttl` (time to live) goes down by one at every router a reply passes through. A reply from this router starts at `255` and arrives as `255`, so no other router is in between.
- `0% packet loss` means every message got an answer.
- The `round-trip min/avg/max` line shows the shortest, average, and longest reply times.

### Why this matters

Both PCs can talk to their own local router. That rules out the cables and local addresses, so the problem is in how traffic tries to leave PC1’s network.

## Read the PC's settings

Check PC1’s own address and routing table, then ping the gateway address listed there.

On PC1:

```
ip addr show eth0
ip route
ping -c 4 192.168.10.254
```

### How it works

`ip` is the Linux tool for reading and changing network settings. These first two commands only read them.

- `ip addr show eth0` shows the addresses on `eth0`, PC1’s network port.
- `ip route` shows the routing table: the list PC1 checks to decide where to send each message.
- `ping -c 4 192.168.10.254` tests the gateway address that `ip route` lists, to see if anything answers there.

### What you should see

From `ip addr show eth0` (the interface index, hardware address, IPv6 addresses, and timers can differ in your lab):

```text
2556: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UNKNOWN qlen 1000
    link/ether 02:42:84:4e:89:00 brd ff:ff:ff:ff:ff:ff
    inet 192.168.10.100/24 scope global eth0
       valid_lft forever preferred_lft forever
    inet6 2001:db8:10:0:42:84ff:fe4e:8900/64 scope global dynamic flags 100
       valid_lft 2591950sec preferred_lft 604750sec
    inet6 fe80::42:84ff:fe4e:8900/64 scope link
       valid_lft forever preferred_lft forever
```

- The `inet` line shows PC1’s IPv4 address: `192.168.10.100/24`.
- The `link/ether` line is the port’s hardware (MAC) address.
- The `inet6` lines are IPv6 addresses. You can ignore them in this lab.

From `ip route`:

```text
default via 192.168.10.254 dev eth0
192.168.10.0/24 dev eth0 scope link  src 192.168.10.100
```

- The `default` line is the default route: if no more specific route matches, send traffic to `192.168.10.254` out of `eth0`.
- The second line is for PC1’s own network (`192.168.10.0/24`): send traffic to neighbors straight out of `eth0`, from `192.168.10.100`.

From `ping -c 4 192.168.10.254`:

```text
PING 192.168.10.254 (192.168.10.254): 56 data bytes

--- 192.168.10.254 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

Nothing answers at `192.168.10.254`.

### Why this matters

PC1 sends traffic for other networks to `192.168.10.254`, and nothing answers there. Check R1 next to confirm the real router address before changing PC1.

## Compare with the router

List the interfaces on R1 and see which IPv4 address it really has on PC1’s network.

On R1:

```
show ip interface brief
```

### How it works

On a Cisco router, the prompt tells you which mode you are in.

- `R1#` is the `#` prompt (privileged mode). It lets you check status and move into configuration mode when you need to change a setting. Do not type `R1#`.
- `show` displays information and changes nothing. You can run `show` commands as often as you like.
- `show ip interface brief` prints a short table with one row per port (interface) on the router, its IPv4 address, and its state.

### What you should see

Below are the key lines from the output, leaving out the many unused ports between `Ethernet0/2` and `Loopback0`:

```text
Interface              IP-Address      OK? Method Status                Protocol
Ethernet0/0            10.12.12.1      YES manual up                    up
Ethernet0/1            192.168.10.1    YES manual up                    up
Ethernet0/2            unassigned      YES NVRAM  administratively down down
Loopback0              1.1.1.1         YES manual up                    up
```

Focus on these four columns:

- `Interface` is the port’s name on R1.
- `IP-Address` is the IPv4 address set on that port, or `unassigned` if it has none.
- `Status` says whether the port itself is up or turned off.
- `Protocol` says whether the port can carry traffic.

You can ignore `OK?` and `Method` here. The many `unassigned` ports showing `administratively down` and `down` are unused, which is normal here. The lab “I can’t reach the shared folder on the other side” explains those words.

`Ethernet0/1` is `192.168.10.1`, and both `Status` and `Protocol` are `up`.

### Why this matters

You have found the mismatch: PC1’s default route points to `192.168.10.254`, while R1’s real address on that network is `192.168.10.1`.

## Set the right gateway

Point PC1’s default route at R1’s real address, then check the routing table again.

On PC1:

```
ip route replace default via 192.168.10.1
ip route
```

### How it works

- `ip route replace` updates an existing route (or adds it if it is missing) without leaving a duplicate.
- `default` selects the default route.
- `via 192.168.10.1` sets R1’s address as the new gateway.
- A change made with `ip route` works right away and lasts until the PC restarts.

### What you should see

The first command prints nothing when it succeeds. The second command shows:

```text
default via 192.168.10.1 dev eth0
192.168.10.0/24 dev eth0 scope link  src 192.168.10.100
```

The `default` line now says `via 192.168.10.1`. The line for `192.168.10.0/24` has not changed.

### Why this matters

Replacing only the default route is the smallest change that fixes the problem. Running `ip route` right after confirms the setting before you re-test.

## Prove that it's fixed

Run the same test you started with from PC1, and also ping PC1 from PC2 to verify both directions.

On PC1:

```
ping -c 4 192.168.20.100
```

On PC2:

```
ping -c 4 192.168.10.100
```

### What you should see

From PC1:

```text
64 bytes from 192.168.20.100: seq=0 ttl=62 time=2.878 ms
64 bytes from 192.168.20.100: seq=1 ttl=62 time=3.065 ms
64 bytes from 192.168.20.100: seq=2 ttl=62 time=3.023 ms
64 bytes from 192.168.20.100: seq=3 ttl=62 time=3.066 ms

--- 192.168.20.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.878/3.008/3.066 ms
```

From PC2:

```text
64 bytes from 192.168.10.100: seq=0 ttl=62 time=2.728 ms
64 bytes from 192.168.10.100: seq=1 ttl=62 time=3.041 ms
64 bytes from 192.168.10.100: seq=2 ttl=62 time=2.818 ms
64 bytes from 192.168.10.100: seq=3 ttl=62 time=3.244 ms

--- 192.168.10.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.728/2.957/3.244 ms
```

Both pings show `4 packets transmitted, 4 packets received, 0% packet loss`.

Notice `ttl=62` instead of `ttl=255`. A reply from the other PC starts with a TTL of `64`, and each of the two routers between PC1 and PC2 took one off, leaving `62`.

### Why this matters

Checking `ip route` only shows what you typed. A passing ping from both PCs proves traffic can leave PC1’s network, cross both routers, and come back.
