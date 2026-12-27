# CCNP Guided Build: VRF-Lite and MP-BGP Route Leak

## Record the starting table

All four branch networks are in the global table. Save the output, and note each interface address because the next steps remove them.

On R4_BRANCH:

```
show ip route connected
show ip interface brief
```

### What you should see

You have the four addresses written down.

## Create the VRFs

Define RED and BLUE with their route distinguishers and an IPv4 address family. Give each one its own import and export route target.

On R4_BRANCH:

```
show vrf
```

### What you should see

Both VRFs are listed with the right RD.

## Move the interfaces

Assign each interface to its VRF. IOS removes the IP address when you do this, so enter it again.

On R4_BRANCH:

```
show vrf
show ip route vrf RED
show ip route vrf BLUE
```

### What you should see

Each VRF shows its two connected networks and nothing else.

## Enable MP-BGP

Start BGP 65010 and redistribute connected routes under the IPv4 address family of each VRF. No neighbors are needed, because the leak happens inside this router.

On R4_BRANCH:

```
show bgp vpnv4 unicast all
```

### What you should see

The VPNv4 table lists all four prefixes under two RDs.

## Mark the approved prefixes

For each VRF, write a prefix list with the one approved prefix and a route map that adds a second route target to it. End the route map with an empty permit, and attach it as the export map.

On R4_BRANCH:

```
show bgp vpnv4 unicast vrf RED 10.140.200.0
show bgp vpnv4 unicast vrf BLUE 10.140.202.0
```

### What you should see

Only the two approved prefixes carry the extra route target.

## Import the leak

In RED, import the extra route target from BLUE. In BLUE, import the one from RED.

On R4_BRANCH:

```
show ip route vrf RED
show ip route vrf BLUE
```

### What you should see

Each VRF gains exactly one BGP route.

## Check the isolation

Look for the private prefixes in the other VRF, then try the approved path from RED.

On R4_BRANCH:

```
show ip route vrf RED 10.140.203.0
show ip route vrf BLUE 10.140.201.0
ping vrf RED 10.140.202.1 source Ethernet0/1
```

### What you should see

The private prefixes are not in the other table.
