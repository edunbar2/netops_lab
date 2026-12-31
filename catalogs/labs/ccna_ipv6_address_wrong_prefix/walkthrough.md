# “Some sites work, but the new IPv6 app won’t open”

## See the problem for yourself

Before you change anything, make the failure happen yourself. Ask `USER_PC` to ping its IPv6 default gateway (`2001:db8:60:20::1`). A ping with no replies takes about 13 seconds, so wait until the prompt comes back.

On USER_PC:

```
ping -c 4 2001:db8:60:20::1
```

### How it works

(`ping` and `-c 4` are explained in “I can print, but no websites open”.)

- On Linux, the same `ping` tool accepts an IPv6 address such as `2001:db8:60:20::1`.

### What you should see

```text
PING 2001:db8:60:20::1 (2001:db8:60:20::1): 56 data bytes

--- 2001:db8:60:20::1 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

Four messages went out and none came back (`100% packet loss`).

### Why this matters

You now have a failing test to run again after your fix.

## Check the link without IPv6

Ping R2’s IPv4 address (`10.60.20.1`) across the same link.

On USER_PC:

```
ping -c 4 10.60.20.1
```

### What you should see

```text
64 bytes from 10.60.20.1: seq=0 ttl=255 time=1.726 ms
64 bytes from 10.60.20.1: seq=1 ttl=255 time=1.726 ms
64 bytes from 10.60.20.1: seq=2 ttl=255 time=1.772 ms
64 bytes from 10.60.20.1: seq=3 ttl=255 time=1.796 ms

--- 10.60.20.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.726/1.755/1.796 ms
```

All four replies came back with `0% packet loss` and `ttl=255`. Your reply times will differ here and in the later pings.

### Why this matters

IPv4 works over the exact same wire and ports. That rules out a cable or power problem and narrows the fault down to IPv6 settings.

## Compare the two ends of the link

Check the IPv6 addresses and routes on `USER_PC`, then check R2’s IPv6 ports and the configuration on `Ethernet0/2`.

On USER_PC:

```
ip -6 addr show eth0
ip -6 route
```

On R2:

```
show ipv6 interface brief
show running-config interface Ethernet0/2
```

### How it works

(`ip addr show eth0` and `ip route` are explained in “I can print, but no websites open”; `show` commands and the `#` prompt are explained there too. The lesson “What an IPv6 address does” explains `/64` prefixes, link-local addresses, and global addresses.)

- Adding `-6` tells `ip` to show only IPv6 information: `ip -6 addr show eth0` lists IPv6 addresses on `eth0`, and `ip -6 route` lists the IPv6 routing table.
- `show ipv6 interface brief` lists each port on R2, its status in brackets (like `[up/up]`), and its IPv6 addresses underneath.
- `show running-config interface Ethernet0/2` prints the active settings on just that one port.

### What you should see

From `ip -6 addr show eth0`, showing only the `inet6` lines (the `dynamic` and link-local addresses can differ; the omitted lifetime values also vary):

```text
    inet6 2001:db8:60:20::101/64 scope global
    inet6 2001:db8:60:200:42:bbff:fe1b:9900/64 scope global dynamic flags 100
    inet6 fe80::42:bbff:fe1b:9900/64 scope link
```

- `USER_PC` has `2001:db8:60:20::101/64` (`scope global`—works across networks).
- It also picked up a `dynamic` address starting with `2001:db8:60:200` from the router on the link, plus its automatic `fe80::...` link-local address (`scope link`).

From `ip -6 route`:

```text
2001:db8:60:20::/64 dev eth0  metric 256
2001:db8:60:200::/64 dev eth0  metric 256  expires 0sec
fe80::/64 dev eth0  metric 256
default via 2001:db8:60:20::1 dev eth0  metric 1024
default via fe80::a8bb:ccff:fe00:420 dev eth0  metric 1024  expires 0sec
```

`USER_PC` expects its default gateway at `2001:db8:60:20::1` on prefix `2001:db8:60:20::/64`. (Ignore the `metric` and `expires` numbers here. The route learned from the router and its `fe80::` next hop can vary.)

From R2’s `show ipv6 interface brief`, showing only the ports that are up (the `FE80::` addresses can differ):

```text
Ethernet0/0            [up/up]
    FE80::A8BB:CCFF:FE00:400
    2001:DB8:60:12::2
Ethernet0/1            [up/up]
    FE80::A8BB:CCFF:FE00:410
    2001:DB8:60:24::1
Ethernet0/2            [up/up]
    FE80::A8BB:CCFF:FE00:420
    2001:DB8:60:200::1
Loopback0              [up/up]
    FE80::A8BB:CCFF:FE00:400
    2001:DB8:60:2::2
```

All the other ports are unused and show `[administratively down/down]` with `unassigned`. Look at `Ethernet0/2`: R2 has `2001:DB8:60:200::1`—an extra zero (`200` instead of `20`)! With `/64`, the first four groups must match, so `2001:db8:60:20` and `2001:db8:60:200` are different networks.

