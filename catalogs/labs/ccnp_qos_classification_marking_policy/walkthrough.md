# CCNP Guided Build: QoS Classification, Marking, and Policy Application

## Check the test traffic

DIST1 already sends one probe for each traffic type. Probe 102 shows “Socket connect error”, because nothing listens on TCP 443. That is expected and you don’t have to fix it, because its packets still leave the interface.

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

### Commands to enter

The lists describe each kind of traffic by its protocol and port.

On DIST1:

```
configure terminal
ip access-list extended VOICE-TRAFFIC
permit udp any any range 16384 32767
ip access-list extended CRITICAL-TRAFFIC
permit tcp any any eq 443
end
```

### What you should see

Both access lists exist with the right ports.

## Create the class maps

Create VOICE and CRITICAL-DATA, and match the access lists by name.

On DIST1:

```
show class-map
```

### Commands to enter

A policy works with classes, not with access lists.

On DIST1:

```
configure terminal
class-map match-any VOICE
match access-group name VOICE-TRAFFIC
class-map match-any CRITICAL-DATA
match access-group name CRITICAL-TRAFFIC
end
```

### What you should see

Each class map points to its access list.

## Create the policy map

In WAN-EDGE-OUT, set the queuing action and the DSCP value for both classes and for class-default.

On DIST1:

```
show policy-map
```

### Commands to enter

Voice goes first with a limit, important data gets a guaranteed share, and the rest shares what is left.

On DIST1:

```
configure terminal
policy-map WAN-EDGE-OUT
class VOICE
priority percent 20
set dscp ef
class CRITICAL-DATA
bandwidth percent 30
set dscp af31
class class-default
fair-queue
set dscp default
end
```

### What you should see

The policy map shows the three classes with the required actions.

## Attach the policy

Apply it outbound on Ethernet0/0. Priority and bandwidth queuing work only in the outbound direction.

On DIST1:

```
show policy-map interface Ethernet0/0
```

### Commands to enter

The policy does nothing until it is on an interface.

On DIST1:

```
configure terminal
interface Ethernet0/0
service-policy output WAN-EDGE-OUT
end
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
