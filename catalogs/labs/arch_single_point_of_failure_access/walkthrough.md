# Will the access layer survive an uplink failure?

## See the problem for yourself

Check how `Gi0/1` (the second uplink on `ACCESS1`) is configured to switch traffic, and list which ports belong to each VLAN. The switch image can take about 10 seconds to reply to each command, so wait for the prompt to return.

On ACCESS1:

```
show interfaces Gi0/1 switchport
show vlan brief
```

### How it works

(`show interfaces ... switchport` is explained in “Please get my desk ready for a phone”, and `show vlan brief` in “Since I moved desks, nothing works”.)

- When a port is in `static access` mode, it carries only the `Access Mode VLAN`—even though `Trunking VLANs Enabled` still prints `ALL`. That line only takes effect if the port becomes a trunk.
- `Administrative Trunking Encapsulation` and `Operational Trunking Encapsulation` show whether the port is using 802.1Q tagging (`dot1q`) or untagged access traffic (`native`), and `Negotiation of Trunking` shows whether trunk negotiation is `On` or `Off`.

### What you should see

From `show interfaces Gi0/1 switchport`, keeping only the key lines:

```text
Name: Gi0/1
Switchport: Enabled
Administrative Mode: static access
Operational Mode: static access
Administrative Trunking Encapsulation: negotiate
Operational Trunking Encapsulation: native
Negotiation of Trunking: Off
Access Mode VLAN: 10 (DATA)
Trunking Native Mode VLAN: 1 (default)
Trunking VLANs Enabled: ALL
```

From `show vlan brief`:

```text
VLAN Name                             Status    Ports
---- -------------------------------- --------- -------------------------------
1    default                          active    Gi1/1, Gi1/2, Gi1/3, Gi2/0, Gi2/1, Gi2/2, Gi2/3, Gi3/0, Gi3/1, Gi3/2, Gi3/3
10   DATA                             active    Gi0/1, Gi1/0
20   VOICE                            active    
30   VIDEO                            active    Gi0/3
99   MGMT                             active    
1002 fddi-default                     act/unsup 
1003 token-ring-default               act/unsup 
1004 fddinet-default                  act/unsup 
1005 trnet-default                    act/unsup 
```

`Gi0/1` is running as a `static access` port in VLAN `10` (`DATA`), right alongside `USER_PC` (`Gi1/0`). It is not a trunk.

### Why this matters

If `Gi0/1` is only an access port for VLAN `10`, it cannot back up the trunk for VLANs `20`, `30`, and `99`—or carry tagged traffic for VLAN `10` to `DIST2`.

## Find the uplink that carries the VLANs

Inspect `Gi0/1`’s running configuration and the spanning tree port list for every VLAN on `ACCESS1`, then confirm `DIST2` itself can reach `WAN1` (`10.100.22.2`). `show spanning-tree` without a VLAN number can take around 45 seconds to finish.

On ACCESS1:

```
show running-config interface Gi0/1
show spanning-tree
```

On DIST2:

```
ping 10.100.22.2
```

### How it works

(`show running-config interface` is explained in “Since I moved desks, nothing works”, `show spanning-tree vlan <vlan>` in “One of our links won’t carry one group’s traffic”, PortFast and `Edge` in “My PC takes ages to get online after I plug in”, and `ping` from a router in “I can’t reach the shared folder on the other side”.)

- `show spanning-tree` without `vlan <vlan>` prints a separate section for every active VLAN, making it easy to compare which uplinks carry each VLAN.

### What you should see

From `show running-config interface Gi0/1`, leaving out the header lines:

```text
interface GigabitEthernet0/1
 description to DIST2
 switchport access vlan 10
 switchport mode access
 negotiation auto
 spanning-tree portfast edge
end
```

`description to DIST2` confirms `Gi0/1` is the uplink to `DIST2`, yet it is configured as an access port in VLAN `10` with `spanning-tree portfast edge`.

From `show spanning-tree`, skipping `VLAN0001` and the `Root ID`/`Bridge ID` lines to compare the four user VLANs:

```text
VLAN0010
Interface           Role Sts Cost      Prio.Nbr Type
------------------- ---- --- --------- -------- --------------------------------
Gi0/0               Desg FWD 4         128.1    P2p 
Gi0/1               Desg FWD 4         128.2    P2p Edge 
Gi0/2               Desg FWD 4         128.3    P2p 
Gi1/0               Desg FWD 4         128.5    P2p Edge 

VLAN0020
Interface           Role Sts Cost      Prio.Nbr Type
------------------- ---- --- --------- -------- --------------------------------
Gi0/0               Desg FWD 4         128.1    P2p 
Gi0/2               Desg FWD 4         128.3    P2p 

VLAN0030
Interface           Role Sts Cost      Prio.Nbr Type
------------------- ---- --- --------- -------- --------------------------------
Gi0/0               Desg FWD 4         128.1    P2p 
Gi0/3               Desg FWD 4         128.4    P2p Edge 

VLAN0099
Interface           Role Sts Cost      Prio.Nbr Type
------------------- ---- --- --------- -------- --------------------------------
Gi0/0               Desg FWD 4         128.1    P2p 
```

