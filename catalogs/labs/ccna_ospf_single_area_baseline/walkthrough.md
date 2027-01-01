# CCNA Guided Build: OSPF Single-Area Baseline

## Check the addressing

OSPF needs working links first. Make sure that every transit interface is up, and ping across each link. The pings from the two CORE routers cover all five links. The first ping on a link can lose a packet or two.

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

All transit links answer, and no OSPF neighbors exist yet.

## Start OSPF with fixed router IDs

Enable process 10 on each device and set the router ID before you add any networks, so that the ID is used from the start.

On CORE1, CORE2, DIST1, DIST2:

```
show ip protocols
```

### Commands to enter

A router ID that you set yourself stays the same when addresses change. Each device needs its own.

On CORE1:

```
configure terminal
router ospf 10
router-id 1.1.1.1
end
```

On CORE2:

```
configure terminal
router ospf 10
router-id 2.2.2.2
end
```

On DIST1:

```
configure terminal
router ospf 10
router-id 11.11.11.11
end
```

On DIST2:

```
configure terminal
router ospf 10
router-id 22.22.22.22
end
```

### What you should see

Each device shows its required router ID.

## Advertise the transit links

Add the transit networks to area 0 on all four devices. A wildcard of 0.0.0.255 on 10.0.0.0 covers all of them.

On CORE1, CORE2, DIST1, DIST2:

```
show ip ospf interface brief
```

### Commands to enter

One network statement turns OSPF on for every interface whose address starts with 10.0.0.

On CORE1, CORE2, DIST1, DIST2:

```
configure terminal
router ospf 10
network 10.0.0.0 0.0.0.255 area 0
end
```

### What you should see

Every transit interface is listed in area 0.

## Advertise the loopbacks and user networks

Add the CORE loopbacks, and the VLAN 10 and VLAN 20 networks on the DIST switches.

On CORE1, CORE2, DIST1, DIST2:

```
show ip ospf interface brief
```

### Commands to enter

The other routers can only reach these networks if OSPF advertises them.

On CORE1, CORE2:

```
configure terminal
router ospf 10
network 10.255.0.0 0.0.255.255 area 0
end
```

On DIST1, DIST2:

```
configure terminal
router ospf 10
network 10.10.10.0 0.0.0.255 area 0
network 10.10.20.0 0.0.0.255 area 0
end
```

### What you should see

Loopback0, Vlan10 and Vlan20 appear in area 0.

## Set the passive interfaces

On the DIST switches, make all interfaces passive by default and then exempt Ethernet0/0 and Ethernet0/1. Their adjacencies drop for a moment. On the CORE routers, make Loopback0 passive. Wait about a minute before you check the neighbors.

On CORE1, CORE2, DIST1, DIST2:

```
show ip protocols
show ip ospf neighbor
```

### Commands to enter

A passive interface is still advertised but sends no hellos, so no user or stray device can become a neighbor.

On DIST1, DIST2:

```
configure terminal
router ospf 10
passive-interface default
no passive-interface Ethernet0/0
no passive-interface Ethernet0/1
end
```

On CORE1, CORE2:

```
configure terminal
router ospf 10
passive-interface Loopback0
end
<!-- wait 60 -->
```

### What you should see

Only the transit links can form neighbors, and all of them are back.

## Verify neighbors and routes

Count the FULL neighbors on each device, then check the learned routes.

On CORE1, CORE2, DIST1, DIST2:

```
show ip ospf neighbor
show ip route ospf
```

### What you should see

CORE1 and CORE2 each have three FULL neighbors, and DIST1 and DIST2 each have two. The CORE routers list 10.10.10.0/24 and 10.10.20.0/24, and the DIST switches list 10.255.1.1/32 and 10.255.2.2/32.

## Test end to end

Ping both CORE loopbacks from PC1.

On PC1:

```
ping -c 4 10.255.1.1
ping -c 4 10.255.2.2
```

### What you should see

Both pings should succeed. The first reply can be lost, so the first ping may show some loss (one test run lost 2 of 4 and 1 of 4 replies). Repeat the ping: it should get all four replies.
