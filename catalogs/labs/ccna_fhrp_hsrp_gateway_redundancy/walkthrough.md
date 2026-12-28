# CCNA Guided Build: HSRP Gateway Redundancy Baseline

## Confirm that the gateway is missing

The PCs rely on 10.10.10.1 and 10.10.20.1 as their default gateways. Before configuring HSRP, make sure no device is using those addresses yet.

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

Neither switch lists any HSRP groups, and pings to both gateway addresses time out.

## Configure DIST1

Set up group 10 on Vlan10 with priority 110, and group 20 on Vlan20 with priority 90. Assign the virtual IP addresses and enable preemption so DIST1 takes over when it has the higher priority.

On DIST1:

```
show standby brief
```

### What you should see

DIST1 shows both standby groups configured with their virtual addresses.

## Configure DIST2

Configure the same groups and virtual addresses on DIST2, but swap the priorities: give group 10 priority 90 and group 20 priority 110. Enable preemption here as well.

On DIST2:

```
show standby brief
```

### What you should see

DIST1 is active for VLAN 10, while DIST2 takes over as active for VLAN 20.

## Track the uplink

On both switches, create track object 10 to watch the Gi0/0 line protocol. Link it to both groups with a decrement of 30, which drops priority 110 below the peer's 90 during an outage.

On DIST1, DIST2:

```
show track
show standby
```

### What you should see

Track 10 shows an up state and both standby groups show that tracking is enabled.

## Force a failover

Start a continuous ping to 10.10.10.1 on PC1 and leave it running. Then shut down Gi0/0 on DIST1 to trigger a failover and inspect both switches. Press Ctrl+C on PC1 when you’re done.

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

DIST2 becomes active for group 10, and the pings on PC1 recover after dropping only a packet or two.

## Restore the uplink

Bring Gi0/0 back up on DIST1 and watch preemption return the active role to DIST1.

On DIST1, DIST2:

```
show standby brief
```

### What you should see

DIST1 is active for group 10 again with its full priority of 110.
