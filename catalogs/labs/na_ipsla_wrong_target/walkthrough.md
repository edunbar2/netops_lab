# “The route we added never shows up”

## See the track is down

Check the tracked object and the IP SLA operation behind it on `R1`.

On R1:

```
show track 10
show ip sla configuration 10
```

### How it works

(How IP SLA probes, tracked objects, and conditional static routes link together is explained in the lesson *How a router tests a path*. `show track` for interface tracking is explained in “The primary gateway stays active when its core link drops”.)

- For an IP SLA track object, `show track 10` shows which operation number it watches (`IP SLA 10 reachability`), whether the target answered (`Reachability is Up` or `Down`), the `Latest operation return code` (`Timeout` when no reply comes back, `OK` when it succeeds), and `Tracked by:` (`Static IP Routing 0` means a static route depends on this object).
- `show ip sla configuration 10` shows how operation `10` is defined and scheduled:
  - `Type of operation to perform: icmp-echo` means it sends ICMP echo requests (pings).
  - `Target address/Source interface` shows the destination IP it probes and the outgoing interface it sends from.
  - `Operation frequency (seconds)` is how often the probe runs.
  - `Life (seconds): Forever` and `Status of entry (SNMP RowStatus): Active` confirm the probe is scheduled and running.

### What you should see

From `show track 10`:

```text
Track 10
  IP SLA 10 reachability
  Reachability is Down
    1 change, last change 00:01:29
  Latest operation return code: Timeout
  Tracked by:
    Static IP Routing 0
```

From `show ip sla configuration 10`:

```text
IP SLAs Infrastructure Engine-III
Entry number: 10
Owner: 
Tag: 
Operation timeout (milliseconds): 5000
Type of operation to perform: icmp-echo
Target address/Source interface: 10.70.30.250/Ethernet0/1
Type Of Service parameter: 0x0
Request size (ARR data portion): 28
Data pattern: 0xABCDABCD
Verify data: No
Vrf Name: 
Do not fragment: No
Schedule:
   Operation frequency (seconds): 10  (not considered if randomly scheduled)
   Next Scheduled Start Time: Start Time already passed
   Group Scheduled : FALSE
   Randomly Scheduled : FALSE
   Life (seconds): Forever
   Entry Ageout (seconds): never
   Recurring (Starting Everyday): FALSE
   Status of entry (SNMP RowStatus): Active
Threshold (milliseconds): 5000
Distribution Statistics:
   Number of statistic hours kept: 2
   Number of statistic distribution buckets kept: 1
   Statistic distribution interval (milliseconds): 20
Enhanced History:
History Statistics:
   Number of history Lives kept: 0
   Number of history Buckets kept: 15
   History Filter Type: None
```

Track `10` is `Down` with `Latest operation return code: Timeout`, and a static route depends on it (`Static IP Routing 0`). IP SLA `10` is active and scheduled, and it is probing `10.70.30.250` from `Ethernet0/1`.

### Why this matters

Because the probe is active and scheduled, a `Timeout` points to the target address or the path to it rather than a missing schedule.

## Check the route that depends on it

Look up `10.70.30.0/24` in `R1`’s routing table.

On R1:

```
show ip route 10.70.30.0
```

### What you should see

```text
Routing entry for 10.70.30.0/24
  Known via "ospf 10", distance 110, metric 20, type intra area
  Last update from 10.70.13.2 on Ethernet0/1, 00:00:51 ago
  Routing Descriptor Blocks:
  * 10.70.13.2, from 3.3.3.3, 00:00:51 ago, via Ethernet0/1
      Route metric is 20, traffic share count is 1
```

(`show ip route <network>` and administrative distance are explained in “Why does our traffic use the slow backup link?”.)

Before the fix, track `10` is down, so the tracked static route is not installed and `10.70.30.0/24` is known only through OSPF (`distance 110`, `metric 20`, via `10.70.13.2` on `Ethernet0/1`).

### Why this matters

OSPF hides the outage for reachability, which makes it easy to miss that the preferred tracked static route has been withdrawn.

## See the probe target’s own address

Check the IP address configured on `PROBE_TARGET`.

On PROBE_TARGET:

```
ip addr show eth0
```

### What you should see

(`ip addr show` is explained in “I can print, but no websites open”.)

```text
3370: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UNKNOWN qlen 1000
    link/ether 02:42:59:e7:1b:00 brd ff:ff:ff:ff:ff:ff
    inet 10.70.30.100/24 scope global eth0
       valid_lft forever preferred_lft forever
    inet6 fe80::42:59ff:fee7:1b00/64 scope link 
       valid_lft forever preferred_lft forever
```

`PROBE_TARGET`’s address is `10.70.30.100/24`, not `10.70.30.250`.

### Why this matters

IP SLA `10` is probing an address that does not belong to `PROBE_TARGET`, which is why every echo times out.

## Probe the right target from R1

