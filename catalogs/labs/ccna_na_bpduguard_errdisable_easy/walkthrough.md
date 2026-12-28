# “My desk port died after I plugged in a small switch”

## See the problem for yourself

Start by pinging the gateway, which is the router IP PC1 uses to reach outside networks. When pings receive no answer, they take a few seconds to time out, so wait for the prompt to return before continuing.

On PC1:

```
ping -c 4 192.168.10.1
```

### What you should see

100% packet loss. None of the four pings received a reply.

### Why this matters

Always reproduce the failure before changing anything. When you run this check again later, it will prove that your fix worked.

## Test the PC that works

PC2 connects directly to SW1 and relies on the same default gateway.

On PC2:

```
ping -c 4 192.168.10.1
```

### What you should see

Four replies and 0% packet loss. Every packet made it through.

### Why this matters

SW1, the router, and the link between them are working properly. That isolates the issue to the path from PC1 through the unmanaged switch, DESK_SW, to SW1.

## Look for a port that was turned off

A switch can shut down one of its own ports when it detects traffic that violates its security rules. It labels that state “err-disabled”, short for “error-disabled”. Query SW1 to check for any disabled ports.

On SW1:

```
show interfaces status err-disabled
```

### What you should see

Et0/1, short for Ethernet0/1, appears in the list. This is the uplink port connecting to DESK_SW, and the listed reason is “bpduguard”.

### Why this matters

Nobody manually shut this port down, and the cable is fine. The switch disabled the interface automatically to protect the network, and the status output explains why.

## Find out why it happened

Inspect the interface configuration on that switch port.

On SW1:

```
show running-config interface Ethernet0/1
```

### What you should see

Notice two lines beginning with “spanning-tree”. One enables PortFast, and the other enables BPDU Guard.

### Why this matters

A switching loop forms when redundant cables connect switches together in a loop. Traffic can circulate endlessly around the loop until network bandwidth is completely exhausted. Switches exchange Bridge Protocol Data Units (BPDUs) to detect loops and block redundant paths. End-user PCs do not normally send BPDUs.

PortFast is meant for ports connected to end devices: it brings the port up immediately and skips the standard Spanning Tree listening and learning delays. Skipping that safety check is only safe when no switch is attached. BPDU Guard enforces this rule. If a BPDU arrives on a PortFast port, the switch assumes another switch was connected and immediately shuts the port down.

That is exactly what happened when someone plugged in DESK_SW. BPDU Guard triggered as designed.

## Set the port up for a switch

Since IT approved DESK_SW, this interface connects to a switch rather than a PC. Remove both PC-oriented Spanning Tree settings. Then issue “shutdown” followed by “no shutdown”. Although the port is already down, an err-disabled interface must be cycled administratively before it will recover.

On SW1:

```
configure terminal
interface Ethernet0/1
no spanning-tree bpduguard enable
no spanning-tree portfast
shutdown
no shutdown
end
```

### What you should see

The prompt transitions to SW1(config-if)# while configuring the port, then returns to SW1#. Within a few seconds, console messages beginning with % confirm that Ethernet0/1 has transitioned to up.

### Why this matters

If you only reset the port without removing BPDU Guard, the next incoming BPDU would trigger err-disable again immediately. Always remove the cause before clearing the error state.

In production networks, verify that any attached switch is authorized before disabling BPDU Guard. If it is unauthorized, disconnect the switch and leave BPDU Guard enabled.

## Check that the port stays on

Ask SW1 for its err-disabled ports once more.

On SW1:

```
show interfaces status err-disabled
```

### What you should see

The command returns an empty list, displaying only the prompt. That confirms no switch ports are in an err-disabled state.

### Why this matters

DESK_SW remains connected, but BPDU Guard is no longer monitoring this port. The switch now accepts incoming BPDUs, allowing the link to stay up.

## Prove that it’s fixed

Wait about 45 seconds before testing. Without PortFast, the port must complete Spanning Tree listening and learning states before forwarding traffic. Then repeat your initial ping check.

On PC1:

```
ping -c 4 192.168.10.1
```

### What you should see

Four replies and 0% packet loss. If the first attempt times out, wait a few more seconds and try again.

### Why this matters

The user only cares whether their computer can communicate. This ping tests the entire path, from PC1 through both switches to the router.
