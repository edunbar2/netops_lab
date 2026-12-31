# CCNP Guided Build: Flexible NetFlow Monitor and Export

## Check the traffic path

Ping `COLLECTOR` (`10.70.100.50`) from `APP_HOST` (`10.70.20.100`). The request enters `R1` on `Ethernet0/0` (from `R2`) and the reply enters on `Ethernet0/2`. Right after the lab is built, the network can still be starting. If the ping fails, wait a minute and repeat it. Then run `show flow monitor` on `R1` to confirm your starting point.

On APP_HOST:

```
<!-- wait 60 -->
ping -c 4 10.70.100.50
```

On R1:

```
show flow monitor
```

### What you should see

The ping succeeds and no flow monitor exists yet on `R1`.

### Why this matters

Testing reachability first proves traffic crosses `R1`, so if the NetFlow cache stays empty later you know the network itself is not the problem.

## Create the flow record

Create the flow record `IPV4-FLOW` on `R1` with the five standard match fields (source IPv4 address, destination IPv4 address, IPv4 protocol, source port, and destination port) plus byte and packet counters. Then check it with `show flow record IPV4-FLOW`.

On R1:

```
show flow record IPV4-FLOW
```

### How it works

- `match` lines are **key fields**: together they define what counts as one unique flow (conversation).
- `collect` lines are **non-key fields**: extra values tracked for each flow, here byte and packet counts.
- `long` asks for 64-bit counters instead of 32-bit counters so busy links don’t wrap around as quickly.

### Commands to enter

The match lines decide what makes one flow different from another. The collect lines say what to count.

On R1:

```
configure terminal
flow record IPV4-FLOW
match ipv4 source address
match ipv4 destination address
match ipv4 protocol
match transport source-port
match transport destination-port
collect counter bytes long
collect counter packets long
end
```

### What you should see

The record lists five key fields and two counters.

## Create the exporter

Create the exporter `COLLECTOR` on `R1` with destination `10.70.100.50` (`COLLECTOR`), source interface `Ethernet0/2`, and transport `udp 2055` (the standard NetFlow port). Using `Ethernet0/2` as the source keeps export packets coming from `10.70.100.1`, the interface facing `COLLECTOR`, instead of changing if routing shifts. Then check it with `show flow exporter COLLECTOR`.

On R1:

```
show flow exporter COLLECTOR
```

### Commands to enter

The exporter says where R1 sends its flow data.

On R1:

```
configure terminal
flow exporter COLLECTOR
destination 10.70.100.50
source Ethernet0/2
transport udp 2055
end
```

### What you should see

The exporter shows 10.70.100.50, Ethernet0/2 and port 2055.

## Create the monitor

Create the flow monitor `IPV4-MON` on `R1`, attach the record (`IPV4-FLOW`) and the exporter (`COLLECTOR`), and then inspect it with `show flow monitor IPV4-MON`.

On R1:

```
show flow monitor IPV4-MON
```

### Commands to enter

The monitor joins the record and the exporter and holds the flow cache.

On R1:

```
configure terminal
flow monitor IPV4-MON
record IPV4-FLOW
exporter COLLECTOR
end
```

### What you should see

The monitor lists both parts (`IPV4-FLOW` and `COLLECTOR`).

### Why this matters

The monitor holds the in-memory flow cache that groups matching packets into conversations before exporting summaries to the collector.

## Apply the monitor

Apply `IPV4-MON` inbound (`input`) on both `Ethernet0/0` and `Ethernet0/2` on `R1`, then check with `show flow interface`. Applying `input` on both links captures requests arriving from `APP_HOST` (`Ethernet0/0`) and replies arriving from `COLLECTOR` (`Ethernet0/2`), without configuring both directions on one interface.

On R1:

```
show flow interface
```

### Commands to enter

Nothing is counted until the monitor is on an interface.

On R1:

```
configure terminal
interface Ethernet0/0
ip flow monitor IPV4-MON input
interface Ethernet0/2
ip flow monitor IPV4-MON input
end
```

### What you should see

Both interfaces show the monitor in the input direction.

## Generate and read flows

Open `R1`’s console first so you can inspect the cache right away. Ping `COLLECTOR` (`10.70.100.50`) from `APP_HOST` again, then read the cache on `R1` within 15 seconds. That is the default inactive timeout for a Flexible NetFlow cache; after that, idle flows expire and leave the cache.

On APP_HOST:

```
ping -c 4 10.70.100.50
```

On R1:

```
show flow monitor IPV4-MON cache
<!-- wait 15 -->
```

### How it works

ICMP (`ping`) does not use TCP or UDP ports, so protocol appears as `1` and IOS encodes ICMP type/code information in the port fields rather than leaving them blank.

### What you should see

Both directions of the ping (`APP_HOST` `10.70.20.100` to `COLLECTOR` `10.70.100.50`, and the reverse) are in the cache.

## Check the export

Wait about 15 seconds for the flows to expire from the cache, then check the exporter statistics on `R1`. Because NetFlow exports over UDP, `R1` sends packets even though `COLLECTOR` is not running a NetFlow listener in this lab. If the count is still `0`, wait another 10 to 15 seconds and repeat the command.

On R1:

```
show flow exporter COLLECTOR statistics
```

### What you should see

The exporter counts `Successfully sent:` packets above zero with no errors.

### Why this matters

Non-zero sent packets prove the whole chain works together: the record tracks conversations, the monitor captures them on both interfaces, and the exporter ships summaries to `COLLECTOR`.
