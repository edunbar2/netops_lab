# “My PC never gets an address on this floor”

## See the problem for yourself

First confirm `DIST1` can reach the DHCP server (`CORE1`, `10.255.1.1`), then ask `PC1` to request a DHCP lease and check its IPv4 address.

On DIST1:

```
ping 10.255.1.1
```

On PC1:

```
udhcpc -i eth0 -n -q; ip -4 addr show eth0
```

### How it works

(`ping` is explained in “I can print, but no websites open”, `udhcpc` in “My PC got an address that belongs to IT”, and `ip addr show` in “I can print, but no websites open”.)

- Putting `;` between two Linux commands runs the second command right after the first finishes, even if the first fails.
- `-4` limits `ip addr show eth0` to IPv4 lines, so nothing is printed when `eth0` has no IPv4 address.

### What you should see

From `DIST1`:

```text
.!!!!
Success rate is 80 percent (4/5), round-trip min/avg/max = 1/1/2 ms
```

The first `.` timed out while devices learned each other’s hardware addresses (see “My PC can’t reach its gateway at all”), and the next four replies succeeded. `DIST1` can reach `10.255.1.1`.

From `PC1` (takes about 16 seconds while retrying):

```text
udhcpc: started, v1.38.0
udhcpc: broadcasting discover
udhcpc: broadcasting discover
udhcpc: broadcasting discover
udhcpc: broadcasting discover
udhcpc: broadcasting discover
udhcpc failed to get a DHCP lease
udhcpc: no lease, failing
```

No `inet` line appears afterward because `PC1` received no IPv4 address.

### Why this matters

`DIST1` reaches `CORE1` just fine, so routing between them is not the problem. `PC1`’s broadcast requests simply never make it to the DHCP server.

## Find where the helper address should be

Inspect the configuration of `Vlan10`, the gateway interface for VLAN 10 on `DIST1`.

On DIST1:

```
show running-config interface Vlan10
```

### What you should see

Header lines omitted:

```text
interface Vlan10
 ip address 10.10.10.2 255.255.255.0
 standby 10 ip 10.10.10.1
 standby 10 priority 110
 standby 10 preempt
 ip ospf 10 area 0
end
```

There is no `ip helper-address` line under `interface Vlan10`.

### Why this matters

Routers do not forward broadcasts between subnets by default. Without a helper address on `Vlan10`, `PC1`’s DHCP discover broadcasts stop at `DIST1`.

## Forward VLAN 10’s DHCP requests to the server

Configure `DIST1`’s `Vlan10` interface to relay DHCP requests to `CORE1` (`10.255.1.1`), then wait about 60 seconds before testing.

On DIST1:

```
configure terminal
interface Vlan10
ip helper-address 10.255.1.1
end
<!-- wait 60 -->
```

### How it works

- `ip helper-address <server-ip>` turns the interface into a DHCP relay. When a device on VLAN 10 broadcasts a DHCP request, `DIST1` forwards it as a unicast packet to `10.255.1.1` (`CORE1`).

### What you should see

The prompt returns to `DIST1#`, and a `%SYS-5-CONFIG_I` message appears (your timestamp will differ). Wait about 60 seconds before testing.

### Why this matters

Adding the relay on `Vlan10` lets VLAN 10 use the central DHCP server on `CORE1` without changing the pool or VLAN addressing.

## Prove that it’s fixed

Check `Vlan10` on `DIST1`, request a lease on `PC1` again, and confirm the lease appears on `CORE1`.

On DIST1:

```
show running-config interface Vlan10
```

On PC1:

```
udhcpc -i eth0 -n -q; ip -4 addr show eth0
```

On CORE1:

```
show ip dhcp binding
```

### What you should see

From `DIST1` (header lines omitted):

```text
interface Vlan10
 ip address 10.10.10.2 255.255.255.0
 ip helper-address 10.255.1.1
 standby 10 ip 10.10.10.1
 standby 10 priority 110
 standby 10 preempt
 ip ospf 10 area 0
end
```

From `PC1`:

```text
udhcpc: started, v1.38.0
udhcpc: broadcasting discover
udhcpc: broadcasting discover
udhcpc: broadcasting select for 10.10.10.21, server 10.0.0.5
udhcpc: lease of 10.10.10.21 obtained from 10.0.0.5, lease time 86400
5088: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UNKNOWN qlen 1000
    inet 10.10.10.21/24 scope global eth0
       valid_lft forever preferred_lft forever
```

(`10.0.0.5` is `CORE1`’s `Ethernet0/1` address facing `DIST1`, so `CORE1` replies from that address even though the relay targets `10.255.1.1`.)

From `CORE1` (the intro line `Bindings from all pools not associated with VRF:` is omitted):

```text
IP address      Client-ID/ 		Lease expiration 	Type       State      Interface
		Hardware address/
		User name
10.10.10.21     0102.421d.7c73.00       Jan 01 2027 08:37 PM    Automatic  Active     Ethernet0/1
```

(`show ip dhcp binding` is explained in “My PC got an address that belongs to IT”.) Your interface index (`5088`), client ID, and expiration time will differ.

### Why this matters

Both `PC1` and `CORE1` agree on the new `10.10.10.21/24` lease, proving DHCP requests now reach `CORE1` across the routed link and replies return to VLAN 10.
