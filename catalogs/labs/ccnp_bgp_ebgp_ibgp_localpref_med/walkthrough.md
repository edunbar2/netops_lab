# CCNP Guided Build: eBGP/iBGP with Local Preference and MED

## Check the foundation

iBGP between loopbacks depends on OSPF. Make sure that the edges reach each other's Loopback0, reach their ISP peers, and learn 10.10.10.0/24 from COMPA_CORE. Right after the lab is built, OSPF can still be starting. If a ping or a route is missing, wait a minute and repeat it.

On COMPA_EDGE1:

```
<!-- wait 60 -->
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

Start BGP 65100 on both edges and add the ISP neighbor in AS 65000. Set the timers for that neighbor to 10 and 30 seconds. By default, a router waits 180 seconds before it gives up on a silent neighbor, and that would make a failover very slow. The two sides use the shorter time, so you don’t have to change the ISP routers. If the hold time is still 180, restart the session with clear ip bgp *. A session can take up to a minute to come up.

On COMPA_EDGE1, COMPA_EDGE2:

```
show ip bgp summary
show ip bgp neighbors | include hold time
```

### Commands to enter

Each edge peers with its own provider. The short timers make a dead neighbor show after 30 seconds.

On COMPA_EDGE1:

```
configure terminal
router bgp 65100
bgp log-neighbor-changes
neighbor 198.51.100.5 remote-as 65000
neighbor 198.51.100.5 timers 10 30
end
```

On COMPA_EDGE2:

```
configure terminal
router bgp 65100
bgp log-neighbor-changes
neighbor 198.51.100.17 remote-as 65000
neighbor 198.51.100.17 timers 10 30
end
<!-- wait 60 -->
```

### What you should see

Each edge has an Established eBGP session with a hold time of 30 seconds.

## Bring up iBGP

Peer the two loopbacks. Set the update source to Loopback0 and use next-hop-self, because the edges do not know each other's ISP links. A session can take up to a minute to come up.

On COMPA_EDGE1, COMPA_EDGE2:

```
show ip bgp summary
show ip bgp
```

### Commands to enter

The edges tell each other what they learned from their provider, and name themselves as the next hop.

On COMPA_EDGE1:

```
configure terminal
router bgp 65100
neighbor 10.255.10.2 remote-as 65100
neighbor 10.255.10.2 update-source Loopback0
neighbor 10.255.10.2 next-hop-self
end
```

On COMPA_EDGE2:

```
configure terminal
router bgp 65100
neighbor 10.255.10.1 remote-as 65100
neighbor 10.255.10.1 update-source Loopback0
neighbor 10.255.10.1 next-hop-self
end
<!-- wait 60 -->
```

### What you should see

The iBGP session is Established and every path shows a reachable next hop.

## Advertise the user network

Add a network statement for 10.10.10.0/24 on both edges. The mask must match the route table exactly. Wait about a minute before you check the ISP routers.

On ISP1, ISP2:

```
show ip bgp 10.10.10.0
```

### Commands to enter

BGP only advertises a network that you name and that is in the route table with the same mask.

On COMPA_EDGE1, COMPA_EDGE2:

```
configure terminal
router bgp 65100
network 10.10.10.0 mask 255.255.255.0
end
<!-- wait 60 -->
```

### What you should see

ISP1 and ISP2 receive the prefix.

## Set local preference

Create an inbound route map for each ISP neighbor: 200 on COMPA_EDGE1 and 100 on COMPA_EDGE2. Request a route refresh to apply it. The new value can take up to a minute to show, so repeat the second command if you still see the old one.

On COMPA_EDGE1, COMPA_EDGE2:

```
clear ip bgp * soft in
show ip bgp 10.20.20.0
```

### Commands to enter

Local preference decides which way traffic leaves your company. The higher value wins.

On COMPA_EDGE1:

```
configure terminal
route-map FROM-ISP1 permit 10
set local-preference 200
router bgp 65100
neighbor 198.51.100.5 route-map FROM-ISP1 in
end
```

On COMPA_EDGE2:

```
configure terminal
route-map FROM-ISP2 permit 10
set local-preference 100
router bgp 65100
neighbor 198.51.100.17 route-map FROM-ISP2 in
end
<!-- wait 60 -->
```

### What you should see

Both edges choose the path with local preference 200.

## Set MED

Create an outbound route map for each ISP neighbor: metric 50 on COMPA_EDGE1 and 100 on COMPA_EDGE2. Run the clear command to send the routes again, and wait about 20 seconds before you check the ISP routers.

On COMPA_EDGE1, COMPA_EDGE2:

```
clear ip bgp * soft out
<!-- wait 20 -->
```

On ISP1, ISP2:

```
show ip bgp 10.10.10.0
```

### Commands to enter

MED suggests to the providers which way to send traffic back. The lower value wins.

On COMPA_EDGE1:

```
configure terminal
route-map TO-ISP1 permit 10
set metric 50
router bgp 65100
neighbor 198.51.100.5 route-map TO-ISP1 out
end
```

On COMPA_EDGE2:

```
configure terminal
route-map TO-ISP2 permit 10
set metric 100
router bgp 65100
neighbor 198.51.100.17 route-map TO-ISP2 out
end
```

### What you should see

Both ISP routers choose the path with metric 50.

## Test failover and recovery

Trace from A_PC1 to 10.20.20.101. Shut down Ethernet0/0 on COMPA_EDGE1, wait about 40 seconds and trace again. Shutting down Ethernet0/0 drops the COMPA_EDGE1 eBGP session at once (`Interface flap`), and about 40 seconds later the trace from A_PC1 goes through COMPA_EDGE2. Then turn the interface on again, wait a minute and trace once more.

On A_PC1:

```
traceroute 10.20.20.101
```

On COMPA_EDGE1:

```
configure terminal
interface Ethernet0/0
shutdown
end
<!-- wait 40 -->
```

On A_PC1:

```
traceroute 10.20.20.101
```

On COMPA_EDGE1:

```
configure terminal
interface Ethernet0/0
no shutdown
end
<!-- wait 60 -->
```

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
