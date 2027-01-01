# “Users can’t get to the shared services”

## See the problem for yourself

Ping the shared services host (`10.30.30.101`) from `USER_PC`, then compare the `USERS` and `SERVERS` routing tables on `VRF_RTR`.

On USER_PC:

```
ping -c 4 10.30.30.101
```

On VRF_RTR:

```
show ip route vrf USERS
show ip route vrf SERVERS
```

### What you should see

(`show ip route vrf <name>` and `B ... is directly connected` are explained in “Users can get to the servers they shouldn’t”.)

From `USER_PC` (this ping takes about 13 seconds to time out):

```text
PING 10.30.30.101 (10.30.30.101): 56 data bytes

--- 10.30.30.101 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

From `show ip route vrf USERS` (leaving out the `Codes:` legend):

```text
Routing Table: USERS
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 2 subnets, 2 masks
C        10.10.10.0/24 is directly connected, Ethernet0/0
L        10.10.10.1/32 is directly connected, Ethernet0/0
```

From `show ip route vrf SERVERS` (leaving out the `Codes:` legend):

```text
Routing Table: SERVERS
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 4 subnets, 2 masks
C        10.20.20.0/24 is directly connected, Ethernet0/1
L        10.20.20.1/32 is directly connected, Ethernet0/1
B        10.30.30.0/24 is directly connected, 00:01:22, Ethernet0/2
L        10.30.30.1/32 is directly connected, Ethernet0/2
```

`SERVERS` has a leaked BGP (`B`) route to `10.30.30.0/24`, while `USERS` has only its own connected network (`10.10.10.0/24`).

### Why this matters

`USERS` has no route to `10.30.30.0/24`, so packets from `USER_PC` cannot reach `SHARED_PC`.

## Find the route targets

Inspect the VRF definitions on `VRF_RTR` and compare their `route-target` lines.

On VRF_RTR:

```
show running-config | section ip vrf
```

### How it works

(How route distinguishers and route targets work in MP-BGP route leaking is explained in the lesson *Sharing routes between VRFs*.)

- `show running-config | section ip vrf` prints every configuration block starting with `ip vrf`, including the indented `ip vrf forwarding` lines under interfaces.
- `rd` (route distinguisher) makes each VRF’s prefixes unique inside BGP.
- `route-target export` stamps a VRF’s routes with a tag; `route-target import` pulls in routes carrying a matching tag from other VRFs.

### What you should see

```text
ip vrf SERVERS
 rd 65000:20
 route-target export 65000:20
 route-target import 65000:20
 route-target import 65000:30
ip vrf SHARED
 rd 65000:30
 route-target export 65000:30
 route-target import 65000:30
 route-target import 65000:10
 route-target import 65000:20
ip vrf USERS
 rd 65000:10
 route-target export 65000:10
 route-target import 65000:10
 ip vrf forwarding USERS
 ip vrf forwarding SERVERS
 ip vrf forwarding SHARED
```

(The last three indented `ip vrf forwarding` lines come from the router’s interfaces—you can ignore them here.)

- `SHARED` exports `65000:30` and already imports both `65000:10` (`USERS`) and `65000:20` (`SERVERS`).
- `SERVERS` imports `65000:30`, so it learns `10.30.30.0/24`.
- `USERS` is missing `route-target import 65000:30`, so it never pulls in `SHARED`’s routes.

### Why this matters

The return path from `SHARED` to `USERS` is already configured; only `USERS`’s import of `65000:30` is missing.

## Import the shared route target into USERS

Add `route-target import 65000:30` under `ip vrf USERS`. Wait about 60 seconds for BGP to leak the route into `USERS`.

On VRF_RTR:

```
configure terminal
ip vrf USERS
route-target import 65000:30
end
<!-- wait 60 -->
```

### How it works

- `ip vrf <name>` enters VRF configuration mode (`VRF_RTR(config-vrf)#`).
- `route-target import 65000:30` tells `USERS` to import routes stamped with `SHARED`’s export tag (`65000:30`)—without importing `SERVERS`’s tag (`65000:20`), so users and servers remain isolated.

### What you should see

The prompt moves into `VRF_RTR(config-vrf)#` and back to `VRF_RTR#`.

### Why this matters

`USERS` now imports `SHARED`’s route target, completing two-way route leaking between `USERS` and `SHARED`.

## Prove that it's fixed

Check the `USERS` routing table and VRF config on `VRF_RTR`, then repeat the ping from `USER_PC` to `10.30.30.101`.

On VRF_RTR:

```
show ip route vrf USERS
show running-config | section ip vrf USERS
```

On USER_PC:

```
ping -c 4 10.30.30.101
```

### What you should see

From `show ip route vrf USERS` (leaving out the `Codes:` legend):

```text
Routing Table: USERS
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 4 subnets, 2 masks
C        10.10.10.0/24 is directly connected, Ethernet0/0
L        10.10.10.1/32 is directly connected, Ethernet0/0
B        10.30.30.0/24 is directly connected, 00:00:37, Ethernet0/2
L        10.30.30.1/32 is directly connected, Ethernet0/2
```

From `show running-config | section ip vrf USERS`:

```text
ip vrf USERS
 rd 65000:10
 route-target export 65000:10
 route-target import 65000:10
 route-target import 65000:30
```

From `USER_PC`:

```text
PING 10.30.30.101 (10.30.30.101): 56 data bytes
64 bytes from 10.30.30.101: seq=0 ttl=63 time=1.753 ms
64 bytes from 10.30.30.101: seq=1 ttl=63 time=1.660 ms
64 bytes from 10.30.30.101: seq=2 ttl=63 time=2.177 ms
64 bytes from 10.30.30.101: seq=3 ttl=63 time=3.036 ms

--- 10.30.30.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.660/2.156/3.036 ms
```

`USERS` now has the BGP (`B`) route to `10.30.30.0/24` via `Ethernet0/2` (and still no route to `10.20.20.0/24`), the config includes `route-target import 65000:30`, and `USER_PC` reaches `10.30.30.101` with `0% packet loss`. (The route age and ping times will differ.)

### Why this matters

`USERS` can reach the shared services subnet while staying isolated from `SERVERS`.
