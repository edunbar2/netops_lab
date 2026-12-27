# “Nobody on this floor can reach other departments”

## See the problem for yourself

The two PCs belong to different departments. Ask USER_PC to contact MGMT_PC. A ping without answers takes a few seconds to give up, so wait until the prompt comes back before you go on.

On USER_PC:

```
ping -c 4 192.168.99.100
```

### What you should see

100% packet loss. Nothing answered.

### Why this matters

You now have a test that fails. When the same test works, you’re done.

## Find out how far each PC gets

To reach another network, a PC first sends its traffic to its gateway. That’s the router R1, which has one address in each VLAN. Check whether each PC gets that far.

On USER_PC:

```
ping -c 4 192.168.10.1
```

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

### What you should see

100% packet loss on both PCs. Neither one reaches its own gateway.

### Why this matters

Two PCs rarely break at the same moment. When several users fail together, look for something they share. Here that’s the switch SW1, the router R1 and the cable between them.

## Look at the ports on the switch

List the first four ports on SW1. The part after “|” keeps only the lines you need. The Name column says what each port connects to.

On SW1:

```
show interfaces status | include Port|Et0/
```

### What you should see

USER_PC is on Et0/1 in VLAN 10, and MGMT_PC is on Et0/2 in VLAN 99. Both are right.

Now look at Et0/0, the port to R1. Its Vlan column says 10. For a port that carries several VLANs, it should say “trunk”.

### Why this matters

An access port belongs to one VLAN and is meant for a single device, such as a PC. A trunk carries many VLANs over one cable. R1 needs a trunk, because it’s the gateway for all of them.

## Make sure that there is no trunk

Ask the switch for its list of trunks.

On SW1:

```
show interfaces trunk
```

### What you should see

Nothing. The prompt comes straight back, because SW1 has no trunks at all.

### Why this matters

This confirms what you saw in the port list. An empty answer is still an answer.

## Check what the router expects

Before you change the switch, see how the other end of the cable is set up.

On R1:

```
show ip interface brief | include Interface|Ethernet0/0
```

### What you should see

Ethernet0/0 is listed four times: once by itself, and once each with .10, .20 and .99 at the end. Each of those three has the gateway address of one VLAN.

### Why this matters

These parts of a port are called subinterfaces. R1 uses one per VLAN and tells them apart by a tag, a small label with the VLAN number on each piece of traffic. Only a trunk adds those tags. SW1 sends its traffic without them, so R1 ignores it.

## Turn the port into a trunk

Choose the port to R1 and change it. The first “switchport” line picks the standard way to write tags, called 802.1Q or dot1q. The second makes the port a trunk. The third lists the VLANs that may use it.

On SW1:

```
configure terminal
interface Ethernet0/0
switchport trunk encapsulation dot1q
switchport mode trunk
switchport trunk allowed vlan 10,20,99
end
```

### What you should see

The prompt changes to SW1(config-if)# while you are on the port, then returns to SW1#. You can ignore lines that start with % and say that something changed state or was configured.

### Why this matters

The order counts. This switch refuses to make a port a trunk until you have chosen how it writes its tags.

## Check the new trunk

Ask for the list of trunks again.

On SW1:

```
show interfaces trunk
```

### What you should see

Et0/0 is listed with the status “trunking”, and VLANs 10, 20 and 99 are allowed on it.

### Why this matters

Check the change itself before you test the PCs. If the ping still fails, you know that this part is right.

## Prove that it’s fixed

Wait about 30 seconds, because a switch checks for loops before it uses a changed port. Then run your first test again.

On USER_PC:

```
ping -c 4 192.168.99.100
```

### What you should see

Replies from 192.168.99.100. The first one may be missing while the devices find each other. If all four are missing, wait a little and try again.

### Why this matters

This one ping uses both VLANs, the trunk and the router, so it tests everything that was broken.
