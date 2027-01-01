# “HQ PCs can’t reach the branch PCs”

## See the problem

Test whether `HQ_PC` can reach `BRANCH_PC` (`10.2.2.101`), and check whether `HQ` sees an OSPF neighbor over the tunnel.

On HQ_PC:

```
ping -c 4 10.2.2.101
```

On HQ:

```
show ip ospf neighbor
```

### What you should see

`HQ_PC` shows (this ping takes about 13 seconds to time out):

```text
4 packets transmitted, 0 packets received, 100% packet loss
```

On `HQ`, `show ip ospf neighbor` prints nothing at all—there is no neighbor over `Tunnel0`.

### Why this matters

You now have both a failing end-to-end ping and a missing OSPF adjacency to verify after the fix.

## Check HQ’s own addresses

List the interfaces on `HQ` so you know its underlay address and the state of `Tunnel0`.

On HQ:

```
show ip interface brief
```

### What you should see

We kept the active interfaces and omitted unused `Ethernet0/2`–`Serial9/3` ports, which are all `unassigned` and `administratively down`.

```text
Interface              IP-Address      OK? Method Status                Protocol
Ethernet0/0            100.64.0.2      YES manual up                    up      
Ethernet0/1            10.1.1.1        YES manual up                    up      
Tunnel0                172.16.0.1      YES manual up                    up      
```

Notice that `Tunnel0` reports `up` and `up` even though no traffic gets through. A GRE tunnel interface can stay `up/up` as long as its source interface is up and the router has a route for the destination—it does not prove the remote router is really there.

### Why this matters

`HQ`'s underlay address is `100.64.0.2`, and you know not to trust `Tunnel0`'s `up/up` status alone.

## Check the tunnel on HQ

Inspect `Tunnel0`'s running configuration on `HQ`.

On HQ:

```
show running-config interface Tunnel0
```

### How it works

(How GRE tunnels pair an underlay and an overlay is explained in the lesson *What a GRE tunnel does*.)

- `tunnel source` names the local interface (or IP) that sends the outer packets.
- `tunnel destination` sets the remote router's underlay IP where those outer packets are sent.

### What you should see

```text
interface Tunnel0
 ip address 172.16.0.1 255.255.255.252
 ip ospf 10 area 0
 tunnel source Ethernet0/0
 tunnel destination 100.64.0.9
end
```

`HQ` sends its tunnel traffic to `100.64.0.9`.

### Why this matters

Next, you need to compare that destination with `BRANCH`'s real underlay address.

## Check the tunnel on BRANCH

Check both `Tunnel0` and the interface addresses on `BRANCH`.

On BRANCH:

```
show running-config interface Tunnel0
show ip interface brief
```

### What you should see

```text
interface Tunnel0
 ip address 172.16.0.2 255.255.255.252
 ip ospf 10 area 0
 tunnel source Ethernet0/0
 tunnel destination 100.64.0.2
end
```

And from `show ip interface brief` (unused `Ethernet0/2`–`Serial9/3` ports omitted):

```text
Interface              IP-Address      OK? Method Status                Protocol
Ethernet0/0            100.64.0.6      YES manual up                    up      
Ethernet0/1            10.2.2.1        YES manual up                    up      
Tunnel0                172.16.0.2      YES manual up                    up      
```

`BRANCH` correctly targets `HQ`'s underlay address (`100.64.0.2`), and `BRANCH`'s own underlay address on `Ethernet0/0` is `100.64.0.6`—not `100.64.0.9`.

### Why this matters

You proved `HQ`'s `tunnel destination` points to the wrong remote address, so outer GRE packets never reach `BRANCH`.

## Point HQ’s tunnel at BRANCH’s address

Update `tunnel destination` on `HQ`'s `Tunnel0` to `100.64.0.6`.

On HQ:

```
configure terminal
interface Tunnel0
tunnel destination 100.64.0.6
end
<!-- wait 60 -->
```

### What you should see

The prompt returns to `HQ#`. Wait about 60 seconds for OSPF to come up over the tunnel.

### Why this matters

Each router's `tunnel destination` now matches the other router's underlay `Ethernet0/0` address.

## Prove that it’s fixed

Repeat both checks from the start.

On HQ_PC:

```
ping -c 4 10.2.2.101
```

On HQ:

```
show ip ospf neighbor
```

### What you should see

`HQ_PC` shows:

```text
64 bytes from 10.2.2.101: seq=0 ttl=62 time=3.749 ms
64 bytes from 10.2.2.101: seq=1 ttl=62 time=3.682 ms
64 bytes from 10.2.2.101: seq=2 ttl=62 time=4.115 ms
64 bytes from 10.2.2.101: seq=3 ttl=62 time=3.791 ms

--- 10.2.2.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
```

These messages appeared by themselves on `HQ`:

```text
*Dec 31 06:34:30.127: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 06:34:34.372: %OSPF-5-ADJCHG: Process 10, Nbr 2.2.2.2 on Tunnel0 from LOADING to FULL, Loading Done
```

And `show ip ospf neighbor` now shows:

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
2.2.2.2           0   FULL/  -        00:00:39    172.16.0.2      Tunnel0
```

`FULL/  -` is normal on a point-to-point tunnel link, because OSPF does not elect a DR or BDR there.

### Why this matters

Both OSPF across `Tunnel0` and end-to-end traffic between `HQ_PC` and `BRANCH_PC` now work.
