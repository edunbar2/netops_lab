# “Users can get to the servers they shouldn’t”

## See the problem for yourself

Ping `SERVER_PC` (`10.20.20.101`) from `USER_PC`. Here, a reply is the fault—users and servers are supposed to be kept apart.

On USER_PC:

```
ping -c 4 10.20.20.101
```

### What you should see

```text
PING 10.20.20.101 (10.20.20.101): 56 data bytes
64 bytes from 10.20.20.101: seq=0 ttl=63 time=1.065 ms
64 bytes from 10.20.20.101: seq=1 ttl=63 time=0.869 ms
64 bytes from 10.20.20.101: seq=2 ttl=63 time=0.994 ms
64 bytes from 10.20.20.101: seq=3 ttl=63 time=0.973 ms

--- 10.20.20.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 0.869/0.975/1.065 ms
```

`USER_PC` reaches `10.20.20.101` with `0% packet loss`, proving the two segments are not separated.

### Why this matters

You have reproduced the unwanted reachability and know what must stop working after the fix.

## Find the VRF of each port

List which VRF each interface on `VRF_RTR` belongs to, then inspect the `SERVERS` routing table.

On VRF_RTR:

```
show ip vrf interfaces
show ip route vrf SERVERS
```

### How it works

(What a VRF is and why moving an interface removes its IP address are explained in the lesson *What a VRF does*.)

- `show ip vrf interfaces` prints one row per VRF-assigned interface with four columns: `Interface` (shortened, such as `Et0/1`), `IP-Address`, `VRF`, and `Protocol` (`up` or `down`). Interfaces still in the global table do not appear.
- `show ip route vrf <name>` shows the routing table for one named VRF instead of the global table.
- A route marked `B` (BGP) that still says `is directly connected` is a route learned from another VRF on this same router through MP-BGP route leaking, pointing straight out the other VRF’s interface (`Ethernet0/2`).

### What you should see

From `show ip vrf interfaces`:

```text
Interface              IP-Address      VRF                              Protocol
Et0/2                  10.30.30.1      SHARED                           up      
Et0/0                  10.10.10.1      USERS                            up      
Et0/1                  10.20.20.1      USERS                            up      
```

From `show ip route vrf SERVERS` (leaving out the `Codes:` legend):

```text
Routing Table: SERVERS
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 2 subnets, 2 masks
B        10.30.30.0/24 is directly connected, 00:01:10, Ethernet0/2
L        10.30.30.1/32 is directly connected, Ethernet0/2
```

- `Et0/1` (`10.20.20.1`, the server LAN port) is in `USERS` alongside `Et0/0` (`10.10.10.1`).
- The `SERVERS` routing table has no `10.20.20.0/24` subnet at all—only the leaked shared subnet `10.30.30.0/24` (`Ethernet0/2`).

### Why this matters

Because `Et0/0` and `Et0/1` sit in the same `USERS` routing table, `VRF_RTR` forwards traffic directly between `USER_PC` and `SERVER_PC`.

## Move the server port into the SERVERS VRF and set its address again

Assign `Ethernet0/1` to the `SERVERS` VRF and re-enter its IPv4 address. Wait about 40 seconds before checking.

On VRF_RTR:

```
configure terminal
interface Ethernet0/1
ip vrf forwarding SERVERS
ip address 10.20.20.1 255.255.255.0
end
<!-- wait 40 -->
```

### How it works

- `ip vrf forwarding <name>` assigns the interface to an IPv4 VRF table (replacing any previous VRF directly). On IOS, moving an interface between VRFs disables IPv4 and clears its address, so you must enter `ip address 10.20.20.1 255.255.255.0` right after.

### What you should see

IOS prints this notice as soon as you enter `ip vrf forwarding SERVERS`:

```text
% Interface Ethernet0/1 IPv4 disabled and address(es) removed due to enabling VRF SERVERS
```

After reapplying the IP address and entering `end`, the prompt returns to `VRF_RTR#`.

### Why this matters

`Ethernet0/1` and its `10.20.20.0/24` subnet now belong to `SERVERS` instead of `USERS`.

## Prove that it's fixed

Check `VRF_RTR`’s VRF interface table, then repeat the ping from `USER_PC` to `SERVER_PC`.

On VRF_RTR:

```
show ip vrf interfaces
```

On USER_PC:

```
ping -c 4 10.20.20.101
```

### What you should see

From `show ip vrf interfaces`:

```text
Interface              IP-Address      VRF                              Protocol
Et0/1                  10.20.20.1      SERVERS                          up      
Et0/2                  10.30.30.1      SHARED                           up      
Et0/0                  10.10.10.1      USERS                            up      
```

From `USER_PC` (this ping takes about 13 seconds to time out):

```text
PING 10.20.20.101 (10.20.20.101): 56 data bytes

--- 10.20.20.101 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

`Et0/1` is now listed in `SERVERS` with `10.20.20.1` and `up`, while `Et0/0` stays in `USERS` and `Et0/2` stays in `SHARED`. `USER_PC` can no longer reach `10.20.20.101`.

### Why this matters

The server port sits in its own VRF table with its address restored, isolating `SERVER_PC` from `USER_PC`.
