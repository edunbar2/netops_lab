# “The monitoring page says the router is down”

## Read the community strings the router has

Check which SNMP community string is configured on EDGE.

On EDGE:

```
show snmp community
show running-config | include snmp-server community
```

### How it works

**SNMP** (Simple Network Management Protocol) lets a network monitoring system keep track of routers, switches, and other devices from one place. Instead of logging into every device by hand, the monitoring server asks each device for health and traffic details—such as whether ports are up, how busy links are, CPU and memory use, or error counts—and draws graphs or raises alerts when something looks wrong.

Devices run an **SNMP agent** that answers those requests and can also send alerts (**traps**) when important events happen. On SNMPv1 and SNMPv2c, a **community string** acts like a shared password between the monitoring server and the device. It must match exactly, including capital letters. `RO` means read-only (the server may read values, not change them).

- `show snmp community` lists each configured community string and its settings.

### What you should see

From `show snmp community`:

```text
Community name: WRONGRO
Community Index: WRONGRO
Community SecurityName: WRONGRO
storage-type: nonvolatile	 active
```

From `show running-config | include snmp-server community`:

```text
snmp-server community WRONGRO RO
```

EDGE is expecting `WRONGRO`, not the `LABRO` string the monitoring system uses.

### Why this matters

When the community string does not match, the monitoring server gets no answer and may show a healthy router as down.

## Put the right community in place

Remove `WRONGRO` and add the expected read-only community string, `LABRO`.

On EDGE:

```
configure terminal
no snmp-server community WRONGRO
snmp-server community LABRO RO
end
```

### How it works

These two commands replace the old community string with `LABRO` using `RO` (read-only) access.

### What you should see

The prompt returns to `EDGE#`, followed by two log messages (your timestamps will differ):

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#no snmp-server community WRONGRO
EDGE(config)#snmp-server community LABRO RO
EDGE(config)#end
*Dec 29 01:24:14.708: %SNMP-5-WARMSTART: SNMP agent on host EDGE is undergoing a warm start
*Dec 29 01:24:15.611: %SYS-5-CONFIG_I: Configured from console by console
```

### Why this matters

Removing `WRONGRO` ensures only the expected `LABRO` string can query EDGE, and `RO` keeps monitoring read-only.

## Prove that it's fixed

Check both the running configuration line and `show snmp community`.

On EDGE:

```
show running-config | include snmp-server community
show snmp community
```

### What you should see

From `show running-config | include snmp-server community`:

```text
snmp-server community LABRO RO
```

A log line may print on the same line as this output. Look for `snmp-server community LABRO RO` anywhere in it.

From `show snmp community`:

```text
Community name: LABRO
Community Index: LABRO
Community SecurityName: LABRO
storage-type: nonvolatile	 active
```

`WRONGRO` is gone and `LABRO` is active.

### Why this matters

Confirming `LABRO` in both outputs proves EDGE now matches the monitoring server’s read-only community string so monitoring can resume.
