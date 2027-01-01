# NT Guided Build: IP SLA Tracking and Conditional Failover

## Check the starting state

Make sure that ISP1 and COMPA_EDGE2 answer, and that the test address does not.

On COMPA_EDGE1:

```
show ip route 0.0.0.0
ping 198.51.100.5
ping 10.100.0.2
ping 192.0.2.1 source Loopback0
```

### What you should see

Both next hops answer, and there is no default route.

## Create the probe

Configure IP SLA 10 with the target and the source. Enter a threshold of 2000 ms, and then the timeout and the frequency. The threshold can’t be higher than the timeout, and it is 5000 ms if you don’t set it. The router would then refuse the schedule. At the end, schedule the probe to run forever from now.

On COMPA_EDGE1:

```
show ip sla statistics
```

### Commands to enter

The probe tests whether ISP1 really answers, not only whether the cable is up.

On COMPA_EDGE1:

```
configure terminal
ip sla 10
icmp-echo 198.51.100.5 source-interface Ethernet0/0
threshold 2000
timeout 2000
frequency 10
exit
ip sla schedule 10 life forever start-time now
end
```

### What you should see

The success count is at least 1 and rises with each 10-second run.

## Create the track object

Tie track 10 to the reachability of IP SLA 10. The track can take about 15 seconds to come up.

On COMPA_EDGE1:

```
show track
```

### Commands to enter

A route can follow a track object, but not a probe directly.

On COMPA_EDGE1:

```
configure terminal
track 10 ip sla 10 reachability
end
<!-- wait 15 -->
```

### What you should see

Track 10 is up.

## Add the primary route

Add the default route through 198.51.100.5 with track 10.

On COMPA_EDGE1:

```
show ip route 0.0.0.0
ping 192.0.2.1 source Loopback0
```

### Commands to enter

The router removes this route while track 10 is down.

On COMPA_EDGE1:

```
configure terminal
ip route 0.0.0.0 0.0.0.0 198.51.100.5 track 10
end
```

### What you should see

The default route is installed and the test address answers.

## Add the backup route

Add the default route through 10.100.0.2 with distance 250. It must stay out of the route table while the primary route is healthy.

On COMPA_EDGE1:

```
show ip route 0.0.0.0
show running-config | include ip route
```

### Commands to enter

The distance of 250 makes this route the second choice.

On COMPA_EDGE1:

```
configure terminal
ip route 0.0.0.0 0.0.0.0 10.100.0.2 250
end
```

### What you should see

Only the primary route is installed.

## Force a failover

Shut down Ethernet0/1 on ISP1 and wait about 15 seconds, so that the probe can fail. The interface on COMPA_EDGE1 can stay up, which is why the probe is needed.

On ISP1:

```
configure terminal
interface Ethernet0/1
shutdown
end
<!-- wait 15 -->
```

On ISP1:

```
show ip interface brief
```

On COMPA_EDGE1:

```
show track
show ip route 0.0.0.0
ping 192.0.2.1 source Loopback0
```

### What you should see

Track 10 is down, the default route uses 10.100.0.2, and the test address answers.

## Verify recovery

Enable the ISP1 interface again and wait about 20 seconds for the probe.

On ISP1:

```
configure terminal
interface Ethernet0/1
no shutdown
end
<!-- wait 20 -->
```

On ISP1:

```
show ip interface brief
```

On COMPA_EDGE1:

```
show track
show ip route 0.0.0.0
```

### What you should see

The primary route is back.
