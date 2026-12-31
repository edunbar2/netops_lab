# “My PC can’t open anything on the other PC”

## See the problem for yourself

Before you change anything, make the failure happen yourself. Ask PC1 to ping PC2 (`192.168.20.100`). Allow about 13 seconds for a ping with no replies to finish, and wait until the prompt comes back.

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

(`ping` and `-c` are explained in “I can print, but no websites open”.) Four messages went out and none came back (`100% packet loss`).

### Why this matters

You now have a failing test to repeat after your fix.

## Check how far each PC gets

Test each PC’s own local router: PC1 to R1 (`192.168.10.1`), and PC2 to R2 (`192.168.20.1`).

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
64 bytes from 192.168.10.1: seq=0 ttl=255 time=1.607 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=1.789 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=1.676 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=1.621 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.607/1.673/1.789 ms
```

From PC2:

```text
64 bytes from 192.168.20.1: seq=0 ttl=255 time=1.640 ms
64 bytes from 192.168.20.1: seq=1 ttl=255 time=1.682 ms
64 bytes from 192.168.20.1: seq=2 ttl=255 time=1.583 ms
64 bytes from 192.168.20.1: seq=3 ttl=255 time=1.804 ms

--- 192.168.20.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.583/1.677/1.804 ms
```

Both PCs get `4 packets transmitted, 4 packets received, 0% packet loss` with `ttl=255`.

### Why this matters

Each PC can reach its own router, so the cables and router links work. The problem is in how traffic travels between the two networks.

## Compare the settings

Read the IPv4 address and mask on both PCs, check PC2’s routing table, and ask R2 for the mask on each of its interfaces.

On PC1:

```
ip addr show eth0
```

On PC2:

```
ip addr show eth0
ip route
```

On R2:

```
show ip interface | include Internet address
```

### How it works

(`ip addr show eth0` and `ip route` are explained in “I can print, but no websites open”.)

- A **subnet mask** splits an address into its network part and its host part, as explained in “What an IP address does”. A device talks directly to addresses inside its own network and sends everything else to its default gateway.
  - `/24` (`255.255.255.0`) locks the first **three** numbers. For `192.168.20.100/24`, the local network is `192.168.20.0` through `192.168.20.255`.
  - `/16` (`255.255.0.0`) locks only the first **two** numbers. For `192.168.20.100/16`, the local network looks like `192.168.0.0` through `192.168.255.255`, which swallows PC1’s `192.168.10.100`.
- `show ip interface | include Internet address` lists the IPv4 addresses and slash masks printed for R2’s addressed interfaces; this filter does not print interface names.
  - `|` (the pipe) sends a command’s output into a filter.
  - `include Internet address` keeps only lines containing `Internet address`.

### What you should see

From PC1’s `ip addr show eth0`, showing only the `inet` line:

```text
    inet 192.168.10.100/24 scope global eth0
```

From PC2’s `ip addr show eth0`, showing only the `inet` line:

```text
    inet 192.168.20.100/16 scope global eth0
```

From PC2’s `ip route`:

```text
default via 192.168.20.1 dev eth0
192.168.0.0/16 dev eth0 scope link  src 192.168.20.100
```

From R2:

```text
  Internet address is 10.12.12.2/30
  Internet address is 192.168.20.1/24
  Internet address is 2.2.2.2/32
```

- R2 uses `/24` on `192.168.20.1/24`, and PC1 uses `/24` on `192.168.10.100/24`.
- PC2 has `/16` instead of `/24`, so its routing table lists `192.168.0.0/16` as local on `eth0`.

### Why this matters

Because of `/16`, PC2 thinks `192.168.10.100` sits on its own local network. When PC1’s ping arrives, PC2 tries to answer straight out of `eth0` instead of sending the reply to R2 (`192.168.20.1`), so the reply never gets back.

## Give PC2 the right mask

Remove PC2’s `/16` address, add the same address with `/24`, put the default route back, and check `ip route`.

On PC2:

```
ip addr del 192.168.20.100/16 dev eth0
ip addr add 192.168.20.100/24 dev eth0
ip route add default via 192.168.20.1
ip route
```

### How it works

- `ip addr del 192.168.20.100/16 dev eth0` removes the wrong address and mask from `eth0`.
- `ip addr add 192.168.20.100/24 dev eth0` adds the same IP address with the right `/24` mask.
- Removing the address also removes PC2’s default route, so `ip route add default via 192.168.20.1` adds the default gateway back.

### What you should see

The first three commands print nothing when they succeed. `ip route` shows:

```text
default via 192.168.20.1 dev eth0
192.168.20.0/24 dev eth0 scope link  src 192.168.20.100
```

PC2 now treats `192.168.20.0/24` as its local network, matching R2, and has its default route back via `192.168.20.1`.

### Why this matters

With `/24`, PC2 knows `192.168.10.100` is on another network and hands replies to R2 instead of looking for PC1 locally.

## Prove that it's fixed

Repeat the ping from PC1 to PC2, and ping PC1 from PC2 to verify both directions.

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
PING 192.168.20.100 (192.168.20.100): 56 data bytes
64 bytes from 192.168.20.100: seq=0 ttl=62 time=3.892 ms
64 bytes from 192.168.20.100: seq=1 ttl=62 time=3.120 ms
64 bytes from 192.168.20.100: seq=2 ttl=62 time=2.920 ms
64 bytes from 192.168.20.100: seq=3 ttl=62 time=3.047 ms

--- 192.168.20.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.920/3.244/3.892 ms
```

From PC2:

```text
PING 192.168.10.100 (192.168.10.100): 56 data bytes
64 bytes from 192.168.10.100: seq=0 ttl=62 time=2.853 ms
64 bytes from 192.168.10.100: seq=1 ttl=62 time=3.048 ms
64 bytes from 192.168.10.100: seq=2 ttl=62 time=2.872 ms
64 bytes from 192.168.10.100: seq=3 ttl=62 time=3.018 ms

--- 192.168.10.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.853/2.947/3.048 ms
```

Both pings show `4 packets transmitted, 4 packets received, 0% packet loss` and `ttl=62` (two routers crossed). Round-trip times can vary.

### Why this matters

Changing only PC2’s mask and restoring its default route made traffic flow both ways between PC1 and PC2.
