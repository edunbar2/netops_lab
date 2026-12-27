# CCNP Guided Build: eBGP/iBGP with Local Preference and MED

## Check the foundation

iBGP between loopbacks depends on OSPF. Confirm that the edges reach each other's Loopback0, reach their ISP peers, and learn 10.10.10.0/24 from COMPA_CORE.

On COMPA_EDGE1, COMPA_EDGE2:

```
show ip route ospf
ping 10.255.10.2 source Loopback0
ping 198.51.100.5
```

### What you should see

Both loopbacks answer and 10.10.10.0/24 is in the route table.

## Bring up eBGP

Start BGP 65100 on both edges and add the ISP neighbor in AS 65000.

On COMPA_EDGE1, COMPA_EDGE2:

```
show ip bgp summary
```

### What you should see

Each edge has an Established eBGP session.

## Bring up iBGP

Peer the two loopbacks. Set the update source to Loopback0 and use next-hop-self, because the edges do not know each other's ISP links.

On COMPA_EDGE1, COMPA_EDGE2:

```
show ip bgp summary
show ip bgp
```

### What you should see

The iBGP session is Established and every path shows a reachable next hop.

## Advertise the user network

Add a network statement for 10.10.10.0/24 on both edges. The mask must match the route table exactly.

On COMPA_EDGE1, COMPA_EDGE2, ISP1:

```
show ip bgp 10.10.10.0
```

### What you should see

ISP1 and ISP2 receive the prefix.

## Set local preference

Create an inbound route map for each ISP neighbor: 200 on COMPA_EDGE1 and 100 on COMPA_EDGE2. Request a route refresh to apply it.

On COMPA_EDGE1, COMPA_EDGE2:

```
clear ip bgp * soft in
show ip bgp 10.20.20.0
```

### What you should see

Both edges choose the path with local preference 200.

## Set MED

Create an outbound route map for each ISP neighbor: metric 50 on COMPA_EDGE1 and 100 on COMPA_EDGE2.

On COMPA_EDGE1, COMPA_EDGE2, ISP1, ISP2:

```
clear ip bgp * soft out
show ip bgp 10.10.10.0
```

### What you should see

Both ISP routers choose the path with metric 50.

## Test failover and recovery

Trace from A_PC1 to 10.20.20.101, shut down Ethernet0/0 on COMPA_EDGE1, trace again, and then restore the interface.

On A_PC1, COMPA_EDGE1, COMPA_EDGE2:

```
traceroute 10.20.20.101
show ip bgp summary
show ip route bgp
```

### What you should see

Traffic moves to COMPA_EDGE2 and returns after recovery.
