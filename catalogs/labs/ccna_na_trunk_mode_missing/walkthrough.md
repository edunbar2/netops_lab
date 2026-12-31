# “Nobody on this floor can reach other departments”

## See the problem for yourself

USER_PC and MGMT_PC are in different departments and VLANs. Ping MGMT_PC (`192.168.99.100`) from USER_PC. A ping with no replies takes about 13 seconds to finish, so wait until the prompt returns.

On USER_PC:

```
ping -c 4 192.168.99.100
```

### What you should see

```text
PING 192.168.99.100 (192.168.99.100): 56 data bytes

--- 192.168.99.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four messages are lost (`100% packet loss`).

### Why this matters

You now have a test that fails. When the same test works, you’re done.

## Find out how far each PC gets

USER_PC (VLAN `10`) and MGMT_PC (VLAN `99`) each need their gateway on R1 to leave their own VLAN. (VLANs are explained in the lesson “What a VLAN does”.) Ping each PC’s gateway.

On USER_PC:

```
ping -c 4 192.168.10.1
```

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

### What you should see

From USER_PC:

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

From MGMT_PC:

```text
PING 192.168.99.1 (192.168.99.1): 56 data bytes

--- 192.168.99.1 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

`100% packet loss` on both PCs. Neither one reaches its gateway.

### Why this matters

Two PCs rarely fail at the same moment. When several users lose access together, look for something they share—here, SW1, R1, and the cable between them.

## Look at the ports on the switch

List the first four ports on SW1.

On SW1:

```
show interfaces status | include Port|Et0/
```

### How it works

(`show interfaces status | include Port|Et0/` is explained in “My PC is plugged in, but nothing loads”, and trunks and 802.1Q tags in “I can’t reach the management tools”.)

- **Access mode** puts a port in **one** VLAN and sends untagged frames for a single end device, such as a PC.
- **Trunk mode** lets a port carry **multiple** VLANs over one cable using 802.1Q tags, as required for the link to R1.

### What you should see

Leaving out `Type` (`10/100/1000BaseTX`) and extra spaces so it fits:

```text
Port   Name         Status     Vlan  Duplex Speed
Et0/0  trunk to R1  connected  10    full   auto
Et0/1  USER_PC      connected  10    full   auto
Et0/2  MGMT_PC      connected  99    full   auto
Et0/3  unused       disabled   1     full   auto
```

`Et0/1` (`USER_PC`) is in VLAN `10` and `Et0/2` (`MGMT_PC`) is in VLAN `99`. Both are right. `Et0/0` (to R1) says `10` in the `Vlan` column instead of `trunk`.

### Why this matters

`Et0/0` is acting as an access port in VLAN `10` instead of a trunk, so it cannot carry all the VLANs R1 serves.

## Make sure that there is no trunk

Ask SW1 for its list of active trunks.

On SW1:

```
show interfaces trunk
```

### What you should see

(`show interfaces trunk` is explained in “I can’t reach the management tools”.) Nothing is printed—only the `SW1#` prompt returns, because SW1 has no active trunks.

### Why this matters

An empty answer is still an answer. It confirms `Et0/0` is not trunking.

## Check what the router expects

Before changing SW1, check `Ethernet0/0` on R1.

On R1:

```
show ip interface brief | include Interface|Ethernet0/0
```

### What you should see

(`show ip interface brief` is explained in “I can print, but no websites open”, and subinterfaces in “I can’t reach the management tools”.) Leaving out `OK?`, `Method`, and extra spaces so it fits:

```text
Interface         IP-Address    Status  Protocol
Ethernet0/0       unassigned    up      up
Ethernet0/0.10    192.168.10.1  up      up
Ethernet0/0.20    192.168.20.1  up      up
Ethernet0/0.99    192.168.99.1  up      up
```

R1 has subinterfaces `.10`, `.20`, and `.99`, so it expects 802.1Q-tagged traffic for all three VLANs.

### Why this matters

Now both failures make sense. Because `Et0/0` is an access port in VLAN `10`, USER_PC’s traffic reaches R1 untagged (so R1 ignores it), and MGMT_PC’s VLAN `99` traffic never crosses to R1 at all.

## Turn the port into a trunk

Configure `Ethernet0/0` on SW1 as an 802.1Q trunk carrying VLANs `10`, `20`, and `99`.

On SW1:

```
configure terminal
interface Ethernet0/0
switchport trunk encapsulation dot1q
switchport mode trunk
switchport trunk allowed vlan 10,20,99
end
<!-- wait 15 -->
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `switchport trunk encapsulation dot1q` chooses 802.1Q tagging. On this switch, type it before `switchport mode trunk`, or the switch refuses to turn trunking on.
- `switchport mode trunk` switches the port from access mode to trunk mode.
- `switchport trunk allowed vlan 10,20,99` lists the VLANs allowed on the trunk, with commas and no spaces.

### What you should see

```text
SW1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW1(config)#interface Ethernet0/0
SW1(config-if)#switchport trunk encapsulation dot1q
SW1(config-if)#switchport mode trunk
SW1(config-if)#switchport trunk allowed vlan 10,20,99
SW1(config-if)#end
```

Right after `end`, a `%LINEPROTO-5-UPDOWN` message reports `Ethernet0/0` changing to `down` briefly while its mode switches.

### Why this matters

The order counts on this switch: pick the tagging method first, then set trunk mode, and limit the allowed VLANs to `10,20,99`.

## Check the new trunk

Wait about 15 seconds for the port to come back up, then check `show interfaces trunk`.

On SW1:

```
show interfaces trunk
<!-- wait 40 -->
```

### What you should see

During the wait, `%SYS-5-CONFIG_I` and `%LINEPROTO-5-UPDOWN` (changing back to `up`) appear on their own.

Leaving out extra spaces in the first block so it fits:

```text
Port   Mode  Encapsulation  Status    Native vlan
Et0/0  on    802.1q         trunking  1

Port   Vlans allowed on trunk
Et0/0  10,20,99

Port   Vlans allowed and active in management domain
Et0/0  10,20,99

Port   Vlans in spanning tree forwarding state and not pruned
Et0/0  none
```

`Et0/0` is now `trunking` with `802.1q` and VLANs `10,20,99` allowed and active. At 15 seconds, the last block still shows `none` while spanning tree finishes checking the changed port.

### Why this matters

Confirm the trunk configuration before testing the PCs. The `none` line also explains why you wait before running the final ping.

## Prove that it’s fixed

Wait about 40 seconds so spanning tree moves the trunk VLANs into forwarding state, then repeat the ping from USER_PC to MGMT_PC (`192.168.99.100`).

On USER_PC:

```
ping -c 4 192.168.99.100
```

### What you should see

```text
PING 192.168.99.100 (192.168.99.100): 56 data bytes
64 bytes from 192.168.99.100: seq=0 ttl=63 time=5.052 ms
64 bytes from 192.168.99.100: seq=1 ttl=63 time=2.058 ms
64 bytes from 192.168.99.100: seq=2 ttl=63 time=2.575 ms
64 bytes from 192.168.99.100: seq=3 ttl=63 time=1.968 ms

--- 192.168.99.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.968/2.913/5.052 ms
```

All four replies return with `0% packet loss` and `ttl=63`.

### Why this matters

This single ping crosses both VLANs, the new trunk, and R1, proving everything that was broken now works.
