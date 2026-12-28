# “I can’t reach the management tools”

## See the problem for yourself

The management tools run on MGMT_PC, so test whether USER_PC can reach it. When pings get no response, they take a few seconds to time out, so wait for the prompt to return before continuing.

On USER_PC:

```
ping -c 4 192.168.99.100
```

### What you should see

100% packet loss. None of the four pings received a reply.

### Why this matters

You now have a test that fails. Once this same ping succeeds, you know the problem is resolved.

## Check the first stop

USER_PC is in VLAN 10 while MGMT_PC is in VLAN 99. Because a VLAN creates an isolated network inside the switch, devices in different VLANs cannot communicate directly, even when plugged into the same switch.

Their traffic must cross a router instead. Computers send traffic destined for other networks to their default gateway. For USER_PC, that is router R1’s address in VLAN 10.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

Four replies and 0% packet loss. Every packet made it through.

### Why this matters

USER_PC, its switch port, and the link to R1 are all working fine. The issue lies further along the path.

## Check from the other side

Now run the equivalent test from MGMT_PC. Its default gateway is R1’s address in VLAN 99.

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

### What you should see

100% packet loss. MGMT_PC cannot reach its own gateway.

### Why this matters

This narrows your search considerably. The issue is isolated to VLAN 99, either along the path from MGMT_PC to R1, or on R1 itself.

## Rule out the switch

Two things on SW1 must be correct for MGMT_PC: its access port assignment and the trunk link to R1. In the first command, piping through include filters out unneeded ports, but be careful not to put spaces around the second “|”.

On SW1:

```
show interfaces status | include Port|Et0/
show interfaces trunk
```

### What you should see

The first command confirms MGMT_PC is on Et0/2, short for Ethernet0/2, in VLAN 99, while Et0/0 connects to R1 as a trunk.

The second command prints several short blocks. Find the one with the heading “Vlans allowed on trunk” and verify that Et0/0 lists 10,20,99.

### Why this matters

A trunk is a link that carries several VLANs over one cable. SW1 does its part for VLAN 99, so only R1 is left.

## Look at the router’s addresses

R1 connects to the switch through a single cable on Ethernet0/0. It splits that interface into logical parts called subinterfaces, one for each VLAN. List them to check R1’s configuration.

On R1:

```
show ip interface brief | include Interface|Ethernet0/0
```

### What you should see

Ethernet0/0.10 has 192.168.10.1 and Ethernet0/0.20 has 192.168.20.1. There is no line for VLAN 99, and nothing has the address 192.168.99.1.

### Why this matters

This is the cause, and it breaks communication in both directions. Routers only know how to reach networks they have an address in. R1 has no address in VLAN 99, so when USER_PC’s traffic arrives, R1 doesn’t know where to send it. MGMT_PC is stuck too, because its gateway at 192.168.99.1 does not exist on any interface.

## See how a working one is set up

The subinterface for VLAN 10 works, so use its configuration as your example.

On R1:

```
show running-config interface Ethernet0/0.10
```

### What you should see

Two lines matter here. The command “encapsulation dot1Q 10” tells the router that this subinterface handles VLAN 10 traffic. SW1 tags that traffic with the VLAN number, and R1 uses the tag to direct packets to the right subinterface. The line “ip address 192.168.10.1 255.255.255.0” sets the gateway address for that VLAN.

### Why this matters

Following a working pattern from the same device is faster and safer than typing configuration commands from memory.

## Add the missing subinterface

Create the matching subinterface for VLAN 99. When you configure an interface name that does not exist yet, the router creates it automatically. Check the interface number carefully before pressing Enter: it should be 0/0.99.

On R1:

```
configure terminal
interface Ethernet0/0.99
description VLAN 99 management
encapsulation dot1Q 99
ip address 192.168.99.1 255.255.255.0
end
```

### What you should see

The prompt changes to R1(config-subif)# while you configure the subinterface, then returns to R1#. Any console message beginning with %SYS-5-CONFIG_I simply notes the configuration update and can be ignored.

### Why this matters

Command order is critical here. Enter the “encapsulation” command before the “ip address” command, because Cisco IOS refuses an IP address on a subinterface that has no VLAN assigned.

## Check the router again

Run the same interface summary command again to verify your new subinterface.

On R1:

```
show ip interface brief | include Interface|Ethernet0/0
```

### What you should see

Ethernet0/0.99 appears in the list with 192.168.99.1, and shows “up” in both status columns.

### Why this matters

Check the change itself on the device before you retest the PCs. If the ping still fails, you know the router configuration is already verified.

## Prove that it’s fixed

Return to USER_PC and run the original ping test again.

On USER_PC:

```
ping -c 4 192.168.99.100
```

### What you should see

Replies from 192.168.99.100. The first ping may drop while ARP resolves the addresses along the way.

### Why this matters

This tests what the user needed in the first place. The ping traverses both VLANs and the router, confirming the entire inter-VLAN path is working.
