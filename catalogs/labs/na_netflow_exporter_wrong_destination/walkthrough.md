# “The traffic reports never reach our collector”

## See the exporter on R1

Check where `R1`’s Flexible NetFlow exporter is sending summaries, both in live state and in the running configuration.

On R1:

```
show flow exporter
show running-config | section flow exporter
```

### How it works

(What a flow exporter does is explained in the lesson *Copying traffic and counting it*, and `| section` in “The new branch can’t reach head office”.)

- `show flow exporter` displays each exporter’s protocol, destination address, source address and interface, and UDP transport port (commonly `2055`).

### What you should see

From `show flow exporter`:

```text
Flow Exporter COLLECTOR:
  Description:              User defined
  Export protocol:          NetFlow Version 9
  Transport Configuration:
    Destination type:       IP
    Destination IP address: 10.70.100.250
    Source IP address:      10.70.100.1
    Source Interface:       Ethernet0/2
    Transport Protocol:     UDP
    Destination Port:       2055
    Source Port:            49503
    DSCP:                   0x0
    TTL:                    255
    Output Features:        Not Used
```

From `show running-config | section flow exporter`:

```text
flow exporter COLLECTOR
 destination 10.70.100.250
 source Ethernet0/2
 transport udp 2055
```

`R1` sends NetFlow Version 9 exports over UDP port `2055` from `Ethernet0/2` (`10.70.100.1`) to `10.70.100.250`.

### Why this matters

Because NetFlow exports travel over UDP without waiting for a reply, `R1` shows no error even when the destination address belongs to nothing.

## Find the collector address the lab uses

Check where `R1` sends its syslog messages as a quick clue to the collector’s address.

On R1:

```
show logging
```

### What you should see

Keeping only the key lines (inactive discriminator lines, console/monitor/buffer lines, and the long `Log Buffer` list are left out):

```text
Syslog logging: enabled (0 messages dropped, 2 messages rate-limited, 0 flushes, 0 overruns, xml disabled, filtering disabled)
    Trap logging: level informational, 162 message lines logged
        Logging to 10.70.100.50  (udp port 514, audit disabled,
              link up),
              16 message lines logged, 
              0 message lines rate-limited, 
              0 message lines dropped-by-MD, 
              xml disabled, sequence number disabled
              filtering disabled
        Logging Source-Interface:       VRF Name:
        Ethernet0/2                     
```

(`show logging` is explained in “The log server shows nothing from this router” and `Logging Source-Interface` in “COLLECTOR never sees any of R1’s messages”.)

`R1` is already sending syslog messages out `Ethernet0/2` to `10.70.100.50`, not `10.70.100.250`.

### Why this matters

Comparing telemetry destinations on the same router immediately raises `10.70.100.250` as the suspect, which you will confirm on `COLLECTOR` next.

## See the collector’s own address

Check the IP address directly on `COLLECTOR`’s network interface.

On COLLECTOR:

```
ip addr show eth0
```

### What you should see

```text
3331: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UNKNOWN qlen 1000
    link/ether 02:42:67:7e:20:00 brd ff:ff:ff:ff:ff:ff
    inet 10.70.100.50/24 scope global eth0
       valid_lft forever preferred_lft forever
    inet6 fe80::42:67ff:fe7e:2000/64 scope link 
       valid_lft forever preferred_lft forever
```

(`ip addr show` is explained in “I can print, but no websites open”.)

`COLLECTOR` uses `10.70.100.50/24`, confirming that `10.70.100.250` in the exporter is wrong.

### Why this matters

You have verified the cause from the receiving host itself rather than relying only on `R1`’s other settings.

## Set the exporter destination

Remove the wrong destination IP from exporter `COLLECTOR` and replace it with `10.70.100.50`.

On R1:

```
configure terminal
flow exporter COLLECTOR
no destination 10.70.100.250
destination 10.70.100.50
end
```

### How it works

- `flow exporter COLLECTOR` opens that exporter’s configuration mode (`R1(config-flow-exporter)#`).
- `no destination 10.70.100.250` clears the old address, and `destination 10.70.100.50` points exports at `COLLECTOR`.

### What you should see

The prompt returns to `R1#`, and `%SYS-5-CONFIG_I` confirms the configuration change.

### Why this matters

This changes only the destination IP while keeping `source Ethernet0/2`, `transport udp 2055`, and the monitor intact.

## Prove that it’s fixed

Check `show flow exporter` on `R1` again.

On R1:

```
show flow exporter
```

### What you should see

```text
Flow Exporter COLLECTOR:
  Description:              User defined
  Export protocol:          NetFlow Version 9
  Transport Configuration:
    Destination type:       IP
    Destination IP address: 10.70.100.50
    Source IP address:      10.70.100.1
    Source Interface:       Ethernet0/2
    Transport Protocol:     UDP
    Destination Port:       2055
    Source Port:            49426
    DSCP:                   0x0
    TTL:                    255
    Output Features:        Not Used
```

`Destination IP address` is now `10.70.100.50` (the ephemeral `Source Port` may differ each time). This lab does not run a collector capture tool on `COLLECTOR`, so this check confirms `R1`’s export destination matches `COLLECTOR`.

### Why this matters

`R1` now sends its NetFlow Version 9 summaries to `COLLECTOR`’s real address (`10.70.100.50`) on UDP port `2055`.
