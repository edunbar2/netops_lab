# CCNP Guided Build: QoS Classification, Marking, and Policy Application

## Check the test traffic

DIST1 already sends one probe for each traffic type. Probe 102 reports a failure because nothing listens on TCP 443. That is fine, because its packets still leave the interface.

On DIST1:

```
show ip sla summary
show policy-map interface Ethernet0/0
```

### What you should see

All three probes are running and no policy is attached.

## Match the traffic

Create one extended access list for UDP 16384-32767 and one for TCP 443.

On DIST1:

```
show access-lists
```

### What you should see

Both access lists exist with the right ports.

## Create the class maps

Create VOICE and CRITICAL-DATA, and match the access lists by name.

On DIST1:

```
show class-map
```

### What you should see

Each class map points to its access list.

## Create the policy map

In WAN-EDGE-OUT, set the queuing action and the DSCP value for both classes and for class-default.

On DIST1:

```
show policy-map
```

### What you should see

The policy map shows the three classes with the required actions.

## Attach the policy

Apply it outbound on Ethernet0/0. Priority and bandwidth queuing work only in the outbound direction.

On DIST1:

```
show policy-map interface Ethernet0/0
```

### What you should see

The interface shows WAN-EDGE-OUT as its output policy.

## Verify the counters

Clear the counters, wait about a minute for the probes, and check each class. The router asks you to confirm the first command, so press Enter on DIST1 before you send the second.

On DIST1:

```
clear counters Ethernet0/0
```

On DIST1:

```
show policy-map interface Ethernet0/0
```

### What you should see

All three classes count packets and marking is shown for each.
