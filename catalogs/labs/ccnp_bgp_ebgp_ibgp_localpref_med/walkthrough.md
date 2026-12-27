# CCNP Guided Build: eBGP/iBGP with Local Preference and MED

## Check the foundation

iBGP between loopbacks depends on OSPF. Confirm that the edges reach each other's Loopback0, reach their ISP peers, and learn 10.10.10.0/24 from COMPA_CORE.

On COMPA_EDGE1:

```
show ip route ospf
ping 10.255.10.2 source Loopback0
ping 198.51.100.5
```

On COMPA_EDGE2:

```
show ip route ospf
ping 10.255.10.1 source Loopback0
ping 198.51.100.17
```

### What you should see

Both loopbacks answer and 10.10.10.0/24 is in the route table.

## Bring up eBGP

Start BGP 65100 on both edges and add the ISP neighbor in AS 65000. Set the timers for that neighbor to 10 and 30 seconds. By default, a router waits 180 seconds before it gives up on a silent neighbor, and that would make a failover very slow. The two sides use the shorter time, so you don’t have to change the ISP routers. If the hold time is still 180, restart the session with clear ip bgp *.

On COMPA_EDGE1, COMPA_EDGE2:

```
show ip bgp summary
show ip bgp neighbors | include hold time
```

### What you should see

Each edge has an Established eBGP session with a hold time of 30 seconds.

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

On ISP1, ISP2:

```
show ip bgp 10.10.10.0
```

### What you should see

ISP1 and ISP2 receive the prefix.

## Set local preference

Create an inbound route map for each ISP neighbor: 200 on COMPA_EDGE1 and 100 on COMPA_EDGE2. Request a route refresh to apply it. The new value can take about 20 seconds to show, so repeat the second command if you still see the old one.

On COMPA_EDGE1, COMPA_EDGE2:

```
clear ip bgp * soft in
show ip bgp 10.20.20.0
```

### What you should see

Both edges choose the path with local preference 200.

## Set MED

Create an outbound route map for each ISP neighbor: metric 50 on COMPA_EDGE1 and 100 on COMPA_EDGE2. Run the clear command to send the routes again, and wait about 20 seconds before you check the ISP routers.

On COMPA_EDGE1, COMPA_EDGE2:

```
clear ip bgp * soft out
```

On ISP1, ISP2:

```
show ip bgp 10.10.10.0
```

### What you should see

Both ISP routers choose the path with metric 50.

## Test failover and recovery

Trace from A_PC1 to 10.20.20.101. Shut down Ethernet0/0 on COMPA_EDGE1, wait about 40 seconds and trace again. ISP1 can’t see that the port is down, so it keeps sending the replies to COMPA_EDGE1 until the hold time of 30 seconds ends. Then turn the interface on again, wait a minute and trace once more.

On A_PC1:

```
traceroute 10.20.20.101
```

On COMPA_EDGE1, COMPA_EDGE2:

```
show ip bgp summary
show ip route bgp
```

### What you should see

Traffic moves to COMPA_EDGE2 and returns after recovery.