Test reaching `10.70.30.100` from `R1` using `Ethernet0/1` as the source interface, matching the IP SLA probe.

On R1:

```
ping 10.70.30.100 source Ethernet0/1
```

### How it works

- Adding `source Ethernet0/1` sends the ping using `Ethernet0/1`’s IP address (`10.70.13.1`) as the source, matching what IP SLA `10` does. (Using `ping` with `size` and `repeat` is explained in “My monitoring PC sees almost nothing”.)

### What you should see

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.70.30.100, timeout is 2 seconds:
Packet sent with a source address of 10.70.13.1 
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 2/2/2 ms
```

All five replies come back (`100 percent (5/5)`).

### Why this matters

This confirms the path and return routing to `10.70.30.100` already work when probed from `Ethernet0/1`.

## Fix the IP SLA target

Replace IP SLA `10` on `R1` so it probes `10.70.30.100` from `Ethernet0/1` every 10 seconds, then schedule it to run forever starting now. Wait about 70 seconds after returning to `R1#` before checking.

On R1:

```
configure terminal
no ip sla 10
ip sla 10
icmp-echo 10.70.30.100 source-interface Ethernet0/1
frequency 10
exit
ip sla schedule 10 life forever start-time now
end
<!-- wait 70 -->
```

### How it works

- `no ip sla 10` removes the existing entry (and its schedule) because IOS does not let you rewrite the operation type and target of an active scheduled entry in place.
- `ip sla 10` opens configuration for operation `10`.
- `icmp-echo 10.70.30.100 source-interface Ethernet0/1` sets the ICMP echo target and source interface.
- `frequency 10` sends a probe every 10 seconds.
- `exit` returns to global configuration, where `ip sla schedule 10 life forever start-time now` starts the probe and keeps it running indefinitely.

### What you should see

The prompt returns to `R1#`. Wait about 70 seconds before running the next commands so the probe runs and the track and routing table settle.

### Why this matters

Removing, recreating, and rescheduling operation `10` fixes the target while keeping track `10` linked to the same IP SLA number.

## Prove that it’s fixed

Check track `10`, IP SLA `10`’s configuration, and the route to `10.70.30.0/24` on `R1`.

On R1:

```
show track 10
show ip sla configuration 10
show ip route 10.70.30.0
```

### What you should see

After waiting on `R1`, these messages appear by themselves (your timestamps will differ):

```text
*Dec 31 15:05:46.409: %SYS-5-CONFIG_I: Configured from console by console
R1#
*Dec 31 15:05:49.801: %TRACK-6-STATE: 10 ip sla 10 reachability Down -> Up
```

`%TRACK-6-STATE` reports that track `10` moved from `Down` to `Up`.

From `show track 10`:

```text
Track 10
  IP SLA 10 reachability
  Reachability is Up
    2 changes, last change 00:01:07
  Latest operation return code: OK
  Latest RTT (millisecs) 2
  Tracked by:
    Static IP Routing 0
```

From `show ip sla configuration 10`:

```text
IP SLAs Infrastructure Engine-III
Entry number: 10
Owner: 
Tag: 
Operation timeout (milliseconds): 5000
Type of operation to perform: icmp-echo
Target address/Source interface: 10.70.30.100/Ethernet0/1
Type Of Service parameter: 0x0
Request size (ARR data portion): 28
Data pattern: 0xABCDABCD
Verify data: No
Vrf Name: 
Do not fragment: No
Schedule:
   Operation frequency (seconds): 10  (not considered if randomly scheduled)
   Next Scheduled Start Time: Start Time already passed
   Group Scheduled : FALSE
   Randomly Scheduled : FALSE
   Life (seconds): Forever
   Entry Ageout (seconds): never
   Recurring (Starting Everyday): FALSE
   Status of entry (SNMP RowStatus): Active
Threshold (milliseconds): 5000
Distribution Statistics:
   Number of statistic hours kept: 2
   Number of statistic distribution buckets kept: 1
   Statistic distribution interval (milliseconds): 20
Enhanced History:
History Statistics:
   Number of history Lives kept: 0
   Number of history Buckets kept: 15
   History Filter Type: None
```

From `show ip route 10.70.30.0`:

```text
Routing entry for 10.70.30.0/24
  Known via "static", distance 1, metric 0
  Routing Descriptor Blocks:
  * 10.70.13.2
      Route metric is 0, traffic share count is 1
```

Track `10` is `Up` with `Latest operation return code: OK` (`Latest RTT (millisecs) 2`), IP SLA `10` probes `10.70.30.100/Ethernet0/1` and is `Active`, and the static route (`distance 1`) is back in the table for `10.70.30.0/24`, replacing OSPF (`distance 110`).

### Why this matters

Now that the probe reaches the real host, track `10` stays `Up` during normal operation and keeps the preferred static route installed—so it will withdraw only if the path genuinely fails.
