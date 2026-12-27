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

### What you should see

DIST1 lists both groups with the right virtual addresses.

## Configure DIST2

Use the same groups and virtual addresses, with priority 90 for group 10 and 110 for group 20. Enable preemption.

On DIST2:

```
show standby brief
```

### What you should see

DIST1 is active for VLAN 10 and DIST2 is active for VLAN 20.

## Track the uplink

On both switches, create track object 10 for the Gi0/0 line protocol. Reference it in both groups with a decrement of 30, which moves 110 below the peer's 90.

On DIST1, DIST2:

```
show track
show standby
```

### What you should see

Track 10 is up and both groups list it.

## Force a failover

Start a continuous ping to 10.10.10.1 on PC1 and leave it running. Then shut down Gi0/0 on DIST1 and look at both switches. Press Ctrl+C on PC1 when you’re done.

On PC1:

```
ping 10.10.10.1
```

On DIST1, DIST2:

```
show standby brief
show track
```

### What you should see

DIST2 becomes active for group 10 and the ping recovers after a few lost packets at most.

## Restore the uplink

Bring Gi0/0 back up on DIST1 and watch preemption return the role.

On DIST1, DIST2:

```
show standby brief
```

### What you should see

DIST1 is active for group 10 again with priority 110.
