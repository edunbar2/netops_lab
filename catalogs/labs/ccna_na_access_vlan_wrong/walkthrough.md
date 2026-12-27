# “My PC is plugged in, but nothing loads”

## See the problem for yourself

Ask the PC to contact its gateway, the router address it uses to leave its own network. A ping without answers takes a few seconds to give up, so wait until the prompt comes back before you go on.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

100% packet loss. Nothing answered.

### Why this matters

Always repeat the failure before you fix it. Later, the same test proves that your fix worked.

## Check the PC’s own settings

Look at the PC’s address and default route.

On USER_PC:

```
ip addr show eth0
ip route
```

### What you should see

The address is 192.168.10.100/24 and the default route points to 192.168.10.1. Both are right, so the PC is not the problem.

### Why this matters

Start at the device with the symptom. Once you know that the PC is fine, move on to the next device on the path, the switch.

## Find the PC’s port on the switch

List the ports on SW1. The switch has 32 ports, so the part after “|” keeps only the heading and the first four. Don’t put spaces around the second “|”. The Name column says what each one connects to.

On SW1:

```
show interfaces status | include Port|Et0/
```

### What you should see

USER_PC is on Et0/1, short for Ethernet0/1. Its Vlan column says 99. In the next step, you’ll find out whether that’s right.

This virtual switch says “connected” for every port that is turned on, even without a cable. On a real switch, that word tells you that the cable and the device at the other end work.

About once a minute, SW1 may print a line about a “duplex mismatch”. It comes from the virtual devices and has nothing to do with this problem. Ignore it, and press Enter if you want a clean prompt.

### Why this matters

A switch knows its ports by name, not by who uses them. With the name Et0/1, you can look up the port’s settings, and later change the right one.

## Check which VLAN the port is in

A VLAN splits one switch into separate networks. List them and find Et0/1.

On SW1:

```
show vlan brief
```

### What you should see

Et0/1 is listed next to VLAN 99, MGMT. The user’s PC belongs in VLAN 10, USERS, and that row has no ports.

### Why this matters

Devices in different VLANs can’t talk directly. The gateway 192.168.10.1 is in VLAN 10, so a PC in VLAN 99 can’t reach it.

## Move the port to the right VLAN

Enter configuration mode, choose the PC’s port, and assign it to VLAN 10. The last line takes you back out.

On SW1:

```
configure terminal
interface Ethernet0/1
switchport access vlan 10
end
```

### What you should see

The prompt changes to SW1(config-if)# while you are on the port, then returns to SW1#. A line that starts with %SYS-5-CONFIG_I only says that someone changed the configuration. You can ignore it.

### Why this matters

You are changing one setting on one port. Small changes are easy to check and easy to undo.

## Prove that it’s fixed

Run the same test you started with.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

Four replies and 0% packet loss.

### Why this matters

The user cares that their PC works, not that the switch looks right. Test what they would notice.
