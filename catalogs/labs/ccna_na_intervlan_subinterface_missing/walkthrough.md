# “I can’t reach the management tools”

## See the problem for yourself

The management tools run on MGMT_PC. Ask USER_PC to contact it. A ping without answers takes a few seconds to give up, so wait until the prompt comes back before you go on.

On USER_PC:

```
ping -c 4 192.168.99.100
```

### What you should see

100% packet loss. Nothing answered.

### Why this matters

You now have a test that fails. When the same test works, you’re done.

## Check the first stop

USER_PC is in VLAN 10 and MGMT_PC is in VLAN 99. A VLAN is a separate network inside the same switch. Devices in different VLANs can’t talk to each other directly, even when they’re plugged into the same switch.

Their traffic has to pass through a router. A PC sends all traffic for other networks to its gateway. For USER_PC, that’s router R1, at its address in VLAN 10.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

Four replies and 0% packet loss.

### Why this matters

USER_PC, its switch port and the cable from the switch to R1 all work. The problem is further along.

## Check from the other side

Now do the same test from MGMT_PC. Its gateway is the address of R1 in VLAN 99.

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

### What you should see

100% packet loss. MGMT_PC can’t reach its own gateway.

### Why this matters

You have made the search much smaller. The problem is in VLAN 99: either on the way from MGMT_PC to R1, or on R1 itself.

## Rule out the switch

Two things on SW1 have to be right for MGMT_PC: the VLAN of its own port, and the link to R1. In the first command, the part after “|” keeps only the lines you need. Don’t put spaces around the second “|”.

On SW1:

```
show interfaces status | include Port|Et0/
show interfaces trunk
```

### What you should see

In the first list, MGMT_PC is on Et0/2, short for Ethernet0/2, in VLAN 99, and Et0/0, the port to R1, says “trunk”. 

The second command prints several short blocks. Find the one with the heading “Vlans allowed on trunk”. Et0/0 has 10,20,99 there.

About once a minute, SW1 may print a line about a “duplex mismatch”. It comes from the virtual devices and has nothing to do with this problem. Ignore it, and press Enter if you want a clean prompt.

### Why this matters

A trunk is a link that carries several VLANs over one cable. SW1 does its part for VLAN 99, so only R1 is left.

## Look at the router’s addresses

R1 has one cable to the switch, on Ethernet0/0. It splits that port into one part for each VLAN, called a subinterface. List them.

On R1:

```
show ip interface brief | include Interface|Ethernet0/0
```

### What you should see

Ethernet0/0.10 has 192.168.10.1 and Ethernet0/0.20 has 192.168.20.1. There is no line for VLAN 99, and nothing has the address 192.168.99.1.

### Why this matters

This is the cause, and it breaks both directions. A router knows the networks that it has an address in. R1 has no address in VLAN 99, so when USER_PC’s traffic arrives, R1 doesn’t know where to send it. MGMT_PC is stuck too: its gateway should be 192.168.99.1, and no device has that address.

## See how a working one is set up

The subinterface for VLAN 10 works, so use it as your example.

On R1:

```
show running-config interface Ethernet0/0.10
```

### What you should see

Two lines matter. “encapsulation dot1Q 10” says that this part handles VLAN 10. SW1 adds a small label with the VLAN number to the traffic, called a tag, and R1 reads it. “ip address 192.168.10.1 255.255.255.0” is the gateway address for that VLAN.

### Why this matters

Copying a pattern that works on the same device is quicker and safer than writing the settings from memory.

## Add the missing subinterface

Create the same thing for VLAN 99. If you type the name of a subinterface that doesn’t exist yet, the router creates it. So check the number before you press Enter: it’s 0/0.99.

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

The prompt changes to R1(config-subif)# while you are on the subinterface, then returns to R1#. A line that starts with %SYS-5-CONFIG_I only says that someone changed the configuration. You can ignore it.

### Why this matters

The order counts. Type the “encapsulation” line before the “ip address” line. The router refuses an address on a subinterface that has no VLAN yet.

## Check the router again

Use the same list as before.

On R1:

```
show ip interface brief | include Interface|Ethernet0/0
```

### What you should see

Ethernet0/0.99 is in the list with 192.168.99.1, and says “up” twice.

### Why this matters

Check the change itself before you test the PCs. If the ping still fails, you know that this part is right.

## Prove that it’s fixed

Run the test you started with.

On USER_PC:

```
ping -c 4 192.168.99.100
```

### What you should see

Replies from 192.168.99.100. The first one may be missing while the devices find each other.

### Why this matters

This is what the user was trying to do. The ping goes through both VLANs and the router, so it tests the whole path.