From R2’s `show running-config interface Ethernet0/2`:

```text
interface Ethernet0/2
 description Campus users LAN
 ip address 10.60.20.1 255.255.255.0
 ipv6 address 2001:DB8:60:200::1/64
 ipv6 ospf 10 area 0
end
```

Notice `ipv6 ospf 10 area 0` right below the IPv6 address. Remember that line—you will need it in the next step.

### Why this matters

You found the fault: R2’s `Ethernet0/2` has `2001:DB8:60:200::1/64` instead of `2001:db8:60:20::1/64`, so it is in the wrong `/64` prefix.

## Give R2 the right address

Remove the wrong IPv6 address on `Ethernet0/2`, add the right one, and put `ipv6 ospf 10 area 0` back on the port. After `end`, wait about 45 seconds before running the tests in the next step.

On R2:

```
configure terminal
interface Ethernet0/2
no ipv6 address 2001:db8:60:200::1/64
ipv6 address 2001:db8:60:20::1/64
ipv6 ospf 10 area 0
end
<!-- wait 45 -->
```

### How it works

Each configuration command moves you into a deeper level on a Cisco router, shown in the prompt:

- `configure terminal` enters global configuration (`R2(config)#`).
- `interface Ethernet0/2` enters settings for just that port (`R2(config-if)#`).
- `no` in front of a command removes that setting.
- `ipv6 address <address>/<prefix>` sets a global IPv6 address and prefix length. IPv6 letters are not case-sensitive, so `db8` and `DB8` match.
- An interface can hold more than one IPv6 address at a time, so adding the right address does not remove the wrong one. Remove `2001:db8:60:200::1/64` first.
- `ipv6 ospf 10 area 0` enables IPv6 OSPF routing on this port so other routers learn the path to the campus user LAN. **On this router, removing the port’s only IPv6 address also removed `ipv6 ospf 10 area 0`.** You must type it again, or the branch network cannot reply to `USER_PC`.
- `end` returns straight to `R2#`. Changes take effect right away in the running settings; on a real router, save them once tested.

### What you should see

```text
R2#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
R2(config)#interface Ethernet0/2
R2(config-if)#no ipv6 address 2001:db8:60:200::1/64
R2(config-if)#ipv6 address 2001:db8:60:20::1/64
R2(config-if)#ipv6 ospf 10 area 0
R2(config-if)#end
```

A `%SYS-5-CONFIG_I: Configured from console by console` message can appear after the `R2#` prompt, including when you next look at this console. It is a log message, not a prompt you need to answer. Wait about 45 seconds so the routing updates settle before testing.

### Why this matters

Checking `show running-config interface` before changing a port lets you spot extra lines like `ipv6 ospf 10 area 0` that can disappear when you remove an address.

## Prove that it's fixed

Repeat the gateway ping from `USER_PC`, ping `BRANCH_PC` (`2001:db8:60:30::101`) across the network, and confirm R2’s `Ethernet0/2` configuration.

On USER_PC:

```
ping -c 4 2001:db8:60:20::1
ping -c 4 2001:db8:60:30::101
```

On R2:

```
show running-config interface Ethernet0/2
```

### What you should see

From `ping -c 4 2001:db8:60:20::1`:

```text
64 bytes from 2001:db8:60:20::1: seq=0 ttl=64 time=3.966 ms
64 bytes from 2001:db8:60:20::1: seq=1 ttl=64 time=4.503 ms
64 bytes from 2001:db8:60:20::1: seq=2 ttl=64 time=1.505 ms
64 bytes from 2001:db8:60:20::1: seq=3 ttl=64 time=1.552 ms

--- 2001:db8:60:20::1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.505/2.881/4.503 ms
```

From `ping -c 4 2001:db8:60:30::101`:

```text
64 bytes from 2001:db8:60:30::101: seq=0 ttl=61 time=3.874 ms
64 bytes from 2001:db8:60:30::101: seq=1 ttl=61 time=3.985 ms
64 bytes from 2001:db8:60:30::101: seq=2 ttl=61 time=3.751 ms
64 bytes from 2001:db8:60:30::101: seq=3 ttl=61 time=4.048 ms

--- 2001:db8:60:30::101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 3.751/3.914/4.048 ms
```

Both pings show `4 packets transmitted, 4 packets received, 0% packet loss`. On the second ping, `ttl=61` is three lower than `64` because the reply crossed routers between the two networks.

From R2’s `show running-config interface Ethernet0/2`:

```text
interface Ethernet0/2
 description Campus users LAN
 ip address 10.60.20.1 255.255.255.0
 ipv6 address 2001:DB8:60:20::1/64
 ipv6 ospf 10 area 0
end
```

Both `ipv6 address 2001:DB8:60:20::1/64` and `ipv6 ospf 10 area 0` are present.

### Why this matters

Reaching both the local gateway and the remote branch PC—and seeing `ipv6 ospf 10 area 0` still on `Ethernet0/2`—proves both the prefix and routing to the campus LAN work again.
