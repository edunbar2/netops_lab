# CCNA Guided Build: VLAN Trunk Native VLAN Hardening

## Look at the starting state

Run the trunk and VLAN commands on every switch. One trunk per switch is already built. Note its native VLAN and allowed list, because the new trunks must match.

On DIST1, DIST2, ACC1, ACC2:

```
show vlan brief
show interfaces trunk
```

### What you should see

You can name the finished trunk on each switch and the ports that still need work.

## Create the VLANs

Create VLANs 10, 20 and 999 with the names in the requirements on all four switches.

On DIST1, DIST2, ACC1, ACC2:

```
show vlan brief
```

### What you should see

All three VLANs are listed as active on every switch.

## Turn the DIST-to-ACC links into trunks

On DIST Gi0/3 and ACC Gi0/0, set dot1q encapsulation first and trunk mode second. The switch refuses trunk mode while the encapsulation is still auto.

On DIST1, DIST2, ACC1, ACC2:

```
show interfaces trunk
```

### What you should see

Gi0/3 on the DIST switches and Gi0/0 on the ACC switches are trunking.

## Set the native VLAN

Set native VLAN 999 on both ends of each new trunk. Until the second end is done, you may see spanning tree messages about an inconsistent VLAN, and the port is blocked. It is unblocked when both ends match.

On DIST1, DIST2, ACC1, ACC2:

```
show interfaces trunk
show logging
```

### What you should see

Both ends of each trunk show native VLAN 999 and no new spanning tree messages about an inconsistent VLAN appear.

## Restrict the allowed VLANs

Limit each new trunk to VLANs 10, 20 and 999.

On DIST1, DIST2, ACC1, ACC2:

```
show interfaces trunk
```

### What you should see

The allowed list reads 10,20,999 on every trunk.

## Assign the host ports

Put ACC1 Gi0/2 in VLAN 10 and ACC2 Gi0/2 in VLAN 20. Add PortFast and BPDU Guard to both.

On ACC1, ACC2:

```
show vlan brief
show running-config interface Gi0/2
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

Both PCs reach their gateways and all trunks agree.
