# CCNA Guided Build: VLAN Trunk Native VLAN Hardening

## Look at the starting state

Run the trunk and VLAN commands on every switch. One trunk per switch is already built. Note its native VLAN and allowed list, because the new trunks must match.

On DIST1, DIST2, ACC1, ACC2:

```
show vlan brief
show interfaces trunk
```

### What you should see

You can see the finished trunk on each switch and the ports that still need work.

## Create the VLANs

Create VLANs 10, 20 and 999 with the names in the requirements on all four switches.

On DIST1, DIST2, ACC1, ACC2:

```
show vlan brief
```

### Commands to enter

All four switches need the VLANs, or frames for them are dropped on the way.

On DIST1, DIST2, ACC1, ACC2:

```
configure terminal
vlan 10
name USERS_A
vlan 20
name USERS_B
vlan 999
name NATIVE_BLACKHOLE
end
```

### What you should see

All three VLANs are listed as active on every switch.

## Turn the DIST-to-ACC links into trunks

On DIST Ethernet0/3 and ACC Ethernet0/0, set dot1q encapsulation first and trunk mode second. The switch refuses trunk mode while the encapsulation is still auto. A port can take up to a minute to show as trunking.

On DIST1, DIST2, ACC1, ACC2:

```
show interfaces trunk
```

### Commands to enter

A fixed trunk doesn’t depend on negotiation with the other side.

On DIST1, DIST2:

```
configure terminal
interface Ethernet0/3
switchport trunk encapsulation dot1q
switchport mode trunk
end
```

On ACC1, ACC2:

```
configure terminal
interface Ethernet0/0
switchport trunk encapsulation dot1q
switchport mode trunk
end
<!-- wait 60 -->
```

### What you should see

Ethernet0/3 on the DIST switches and Ethernet0/0 on the ACC switches are trunking.

## Set the native VLAN

Set native VLAN 999 on both ends of each new trunk. Until the second end is done, you may see spanning tree messages about an inconsistent VLAN, and the port is blocked. It is unblocked when both ends match. Wait about 30 seconds after the second end before you check.

On DIST1, DIST2, ACC1, ACC2:

```
show interfaces trunk
show logging
```

### Commands to enter

Untagged frames land in an empty VLAN instead of a user VLAN.

On DIST1, DIST2:

```
configure terminal
interface Ethernet0/3
switchport trunk native vlan 999
end
```

On ACC1, ACC2:

```
configure terminal
interface Ethernet0/0
switchport trunk native vlan 999
end
<!-- wait 30 -->
```

### What you should see

Both ends of each trunk show native VLAN 999. Until both ends match, the port can block and print `%SPANTREE-2-BLOCK_PVID_PEER` and `%SPANTREE-2-BLOCK_PVID_LOCAL`. Once both ends match, it unblocks and prints `%SPANTREE-2-UNBLOCK_CONSIST_PORT` with `Port consistency restored.`

## Restrict the allowed VLANs

Limit each new trunk to VLANs 10, 20 and 999.

On DIST1, DIST2, ACC1, ACC2:

```
show interfaces trunk
```

### Commands to enter

A trunk should carry only the VLANs that are needed on the other side.

On DIST1, DIST2:

```
configure terminal
interface Ethernet0/3
switchport trunk allowed vlan 10,20,999
end
```

On ACC1, ACC2:

```
configure terminal
interface Ethernet0/0
switchport trunk allowed vlan 10,20,999
end
```

### What you should see

The allowed list reads 10,20,999 on every trunk.

## Assign the host ports

Put ACC1 Ethernet0/2 in VLAN 10 and ACC2 Ethernet0/2 in VLAN 20. Add PortFast and BPDU Guard to both.

On ACC1, ACC2:

```
show vlan brief
show running-config interface Ethernet0/2
```

### Commands to enter

PortFast opens the port at once. BPDU Guard shuts it if somebody plugs a switch into it.

On ACC1:

```
configure terminal
interface Ethernet0/2
spanning-tree portfast
switchport access vlan 10
spanning-tree bpduguard enable
end
```

On ACC2:

```
configure terminal
interface Ethernet0/2
spanning-tree portfast
switchport access vlan 20
spanning-tree bpduguard enable
end
<!-- wait 60 -->
```

### What you should see

Each host port is listed under the right VLAN.

## Prove it from the hosts

Wait about a minute after the last change, so that HSRP can settle. Ping the gateway from each PC, then review the trunk output once more on all four switches.

On PC1:

```
ping -c 4 10.10.10.1
```

On PC2:

```
ping -c 4 10.10.20.1
```

On DIST1, DIST2, ACC1, ACC2:

```
show interfaces trunk
```

### What you should see

Both PCs reach their gateways. On DIST1, DIST2 and ACC1, the trunks list VLANs 10, 20 and 999 in the forwarding state. On ACC2, Po12, the link to ACC1 that was already in the lab, lists none. Spanning tree blocks one end of that link to prevent a loop, so that empty list is expected there.
