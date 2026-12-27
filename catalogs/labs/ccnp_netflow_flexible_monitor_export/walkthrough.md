# CCNP Guided Build: Flexible NetFlow Monitor and Export

## Check the traffic path

Ping COLLECTOR from APP_HOST. The request enters R1 on Ethernet0/0 and the reply enters on Ethernet0/2.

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

### What you should see

The record lists five key fields and two counters.

## Create the exporter

Set the destination, source interface and UDP port.

On R1:

```
show flow exporter COLLECTOR
```

### What you should see

The exporter shows 10.70.100.50, Ethernet0/2 and port 2055.

## Create the monitor

Create IPV4-MON and attach the record and the exporter.

On R1:

```
show flow monitor IPV4-MON
```

### What you should see

The monitor lists both parts.

## Apply the monitor

Apply it inbound on Ethernet0/0 and Ethernet0/2, so that you see both directions of a conversation.

On R1:

```
show flow interface
```

### What you should see

Both interfaces show the monitor in the input direction.

## Generate and read flows

Ping COLLECTOR from APP_HOST again, then read the cache.

On APP_HOST:

```
ping -c 4 10.70.100.50
```

On R1:

```
show flow monitor IPV4-MON cache
```

### What you should see

Both directions of the ping are in the cache.

## Check the export

Wait for the flows to expire, then check the exporter statistics. On COLLECTOR, tcpdump can show the packets if it is installed.

On R1:

```
show flow exporter COLLECTOR statistics
```

On COLLECTOR:

```
tcpdump -ni eth0 udp port 2055
```

### What you should see

The exporter counts sent packets.
