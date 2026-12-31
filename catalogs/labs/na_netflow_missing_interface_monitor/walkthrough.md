# “The traffic report is empty even while the network is busy”

## See the flow monitor and the interface

Check which interfaces have a flow monitor attached, inspect `IPV4-MON`’s cache, and view `Ethernet0/2`’s settings on `R1`.

On R1:

```
show flow interface
show flow monitor IPV4-MON cache
show running-config interface Ethernet0/2
```

### How it works

(Flow records, exporters, and monitors are explained in the lesson *Copying traffic and counting it*, and `show running-config interface` in “Since I moved desks, nothing works”.)

- `show flow interface` lists each interface that has a flow monitor applied, along with the direction (`Input` or `Output`). Empty output means no interface has one attached.
- `show flow monitor IPV4-MON cache` displays the flows that monitor has collected so far.

### What you should see

`show flow interface` prints nothing and returns straight to `R1#`.

From `show flow monitor IPV4-MON cache`:

```text
% Flow Monitor: 'IPV4-MON' has no cache.
```

From `show running-config interface Ethernet0/2`:

```text
Building configuration...

Current configuration : 113 bytes
!
interface Ethernet0/2
 description to SW1 management/collector VLAN
 ip address 10.70.100.1 255.255.255.0
end
```

`Ethernet0/2` faces the management/collector VLAN, and it has no `ip flow monitor` line.

### Why this matters

A flow monitor does not allocate a cache or count a single packet until it is applied to an interface.

## Send traffic through the interface

Ping `R1`’s `Ethernet0/2` address (`10.70.100.1`) from `COLLECTOR` to confirm basic reachability across that link.

On COLLECTOR:

```
ping -c 4 10.70.100.1
```

### What you should see

```text
PING 10.70.100.1 (10.70.100.1): 56 data bytes
64 bytes from 10.70.100.1: seq=0 ttl=255 time=2.683 ms
64 bytes from 10.70.100.1: seq=1 ttl=255 time=2.330 ms
64 bytes from 10.70.100.1: seq=2 ttl=255 time=2.460 ms
64 bytes from 10.70.100.1: seq=3 ttl=255 time=2.628 ms

--- 10.70.100.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.330/2.525/2.683 ms
```

All four replies succeed, so traffic is flowing into `R1`’s `Ethernet0/2`.

### Why this matters

Reachability between `COLLECTOR` and `R1` works, confirming you can use this same ping to test the flow cache after attaching the monitor.

## Apply the monitor to the collector-facing interface

Attach `IPV4-MON` to `Ethernet0/2` in the `input` direction so `R1` records traffic entering from the management/collector VLAN.

On R1:

```
configure terminal
interface Ethernet0/2
ip flow monitor IPV4-MON input
end
```

### How it works

- `ip flow monitor IPV4-MON input` binds the existing `IPV4-MON` monitor to packets arriving on `Ethernet0/2`.

### What you should see

The prompt returns to `R1#`, and `%SYS-5-CONFIG_I` confirms the change.

### Why this matters

Attaching the monitor to `Ethernet0/2` tells `R1` which traffic to inspect without altering the monitor’s record or exporter.

## Prove that it’s fixed

Verify that `Ethernet0/2` now shows up under `show flow interface`, send the ping from `COLLECTOR` again, and check the flow cache on `R1`.

On R1:

```
show flow interface
```

On COLLECTOR:

```
ping -c 4 10.70.100.1
```

On R1:

```
show flow monitor IPV4-MON cache
```

### How it works

- In `show flow monitor IPV4-MON cache`, the top block summarizes cache size, `Current entries`, `Flows added`, `Flows aged`, and how long inactive (`15 secs`) or active (`1800 secs`) flows stay before timing out.
- The table below lists each tracked conversation with source/destination IP, transport ports, total bytes (`bytes long`), and packet count (`pkts long`).

### What you should see

From `show flow interface`:

```text
Interface Ethernet0/2
  FNF:  monitor:          IPV4-MON
        direction:        Input
        traffic(ip):      on
```

From `COLLECTOR`:

```text
PING 10.70.100.1 (10.70.100.1): 56 data bytes
64 bytes from 10.70.100.1: seq=0 ttl=255 time=2.675 ms
64 bytes from 10.70.100.1: seq=1 ttl=255 time=2.806 ms
64 bytes from 10.70.100.1: seq=2 ttl=255 time=2.920 ms
64 bytes from 10.70.100.1: seq=3 ttl=255 time=2.787 ms

--- 10.70.100.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.675/2.797/2.920 ms
```

From `show flow monitor IPV4-MON cache` (your counts, aged flows, and entries may vary slightly depending on timing):

```text
  Cache type:                               Normal
  Cache size:                                 4096
  Current entries:                               2
  High Watermark:                                2

  Flows added:                                   6
  Flows aged:                                    4
    - Active timeout      (  1800 secs)          0
    - Inactive timeout    (    15 secs)          4
    - Event aged                                 0
    - Watermark aged                             0
    - Emergency aged                             0

IPV4 SRC ADDR    IPV4 DST ADDR    TRNS SRC PORT  TRNS DST PORT            bytes long             pkts long
===============  ===============  =============  =============  ====================  ====================
10.70.100.50     10.70.100.1                  0            771                   108                     1
10.70.100.50     10.70.100.1                  0           2048                   336                     4
```

`IPV4-MON` now has an active cache and records inbound traffic from `10.70.100.50` to `10.70.100.1`, including the `4`-packet (`336`-byte) flow from your ping.

### Why this matters

Seeing live flows from your test ping confirms that applying `IPV4-MON` to `Ethernet0/2` fixed the empty report.
