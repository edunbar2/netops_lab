# “Our management PCs dropped off after last night’s change”

## See the problem for yourself

Ask MGMT_PC to contact its gateway, the router address it uses to leave its own network. A ping without answers takes a few seconds to give up, so wait until the prompt comes back before you go on.

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

### What you should see

100% packet loss. Nothing answered.

### Why this matters

Always repeat the failure before you fix it. Later, the same test proves that your fix worked.

## Test a PC that works

MGMT_PC is in VLAN 99 and USER_PC is in VLAN 10. A VLAN is a separate network inside the same switch. Devices in different VLANs can’t talk to each other directly, even when they’re plugged into the same switch.

USER_PC uses the same switch, the same cable to the router and the same router.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

Four replies and 0% packet loss.

### Why this matters

One working PC rules out a lot. The switch, the router and the cable between them all work. So look for something that MGMT_PC doesn’t share with USER_PC: its own port, or the way VLAN 99 is handled.

## Check the ports on the switch

List the first four ports on SW1. The part after “|” keeps only the lines you need. Don’t put spaces around the second “|”. The Name column says what each port connects to.

On SW1:

```
show interfaces status | include Port|Et0/
```

### What you should see

MGMT_PC is on Et0/2, short for Ethernet0/2, in VLAN 99, which is right. Et0/0 goes to R1 and says “trunk”.

About once a minute, SW1 may print a line about a “duplex mismatch”. It comes from the virtual devices and has nothing to do with this problem. Ignore it, and press Enter if you want a clean prompt.

### Why this matters

A trunk is a link that carries several VLANs over one cable. MGMT_PC’s own port is fine, so the next place to look is the trunk. You know that it works for VLAN 10, but a trunk can treat one VLAN differently from the others.

## Look at the trunk

Ask the switch how its trunk is set up.

On SW1:

```
show interfaces trunk
```

### What you should see

In the first lines, Et0/0 is trunking and its “Native vlan” is 99. The usual value is 1.

### Why this matters

On a trunk, the switch adds a small label to the traffic. The label is called a tag, and it holds the VLAN number. The other end reads it to know which VLAN the traffic belongs to. One VLAN is the exception: the native VLAN travels without a tag. Here, that’s VLAN 99.

## See what the router expects

R1 splits its port into one part for each VLAN. The part for VLAN 99 is called Ethernet0/0.99. Look at its settings.

On R1:

```
show running-config interface Ethernet0/0.99
```

### What you should see

The line “encapsulation dot1Q 99”. It means: this part takes the traffic that is tagged 99.

### Why this matters

Now you have the cause. SW1 sends VLAN 99 without a tag, and R1 only accepts it with one. Both ends of a trunk must agree on the native VLAN.

## Undo the change on the trunk

Choose the port to R1 and remove the native VLAN setting. A command with “no” in front removes a setting, and the switch goes back to its default. For the native VLAN, that’s 1.

On SW1:

```
configure terminal
interface Ethernet0/0
no switchport trunk native vlan
end
```

### What you should see

The prompt changes to SW1(config-if)# while you are on the port, then returns to SW1#. A line that starts with %SYS-5-CONFIG_I only says that someone changed the configuration. You can ignore it.

### Why this matters

You could also change R1 to match. But SW1 is what was changed last night, and everything worked before that, so undoing it is the safer choice.

## Check the trunk again

Use the same command as before.

On SW1:

```
show interfaces trunk
```

### What you should see

The native VLAN of Et0/0 is 1 again. VLAN 99 is now sent with a tag, like VLANs 10 and 20.

### Why this matters

Check the change itself before you test the PCs. If the ping still fails, you know that the native VLAN is right and that you should look somewhere else.

## Prove that it’s fixed

Test the PC that was broken, then the one that worked all along.

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

Four replies and 0% packet loss on both PCs.

### Why this matters

Your change was on a cable that both PCs share. Testing USER_PC too shows that you didn’t break anything.
