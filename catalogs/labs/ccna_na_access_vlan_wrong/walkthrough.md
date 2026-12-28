# “My PC is plugged in, but nothing loads”

## See the problem for yourself

Start by pinging the gateway, which is the router IP the PC uses to reach outside networks. When pings get no answer, they take a few seconds to time out, so wait for the prompt before continuing.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

100% packet loss. None of the four pings received a reply.

### Why this matters

Always reproduce the problem before changing anything. When you run this same test at the end, it will prove that your fix worked.

## Check the PC’s own settings

Check the PC’s IP address and default route to ensure they were assigned properly.

On USER_PC:

```
ip addr show eth0
ip route
```

### What you should see

The address is 192.168.10.100/24 and the default route points to 192.168.10.1. Both settings are correct, so the PC itself is configured properly.

### Why this matters

Start troubleshooting at the device reporting the trouble. Once you confirm the PC is healthy, follow the cable to the next device on the path: the switch.

## Find the PC’s port on the switch

List the switch ports to see where USER_PC connects. SW1 has 32 ports, so piping through include keeps just the header and the first four ports. Do not put spaces around the second “|”. Look at the Name column to find the right device.

On SW1:

```
show interfaces status | include Port|Et0/
```

### What you should see

USER_PC connects to Et0/1, short for Ethernet0/1. Its Vlan column shows 99. You will check whether that is expected in the next step.

In this virtual lab, the switch reports “connected” for any enabled port, even without a physical cable. On real switches, that status confirms the cable is plugged in and the device at the other end is powered on.

### Why this matters

A switch identifies ports by interface name rather than who sits at the desk. Knowing the port is Et0/1 lets you check its settings and update the right interface.

## Check which VLAN the port is in

A VLAN (Virtual Local Area Network) divides a single physical switch into isolated networks. Display all VLANs on SW1 to see where Et0/1 belongs.

On SW1:

```
show vlan brief
```

### What you should see

Et0/1 appears beside VLAN 99, named MGMT. The user’s PC belongs in VLAN 10, named USERS, but that row has no switch ports assigned to it.

### Why this matters

Devices in different VLANs cannot talk directly through switch ports. Because the gateway at 192.168.10.1 sits in VLAN 10, a PC stranded in VLAN 99 cannot reach it.

## Move the port to the right VLAN

Enter configuration mode, select the PC’s interface, and assign it to VLAN 10. The end command returns you to privileged EXEC mode.

On SW1:

```
configure terminal
interface Ethernet0/1
switchport access vlan 10
end
```

### What you should see

The prompt changes to SW1(config-if)# while you edit the interface, then returns to SW1#. Any console message beginning with %SYS-5-CONFIG_I just confirms that the configuration changed, so you can safely ignore it.

### Why this matters

You are changing only one setting on one port. Focused changes are easy to verify and straightforward to undo.

## Prove that it’s fixed

Repeat the ping test from the first step.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

Four replies and 0% packet loss. Every packet made it through.

### Why this matters

The user cares that their computer works, not what the switch configuration looks like. Always test what the user would notice.
