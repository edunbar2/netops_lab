# “Nobody can get online since the router was replaced”

## See the problem for yourself

Test whether USER can reach the outside test server (`198.51.100.100`), its local gateway (`192.168.50.1`), and EDGE’s loopback address (`5.5.5.5`). Each failing ping takes about 13 seconds, so wait for the prompt to return.

On USER:

```
ping -c 4 198.51.100.100
ping -c 4 192.168.50.1
ping -c 4 5.5.5.5
```

### What you should see

From `ping -c 4 198.51.100.100`:

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

From `ping -c 4 192.168.50.1`:

```text
PING 192.168.50.1 (192.168.50.1): 56 data bytes

--- 192.168.50.1 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

From `ping -c 4 5.5.5.5`:

```text
64 bytes from 5.5.5.5: seq=0 ttl=255 time=1.278 ms
64 bytes from 5.5.5.5: seq=1 ttl=255 time=1.355 ms
64 bytes from 5.5.5.5: seq=2 ttl=255 time=1.291 ms
64 bytes from 5.5.5.5: seq=3 ttl=255 time=1.455 ms

--- 5.5.5.5 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.278/1.344/1.455 ms
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) Neither `198.51.100.100` nor `192.168.50.1` replies, yet `5.5.5.5` (on EDGE) replies every time with `ttl=255`.

### Why this matters

Because USER still reaches `5.5.5.5` in one hop, the cable and link to EDGE are working. Something on EDGE is interfering with traffic for other networks.

## Check the edge router's own path

Ping `198.51.100.100` directly from EDGE to see whether EDGE itself can reach the outside network.

On EDGE:

```
ping 198.51.100.100
```

### What you should see

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 198.51.100.100, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

(`ping` on a router is explained in “I can’t reach the shared folder on the other side”.) All five replies come back.

### Why this matters

EDGE can reach `198.51.100.100`, and USER can reach EDGE’s loopback. That points straight to how EDGE translates USER’s private address for the outside network.

## Look at the NAT setup

Check EDGE’s NAT summary and inspect the NAT role on `Ethernet0/0` and `Ethernet0/1`.

On EDGE:

```
show ip nat statistics
show running-config interface Ethernet0/0
show running-config interface Ethernet0/1
```

### How it works

**NAT** (Network Address Translation) rewrites private internal addresses into a public address as traffic leaves the network, and changes replies back. (The lesson “Sharing one public address” explains NAT in full.)

- `show ip nat statistics` lists which interfaces are marked **outside** and **inside**, counts active translations and hits, and shows the NAT mapping rules.
- `ip nat inside` marks an interface facing the private LAN.
- `ip nat outside` marks an interface facing the ISP or internet.
- (`show running-config interface` is explained in “Since I moved desks, nothing works”.)

### What you should see

From `show ip nat statistics`, keeping only the key lines:

```text
Total active translations: 2 (0 static, 2 dynamic; 2 extended)
Outside interfaces:
  Ethernet0/0
Inside interfaces:
  Ethernet0/1
Dynamic mappings:
-- Inside Source
[Id: 1] access-list NAT_INSIDE interface Ethernet0/1 refcount 2
```

From `show running-config interface Ethernet0/0`, leaving out the header lines, `!`, and `end`:

```text
interface Ethernet0/0
 description inside LAN
 ip address 192.168.50.1 255.255.255.0
 ip nat outside
```

From `show running-config interface Ethernet0/1`, leaving out the header lines, `!`, and `end`:

```text
interface Ethernet0/1
 description outside ISP
 ip address 203.0.113.2 255.255.255.252
 ip nat inside
```

The descriptions and addresses show `Ethernet0/0` is the inside LAN (`192.168.50.1`) and `Ethernet0/1` is the outside ISP link (`203.0.113.2`), yet their NAT roles are swapped.

### Why this matters

NAT only translates packets crossing between inside and outside. With the two roles reversed, EDGE translates the wrong direction and breaks USER’s access.

## Swap the NAT roles back

Remove the wrong NAT role on each interface and apply the right one.

On EDGE:

```
configure terminal
interface Ethernet0/0
no ip nat outside
ip nat inside
exit
interface Ethernet0/1
no ip nat inside
ip nat outside
end
<!-- wait 30 -->
```

### How it works

(`no` in front of a command, `interface`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `exit` steps back up one configuration level, from `Ethernet0/0` to `EDGE(config)#`, so you can move into `Ethernet0/1`.

### What you should see

The prompt returns to `EDGE#`:

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#interface Ethernet0/0
EDGE(config-if)#no ip nat outside
EDGE(config-if)#ip nat inside
EDGE(config-if)#exit
EDGE(config)#interface Ethernet0/1
EDGE(config-if)#no ip nat inside
EDGE(config-if)#ip nat outside
EDGE(config-if)#end
```

Wait about 30 seconds before testing in the next step so the change settles (the `%SYS-5-CONFIG_I` message may appear).

### Why this matters

`Ethernet0/0` now faces the inside network and `Ethernet0/1` faces the ISP, matching the real topology and the NAT rule on `Ethernet0/1`.

## Prove that it's fixed

Repeat the ping from USER to `198.51.100.100`, then inspect EDGE’s translation table and NAT statistics.

On USER:

```
ping -c 4 198.51.100.100
```

On EDGE:

```
show ip nat translations
show ip nat statistics
```

### How it works

- `show ip nat translations` prints the active translation table—one row per translated conversation.
  - `Pro` is the protocol (`icmp`, `udp`, or `tcp`).
  - `Inside local` is the host’s real private address on the LAN.
  - `Inside global` is the public address the router translates it to on the outside.

### What you should see

From USER:

```text
64 bytes from 198.51.100.100: seq=0 ttl=62 time=2.182 ms
64 bytes from 198.51.100.100: seq=1 ttl=62 time=2.016 ms
64 bytes from 198.51.100.100: seq=2 ttl=62 time=2.222 ms
64 bytes from 198.51.100.100: seq=3 ttl=62 time=2.225 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.016/2.161/2.225 ms
```

All four replies return with `0% packet loss` and `ttl=62` (two routers crossed).

From `show ip nat translations`, leaving out the `Outside local` and `Outside global` columns and a background `udp` line:

```text
Pro  Inside global     Inside local
icmp 203.0.113.2:1025  192.168.50.100:310
```

USER (`192.168.50.100`) was translated to EDGE’s outside address (`203.0.113.2`). The omitted `Outside` columns show `198.51.100.100` (with `:310` and `:1025`).

From `show ip nat statistics`, keeping the key lines:

```text
Outside interfaces:
  Ethernet0/1
Inside interfaces:
  Ethernet0/0
Hits: 23  Misses: 0
```

`Ethernet0/1` is now under `Outside interfaces`, and `Ethernet0/0` is under `Inside interfaces`.

### Why this matters

A passing ping from USER proves traffic crosses the network end to end, and the translation table proves EDGE is rewriting USER’s private address to `203.0.113.2` as intended.
