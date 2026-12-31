# “I have an IP address, but no internet”

## See the problem for yourself

Ask USER to ping the outside server (`198.51.100.100`). A ping with no replies takes about 13 seconds, so wait until the prompt returns.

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

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four messages are lost (`100% packet loss`).

### Why this matters

You now have a failing test to repeat after your fix.

## Check what DHCP told USER

Read USER’s routing table, then test whether USER can still reach EDGE (`192.168.50.1`).

On USER:

```
ip route
ping -c 4 192.168.50.1
```

### What you should see

From `ip route`:

```text
default via 192.168.50.254 dev eth0  metric 570
192.168.50.0/24 dev eth0 scope link  src 192.168.50.21
```

(`ip route` is explained in “I can print, but no websites open”.) USER has a valid address (`192.168.50.21`), but its default route points to `192.168.50.254`.

From `ping -c 4 192.168.50.1`:

```text
PING 192.168.50.1 (192.168.50.1): 56 data bytes
64 bytes from 192.168.50.1: seq=0 ttl=255 time=2.111 ms
64 bytes from 192.168.50.1: seq=1 ttl=255 time=1.037 ms
64 bytes from 192.168.50.1: seq=2 ttl=255 time=1.187 ms
64 bytes from 192.168.50.1: seq=3 ttl=255 time=1.124 ms

--- 192.168.50.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.037/1.364/2.111 ms
```

All four replies from `192.168.50.1` come back (`0% packet loss`).

### Why this matters

USER reaches EDGE fine on its local network, yet its default gateway points to `.254`. Because USER gets its settings by DHCP, check the DHCP pool on EDGE instead of fixing just one PC.

## Read the pool on EDGE

Inspect the DHCP pool configuration and confirm EDGE’s own interface addresses.

On EDGE:

```
show running-config | section ip dhcp pool
show ip interface brief
```

### How it works

(`| section` is explained in “The new branch can’t reach head office”, and `show ip interface brief` in “I can print, but no websites open”.)

- A **DHCP pool** block lists the network settings the router gives to every client:
  - `network`: the subnet and mask of addresses the pool covers.
  - `default-router`: the default gateway address handed to clients.
  - `dns-server`: the DNS server address handed to clients.

### What you should see

From `show running-config | section ip dhcp pool`:

```text
ip dhcp pool USERS
 network 192.168.50.0 255.255.255.0
 default-router 192.168.50.254
 dns-server 1.1.1.1
```

From `show ip interface brief`, keeping only the active ports (leaving out `OK?` and `Method`):

```text
Interface    IP-Address    Status  Protocol
Ethernet0/0  192.168.50.1  up      up
Ethernet0/1  203.0.113.2   up      up
Ethernet0/2  192.168.51.1  up      up
Loopback0    5.5.5.5       up      up
```

EDGE’s LAN interface (`Ethernet0/0`) is `192.168.50.1`, not `192.168.50.254`.

### Why this matters

Every client using pool `USERS` receives the wrong default gateway (`192.168.50.254`), trapping them on the local subnet.

## Give the pool the right router

Update `default-router` inside pool `USERS` to `192.168.50.1`, then have USER request a fresh lease. Wait about 10 seconds afterward.

On EDGE:

```
configure terminal
ip dhcp pool USERS
default-router 192.168.50.1
end
```

On USER:

```
udhcpc -i eth0 -n -q
<!-- wait 10 -->
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”, and `udhcpc` in “My PC got an address that belongs to IT”.)

- `ip dhcp pool USERS` enters pool configuration mode (`EDGE(dhcp-config)#`).
- `default-router 192.168.50.1` replaces the old `192.168.50.254` entry inside that pool.
- Clients keep their old settings until they renew, so running `udhcpc` makes USER pick up the new gateway right away.

### What you should see

From EDGE:

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#ip dhcp pool USERS
EDGE(dhcp-config)#default-router 192.168.50.1
EDGE(dhcp-config)#end
```

From USER:

```text
udhcpc: started, v1.37.0
udhcpc: broadcasting discover
udhcpc: broadcasting select for 192.168.50.21, server 192.168.50.1
udhcpc: lease of 192.168.50.21 obtained from 192.168.50.1, lease time 86400
```

USER keeps `192.168.50.21` and obtains the updated settings from `192.168.50.1`.

### Why this matters

Fixing the pool fixes the gateway for every device that asks DHCP for an address—not just USER.

## Prove that it's fixed

Check USER’s routing table again and repeat the ping to `198.51.100.100`.

On USER:

```
ip route
ping -c 4 198.51.100.100
```

### What you should see

From `ip route`:

```text
default via 192.168.50.1 dev eth0  metric 570
192.168.50.0/24 dev eth0 scope link  src 192.168.50.21
```

The default route now says `default via 192.168.50.1`.

From `ping -c 4 198.51.100.100`:

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes
64 bytes from 198.51.100.100: seq=0 ttl=62 time=3.579 ms
64 bytes from 198.51.100.100: seq=1 ttl=62 time=2.272 ms
64 bytes from 198.51.100.100: seq=2 ttl=62 time=2.179 ms
64 bytes from 198.51.100.100: seq=3 ttl=62 time=2.115 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.115/2.536/3.579 ms
```

All four replies return with `0% packet loss` and `ttl=62` (two routers crossed).

### Why this matters

USER now receives the right default gateway from DHCP and reaches `198.51.100.100` cleanly.
