# CCNA Guided Build: OSPF Single-Area Baseline

## Check the addressing

OSPF needs working links before it can form adjacencies. Make sure every transit interface is up, and ping across each connection. Pings from the two CORE routers test all five links. The first ping on a new link might drop a packet while ARP resolves.

On CORE1:

```
show ip interface brief
ping 10.0.0.2
ping 10.0.0.6
ping 10.0.0.10
show ip ospf neighbor
```

On CORE2:

```
show ip interface brief
ping 10.0.0.14
ping 10.0.0.18
show ip ospf neighbor
```

On DIST1, DIST2:

```
show ip interface brief
show ip ospf neighbor
```

### What you should see

All transit links reply to pings, and no OSPF neighbors have formed yet.

## Start OSPF with fixed router IDs

Turn on OSPF process 10 on each device and set the router ID before adding any networks. Setting the ID first ensures the router uses it right away.

On CORE1, CORE2, DIST1, DIST2:

```
show ip protocols
```

### What you should see

Each device confirms its assigned router ID.

## Advertise the transit links

Put the transit networks into area 0 on all four devices. A wildcard mask of 0.0.0.255 on 10.0.0.0 covers all the transit links.

On CORE1, CORE2, DIST1, DIST2:

```
show ip ospf interface brief
```

### What you should see

Every transit interface appears in area 0 and is ready to form neighbor adjacencies.

## Advertise the loopbacks and user networks

Advertise the CORE loopback interfaces along with the VLAN 10 and VLAN 20 subnets on the DIST switches.

On CORE1, CORE2, DIST1, DIST2:

```
show ip ospf interface brief
```

### What you should see

Loopback0 on the routers and Vlan10 and Vlan20 on the switches show up in area 0.

## Set the passive interfaces

On the DIST switches, make all interfaces passive by default so user ports do not send OSPF hellos, then re-enable OSPF on transit links Gi0/0 and Gi0/1. Neighbor adjacencies will drop briefly while this resets. On the CORE routers, make Loopback0 passive.

On CORE1, CORE2, DIST1, DIST2:

```
show ip protocols
show ip ospf neighbor
```

### What you should see

Only the transit links can form neighbors, and all sessions return to FULL.

## Verify neighbors and routes

Check that each device has formed FULL neighbor adjacencies, then review the routes learned through OSPF.

On CORE1, CORE2, DIST1, DIST2:

```
show ip ospf neighbor
show ip route ospf
```

### What you should see

Neighbor counts reach FULL as expected, and routing tables list OSPF routes to the remote subnets.

## Test end to end

Test end-to-end connectivity by pinging both CORE loopback addresses from PC1.

On PC1:

```
ping -c 4 10.255.1.1
ping -c 4 10.255.2.2
```

### What you should see

Both pings succeed with 100% reply rates.
