# CCNP Guided Build: OSPF Multi-Area ABR Filtering

## Map the areas

Use the topology and the requirements to mark which interfaces belong to area 0 and which to area 10.

On R1_ABR, R2_AREA0, R3_AREA10, R4_ASBR:

```
show ip interface brief
show ip ospf interface brief
```

### What you should see

You can see which router is the ABR and which side of it is unconfigured.

## Join area 0

On R1_ABR, start process 10 with its router ID. Put Ethernet0/0 and Loopback0 in area 0. Wait about a minute for the neighbors to become FULL.

On R1_ABR, R2_AREA0:

```
show ip ospf neighbor
```

### Commands to enter

These two interfaces belong to the backbone.

On R1_ABR:

```
configure terminal
router ospf 10
router-id 1.1.1.1
interface Ethernet0/0
ip ospf 10 area 0
interface Loopback0
ip ospf 10 area 0
end
<!-- wait 60 -->
```

### What you should see

R1_ABR and R2_AREA0 are FULL.

## Build area 10

Put R1_ABR Ethernet0/1 in area 10. On R3_AREA10, start process 10 with its router ID and put all three interfaces in area 10. Wait about a minute for the neighbors to become FULL.

On R1_ABR:

```
show ip ospf neighbor
```

On R3_AREA10:

```
show ip ospf neighbor
show ip ospf border-routers
```

### Commands to enter

With one interface in each area, R1_ABR becomes the router between them.

On R1_ABR:

```
configure terminal
interface Ethernet0/1
ip ospf 10 area 10
end
```

On R3_AREA10:

```
configure terminal
router ospf 10
router-id 3.3.3.3
interface Ethernet0/0
ip ospf 10 area 10
interface Ethernet0/1
ip ospf 10 area 10
interface Loopback0
ip ospf 10 area 10
end
<!-- wait 60 -->
```

### What you should see

R1_ABR and R3_AREA10 are FULL.

## Record the unfiltered routes

Save the OSPF routes on R2_AREA0 and R3_AREA10 before you add any policy.

On R2_AREA0, R3_AREA10:

```
show ip route ospf
```

### What you should see

R2_AREA0 lists 10.10.10.0/24 and 10.10.3.3/32, and R3_AREA10 lists 10.255.4.4/32.

## Add the summary

On R1_ABR, add an area 10 range for 10.10.0.0/16. A range is configured for the area that the networks come from. Wait about 10 seconds before you check the routes.

On R1_ABR:

```
show running-config | section router ospf
```

On R2_AREA0:

```
show ip route ospf
show ip ospf database summary
```

### Commands to enter

One summary route replaces the single routes, so area 0 has less to keep and to recalculate.

On R1_ABR:

```
configure terminal
router ospf 10
area 10 range 10.10.0.0 255.255.0.0
end
<!-- wait 10 -->
```

### What you should see

R2_AREA0 has only the /16 for those networks.

## Add the filter

On R1_ABR, create a prefix list that denies 10.255.4.4/32 and then permits everything else. Apply it to area 10 as an inbound filter list. Wait about 10 seconds before you check the routes.

On R1_ABR:

```
show ip prefix-list
```

On R3_AREA10:

```
show ip route ospf
```

### Commands to enter

A prefix list ends with a deny that you can’t see, so the second line has to permit everything else.

On R1_ABR:

```
configure terminal
ip prefix-list INTO_AREA10 seq 5 deny 10.255.4.4/32
ip prefix-list INTO_AREA10 seq 10 permit 0.0.0.0/0 le 32
router ospf 10
area 10 filter-list prefix INTO_AREA10 in
end
<!-- wait 10 -->
```

### What you should see

Only 10.255.4.4/32 is gone from R3_AREA10.

## Check for lost reachability

Ping SERVER_PC from AREA10_PC and compare the routes with your notes.

On AREA10_PC:

```
ping -c 4 10.20.20.101
```

On R3_AREA10:

```
show ip route ospf
```

### What you should see

The ping works and nothing else is missing.