- `Gi0/0` (to `DIST1`) appears in all four VLANs (`10`, `20`, `30`, and `99`).
- `Gi0/1` (to `DIST2`) appears only in `VLAN0010`, and with `Edge` (PortFast) turned on—a setting meant for end devices, not an uplink.

From `ping 10.100.22.2` on `DIST2`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.100.22.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

All five replies return from `WAN1`, so `DIST2`’s own link upstream is healthy.

### Why this matters

`Gi0/0` is the only uplink carrying VLANs `20`, `30`, and `99`. `DIST2` can reach `WAN1`, so the missing redundancy is right on `ACCESS1`’s `Gi0/1`.

## Make the uplink a trunk for the endpoint VLANs

Remove PortFast and the access VLAN setting from `Gi0/1`, then configure it as an 802.1Q trunk allowing VLANs `10,20,30,99` to match `Gi0/0`. Wait about 30 seconds after `end` before you check.

On ACCESS1:

```
configure terminal
interface Gi0/1
no spanning-tree portfast
no switchport access vlan 10
switchport trunk encapsulation dot1q
switchport mode trunk
switchport trunk allowed vlan 10,20,30,99
end
<!-- wait 30 -->
```

### How it works

(`switchport trunk encapsulation dot1q`, `switchport mode trunk`, and `switchport trunk allowed vlan` are explained in “Nobody on this floor can reach other departments”.)

- `no spanning-tree portfast` removes the edge-port setting (`spanning-tree portfast edge` in the running config) because `Gi0/1` is an uplink to `DIST2`, not an end-device port.
- `no switchport access vlan 10` resets `Access Mode VLAN` back to default (`1`) when converting the port from access mode to a trunk.

### What you should see

```text
ACCESS1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
ACCESS1(config)#interface Gi0/1
ACCESS1(config-if)#no spanning-tree portfast
ACCESS1(config-if)#no switchport access vlan 10
ACCESS1(config-if)#switchport trunk encapsulation dot1q
ACCESS1(config-if)#switchport mode trunk
ACCESS1(config-if)#switchport trunk allowed vlan 10,20,30,99
ACCESS1(config-if)#end
```

### Why this matters

Turning `Gi0/1` into a trunk carrying `10,20,30,99` makes the backup path to `DIST2` match the active uplink on `Gi0/0`.

## Prove that it's fixed

Verify `Gi0/1`’s switchport state and check the active trunks on `ACCESS1`.

On ACCESS1:

```
show interfaces Gi0/1 switchport
show interfaces trunk
```

### What you should see

Before the command output, `%SYS-5-CONFIG_I` (and a switch image signature line) may appear on their own (your timestamps will differ):

```text
*Dec 31 17:17:16.536: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 17:17:20.098: %PLATFORM-5-SIGNATURE_VERIFIED: Image 'flash0:/vios_l2-adventerprisek9-m' passed code signing verification
```

From `show interfaces Gi0/1 switchport`, keeping only the key lines:

```text
Name: Gi0/1
Switchport: Enabled
Administrative Mode: trunk
Operational Mode: trunk
Administrative Trunking Encapsulation: dot1q
Operational Trunking Encapsulation: dot1q
Negotiation of Trunking: On
Access Mode VLAN: 1 (default)
Trunking Native Mode VLAN: 1 (default)
Trunking VLANs Enabled: 10,20,30,99
```

`Gi0/1` is now `trunk` with `dot1q` encapsulation and `Trunking VLANs Enabled: 10,20,30,99`. Notice `Negotiation of Trunking` changed to `On` when trunk mode was enabled without turning negotiation off.

From `show interfaces trunk`. Right after the change, the forwarding list can still read `none` for `Gi0/1` while spanning tree converges. If it does, wait another 30 to 60 seconds and run the command again:

```text
Port        Mode             Encapsulation  Status        Native vlan
Gi0/0       on               802.1q         trunking      1
Gi0/1       on               802.1q         trunking      1
Gi0/2       on               802.1q         trunking      10

Port        Vlans allowed on trunk
Gi0/0       10,20,30,99
Gi0/1       10,20,30,99
Gi0/2       10,20

Port        Vlans allowed and active in management domain
Gi0/0       10,20,30,99
Gi0/1       10,20,30,99
Gi0/2       10,20

Port        Vlans in spanning tree forwarding state and not pruned
Gi0/0       10,20,30,99
Gi0/1       10,20,30,99
Gi0/2       10,20
```

Both uplinks (`Gi0/0` and `Gi0/1`) now allow, carry, and forward VLANs `10,20,30,99` (`Gi0/2` carries `10,20` with native VLAN `10` for `IP_PHONE`). Note that this check confirms the trunk tables only—it does not run a failover test by shutting `Gi0/0`.

### Why this matters

Both distribution uplinks can now carry every endpoint VLAN, removing the single-uplink fault. Keep one design point in your notes, though: every endpoint still connects to `ACCESS1` alone, so a failure of `ACCESS1` itself would still take them offline until the design adds redundant access switches (such as a stack or MLAG/vPC pair).
