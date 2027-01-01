# “Nothing works since the security change”

## See the problem for yourself

Ask PC1 to ping its gateway (`192.168.10.1`). A ping with no replies takes about `13` seconds.

On PC1:

```
ping -c 4 192.168.10.1
```

### What you should see

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four messages are lost (`100% packet loss`).

### Why this matters

You now have a failing test to repeat after your fix.

## Look at ARP inspection

Inspect Dynamic ARP Inspection (DAI) on SW1, check the DHCP snooping binding table, and search SW1’s running configuration for both features.

On SW1:

```
show ip arp inspection
show ip dhcp snooping binding
show running-config | include arp inspection|dhcp snooping
```

### How it works

(`show ip dhcp snooping binding` is explained in “I plugged in, but I never get an address”, and `|` meaning “or” inside `| include` in “My PC is plugged in, but nothing loads”.)

- **ARP** (Address Resolution Protocol) is how a device asks its local network “who has IP address `X`?” so it can learn that neighbor’s MAC address before sending traffic.
- **Dynamic ARP Inspection (DAI)** protects a VLAN against fake ARP answers. On untrusted ports, it checks every ARP packet against the DHCP snooping binding table (or an ARP access list) and drops packets that do not match.
- `show ip arp inspection` reports which VLANs have DAI turned on and counts forwarded and dropped ARP packets (`DHCP Drops` counts packets dropped because no binding matched).

### What you should see

From `show ip arp inspection`, keeping the key rows:

```text
 Vlan     Configuration    Operation   ACL Match
 ----     -------------    ---------   ---------
   10     Enabled          Active

 Vlan      Forwarded        Dropped     DHCP Drops
 ----      ---------        -------     ----------
   10              0              9              9
```

(The full output also shows `Source Mac Validation`, `Destination Mac Validation`, `IP Address Validation`, logging columns, and permit/failure counters, all `Disabled` or `0`.) `Forwarded` is `0`, and `Dropped` / `DHCP Drops` are both `9`.

From `show ip dhcp snooping binding`:

```text
Total number of bindings: 0
```

From `show running-config | include arp inspection|dhcp snooping`:

```text
ip arp inspection vlan 10
```

DAI is turned on for VLAN `10`, but DHCP snooping is not configured and the binding table is empty (`0` bindings).

### Why this matters

With no entries in the binding table, DAI drops every ARP packet on VLAN `10`, cutting off PC1, PC2, and R1 from each other. Turning on DHCP snooping alone would not help either, because these PCs have fixed addresses and do not use DHCP.

## Trust the ports with fixed addresses

These PCs have fixed addresses, so this lab trusts `Gi0/0` (R1), `Gi0/1` (PC1), and `Gi0/2` (PC2) for ARP inspection. In real networks, avoid trusting user ports—keep user ports untrusted and let DHCP snooping populate bindings for DHCP clients, or use an ARP access list for fixed addresses.

After `end`, wait about `10` seconds.

On SW1:

```
configure terminal
interface Gi0/0
ip arp inspection trust
interface Gi0/1
ip arp inspection trust
interface Gi0/2
ip arp inspection trust
end
<!-- wait 10 -->
```

### How it works

(Configuration levels, `interface`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `ip arp inspection trust` tells DAI to pass ARP packets arriving on that port without checking the DHCP snooping binding table.

### What you should see

```text
SW1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW1(config)#interface Gi0/0
SW1(config-if)#ip arp inspection trust
SW1(config-if)#interface Gi0/1
SW1(config-if)#ip arp inspection trust
SW1(config-if)#interface Gi0/2
SW1(config-if)#ip arp inspection trust
SW1(config-if)#end
```

A harmless `%PLATFORM-5-SIGNATURE_VERIFIED` boot notice may appear during configuration, and `%SYS-5-CONFIG_I` appears afterward.

### Why this matters

DAI stays enabled for VLAN `10`, while the three ports carrying fixed addresses can now pass ARP packets.

## Prove that it's fixed

From PC1, ping R1 (`192.168.10.1`) and PC2 (`192.168.10.102`), then check `show ip arp inspection` on SW1.

On PC1:

```
ping -c 4 192.168.10.1
ping -c 4 192.168.10.102
```

On SW1:

```
show ip arp inspection
```

### What you should see

From PC1 to `192.168.10.1`:

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes
64 bytes from 192.168.10.1: seq=0 ttl=255 time=44.041 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=14.755 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=13.215 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=15.936 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 13.215/21.986/44.041 ms
```

From PC1 to `192.168.10.102`:

```text
PING 192.168.10.102 (192.168.10.102): 56 data bytes
64 bytes from 192.168.10.102: seq=0 ttl=64 time=38.066 ms
64 bytes from 192.168.10.102: seq=1 ttl=64 time=9.261 ms
64 bytes from 192.168.10.102: seq=2 ttl=64 time=8.175 ms
64 bytes from 192.168.10.102: seq=3 ttl=64 time=5.497 ms

--- 192.168.10.102 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 5.497/15.249/38.066 ms
```

Both pings succeed with `0% packet loss` (`ttl=255` from R1, `ttl=64` from PC2).

From SW1’s `show ip arp inspection`, keeping the key rows:

```text
 Vlan     Configuration    Operation   ACL Match
 ----     -------------    ---------   ---------
   10     Enabled          Active

 Vlan      Forwarded        Dropped     DHCP Drops
 ----      ---------        -------     ----------
   10              4              9              9
```

`Forwarded` rose from `0` to `4`. `Dropped` and `DHCP Drops` stay at the same number they had before your fix, and DAI is still `Enabled` / `Active` on VLAN `10`.

### Why this matters

Passing pings to both R1 and PC2 and the rising `Forwarded` count prove ARP traffic works again while DAI remains active.
