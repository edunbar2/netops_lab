# CCNP Guided Build: Flexible NetFlow Monitor and Export

## Check the traffic path

Ping COLLECTOR from APP_HOST. The request enters R1 on Ethernet0/0 and the reply enters on Ethernet0/2. Right after the lab is built, the network can still be starting. If the ping fails, wait a minute and repeat it.

On APP_HOST:

```
ping -c 4 10.70.100.50
```

On R1:

```
show flow monitor
```

### What you should see

The ping works and no flow monitor exists.

## Create the flow record

Add the five match fields first, then collect the byte and packet counters.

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

Set the destination, source interface and UDP port. Using `Ethernet0/2` as the source sends export packets from `10.70.100.1`, the interface facing `COLLECTOR`.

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

Create IPV4-MON and attach the record and the exporter.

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

The monitor lists both parts.

## Apply the monitor

Apply it inbound on Ethernet0/0 and Ethernet0/2, so that you see both directions of a conversation.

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

Ping COLLECTOR from APP_HOST again, then read the cache within 15 seconds. That is the default inactive timeout for a Flexible NetFlow cache; after that, idle flows expire and leave the cache.

On APP_HOST:

```
ping -c 4 10.70.100.50
```

On R1:

```
show flow monitor IPV4-MON cache
```

### How it works

ICMP (`ping`) does not use TCP or UDP ports, so protocol appears as `1` and IOS encodes ICMP type/code information in the port fields rather than leaving them blank.

### What you should see

Both directions of the ping (`10.70.20.100` to `10.70.100.50` and the reverse) are in the cache.

## Check the export

Wait for the flows to expire (about 15 seconds), then check the exporter statistics. R1 exports flows over UDP, so it sends packets even though `COLLECTOR` is not running a NetFlow listener in this lab.

On R1:

```
show flow exporter COLLECTOR statistics
```

### What you should see

The exporter counts `Successfully sent:` packets above zero with no errors.
