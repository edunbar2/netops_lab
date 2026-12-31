# “I plugged in, but I never get an address”

## See the problem for yourself

Ask PC1 to request an IP address by DHCP on `eth0`. Because no reply arrives, this command takes about `16` seconds to give up.

On PC1:

```
udhcpc -i eth0 -n -q
```

### What you should see

```text
udhcpc: started, v1.37.0
udhcpc: broadcasting discover
udhcpc: broadcasting discover
udhcpc: broadcasting discover
udhcpc: broadcasting discover
udhcpc: broadcasting discover
udhcpc failed to get a DHCP lease
udhcpc: no lease, failing
```

(`udhcpc` is explained in “My PC got an address that belongs to IT”.) PC1 sends five discover broadcasts and receives no lease.

### Why this matters

You now have a failing test to repeat after your fix.

## Check the snooping settings

Inspect SW1’s DHCP snooping settings and check the configuration of `Gi0/0` (the port connected to R1, the DHCP server).

On SW1:

```
show ip dhcp snooping
show running-config interface Gi0/0
```

### How it works

(`show running-config interface` is explained in “Since I moved desks, nothing works”.)

- **DHCP snooping** is a switch security feature that stops fake (rogue) DHCP servers from handing out bad addresses.
- Every switch port starts **untrusted**. An untrusted port drops DHCP server replies (`DHCPOFFER` and `DHCPACK`).
- Only a **trusted** port—the port facing the real DHCP server—is allowed to pass those replies.
- `show ip dhcp snooping` shows whether snooping is on, which VLANs it protects, and which ports are trusted or rate-limited.

### What you should see

From `show ip dhcp snooping`, keeping the key lines (leaving out the `option 82` / `hwaddr` / `giaddr` lines and a boot signature notice):

```text
Switch DHCP snooping is enabled
Switch DHCP gleaning is disabled
DHCP snooping is configured on following VLANs:
10
DHCP snooping is operational on following VLANs:
10
Interface   Trusted  Allow option  Rate limit (pps)
```

(The dashed line under the header is left out above.) DHCP snooping is enabled and active on VLAN `10`, and the table of trusted ports is completely empty.

From `show running-config interface Gi0/0`:

```text
interface GigabitEthernet0/0
 description to R1
 switchport access vlan 10
 switchport mode access
 negotiation auto
end
```

`Gi0/0` (to R1) has no `ip dhcp snooping trust` line.

### Why this matters

Because `Gi0/0` is untrusted, SW1 drops every DHCP reply sent by R1 before it can reach PC1 or PC2.

## Trust the port to the server

Mark only `Gi0/0` (the uplink to R1) as trusted for DHCP snooping. Do not trust user ports facing PCs. After `end`, wait about `10` seconds.

On SW1:

```
configure terminal
interface Gi0/0
ip dhcp snooping trust
end
<!-- wait 10 -->
```

### How it works

(Configuration levels, `interface`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `ip dhcp snooping trust` allows DHCP server replies to enter `Gi0/0` while keeping every PC port untrusted.

### What you should see

```text
SW1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW1(config)#interface Gi0/0
SW1(config-if)#ip dhcp snooping trust
SW1(config-if)#end
```

The `%SYS-5-CONFIG_I` message appears afterward, only noting that the configuration changed.

### Why this matters

Trusting only the port toward R1 lets real DHCP replies through while keeping DHCP snooping active to block fake servers on user ports.

## Prove that it's fixed

Have both PC1 and PC2 request DHCP leases again, then check SW1’s DHCP snooping binding table.

On PC1:

```
udhcpc -i eth0 -n -q
```

On PC2:

```
udhcpc -i eth0 -n -q
```

On SW1:

```
show ip dhcp snooping binding
```

### How it works

- `show ip dhcp snooping binding` displays the **binding table** SW1 builds as it watches real DHCP leases pass through. Each row records the device’s MAC address, assigned IP address, remaining lease time in seconds, type (`dhcp-snooping`), VLAN, and switch port.

### What you should see

From PC1:

```text
udhcpc: started, v1.37.0
udhcpc: broadcasting discover
udhcpc: broadcasting select for 192.168.10.21, server 192.168.10.1
udhcpc: lease of 192.168.10.21 obtained from 192.168.10.1, lease time 86400
```

From PC2:

```text
udhcpc: started, v1.37.0
udhcpc: broadcasting discover
udhcpc: broadcasting select for 192.168.10.22, server 192.168.10.1
udhcpc: lease of 192.168.10.22 obtained from 192.168.10.1, lease time 86400
```

From SW1’s `show ip dhcp snooping binding`, leaving out `Lease(sec)` (`86399` and `86395`) and `Type` (`dhcp-snooping`):

```text
MacAddress         IpAddress      VLAN  Interface
02:42:A1:4F:CC:00  192.168.10.22  10    GigabitEthernet0/2
02:42:32:0B:DF:00  192.168.10.21  10    GigabitEthernet0/1
Total number of bindings: 2
```

Both PCs obtained leases from `192.168.10.1` (`192.168.10.21` and `192.168.10.22`), and SW1 recorded both bindings (`Total number of bindings: 2`).

### Why this matters

DHCP snooping is still protecting VLAN `10`, only `Gi0/0` is trusted, and the binding table proves SW1 is tracking both real clients.
