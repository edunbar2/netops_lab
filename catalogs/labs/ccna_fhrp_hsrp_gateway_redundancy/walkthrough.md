# CCNA Guided Build: HSRP Gateway Redundancy Baseline

## Confirm that the gateway is missing

The PCs use 10.10.10.1 and 10.10.20.1 as gateways. Check that no device owns those addresses yet.

On DIST1, DIST2:

```
show standby brief
show ip interface brief
```

On PC1:

```
ping -c 4 10.10.10.1
```

On PC2:

```
ping -c 4 10.10.20.1
```

### What you should see

No HSRP groups are listed and both gateway pings fail.

## Configure DIST1

Add group 10 to Vlan10 with priority 110, and group 20 to Vlan20 with priority 90. Set the virtual addresses and enable preemption.

On DIST1:

```
show standby brief
```

### Commands to enter

The higher priority wins, so DIST1 leads VLAN 10. Preemption lets it take the role back after a failure.

On DIST1:

```
configure terminal
interface Vlan10
standby 10 ip 10.10.10.1
standby 10 priority 110
standby 10 preempt
interface Vlan20
standby 20 ip 10.10.20.1
standby 20 priority 90
standby 20 preempt
end
```

### What you should see

DIST1 lists both groups with the right virtual addresses.

## Configure DIST2

Use the same groups and virtual addresses, with priority 90 for group 10 and 110 for group 20. Enable preemption. Wait about 30 seconds before you check. Until then, a group can show Listen or Speak.

On DIST2:

```
show standby brief
```

### Commands to enter

The same virtual addresses with the priorities swapped, so that each switch leads one VLAN.

On DIST2:

```
configure terminal
interface Vlan10
standby 10 ip 10.10.10.1
standby 10 priority 90
standby 10 preempt
interface Vlan20
standby 20 ip 10.10.20.1
standby 20 priority 110
standby 20 preempt
end
<!-- wait 30 -->
```

### What you should see

DIST1 is active for VLAN 10 and DIST2 is active for VLAN 20.

## Track the uplink

On both switches, create track object 10 for the Gi0/0 line protocol. Add it to both groups with a decrement of 30, which moves 110 below the peer's 90.

On DIST1, DIST2:

```
show track
show standby
```

### Commands to enter

A switch that loses its uplink lowers its own priority, so that the other switch takes over.

On DIST1, DIST2:

```
configure terminal
track 10 interface GigabitEthernet0/0 line-protocol
interface Vlan10
standby 10 track 10 decrement 30
interface Vlan20
standby 20 track 10 decrement 30
end
```

### What you should see

Track 10 is up and both groups list it.

## Force a failover

Start a continuous ping to 10.10.10.1 on PC1 and leave it running. Then shut down Gi0/0 on DIST1 and look at both switches. Press Ctrl+C on PC1 when you’re done. The switches need about 15 seconds to change roles.

On PC1:

```
ping 10.10.10.1
```

On DIST1:

```
configure terminal
interface GigabitEthernet0/0
shutdown
end
<!-- wait 15 -->
```

On DIST1, DIST2:

```
show standby brief
show track
```

### What you should see

DIST2 becomes active for group 10 and the ping recovers after a few lost packets at most.

## Restore the uplink

Bring Gi0/0 back up on DIST1 and watch preemption return the role. Wait about a minute before you check, so that the port comes up and HSRP changes roles.

On DIST1:

```
configure terminal
interface GigabitEthernet0/0
no shutdown
end
<!-- wait 60 -->
```

On DIST1, DIST2:

```
show standby brief
```

### What you should see

DIST1 is active for group 10 again with priority 110.
