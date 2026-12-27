# “My desk port died after I plugged in a small switch”

## See the problem for yourself

Ask PC1 to contact its gateway, the router address it uses to leave its own network. A ping without answers takes a few seconds to give up, so wait until the prompt comes back before you go on.

On PC1:

```
ping -c 4 192.168.10.1
```

### What you should see

100% packet loss. Nothing answered.

### Why this matters

Always repeat the failure before you fix it. Later, the same test proves that your fix worked.

## Test the PC that works

PC2 is plugged straight into SW1 and uses the same gateway.

On PC2:

```
ping -c 4 192.168.10.1
```

### What you should see

Four replies and 0% packet loss.

### Why this matters

SW1, the router and the link between them work. That leaves the path from PC1 through the small switch, DESK_SW, to SW1.

## Look for a port that was turned off

A switch can turn off one of its own ports when it sees something it was told not to allow. It calls such a port “err-disabled”, short for “error-disabled”. Ask SW1 whether it has any.

On SW1:

```
show interfaces status err-disabled
```

### What you should see

Et0/1, short for Ethernet0/1, is in the list. It’s the port to DESK_SW. The reason is “bpduguard”.

About once a minute, SW1 may print a line about a “duplex mismatch”. It comes from the virtual devices and has nothing to do with this problem. Ignore it, and press Enter if you want a clean prompt.

### Why this matters

Nobody typed a command to turn this port off, and the cable isn’t broken. The switch did it to protect the network, and it tells you why.

## Find out why it happened

Look at the settings of that port.

On SW1:

```
show running-config interface Ethernet0/1
```

### What you should see

Two lines that start with “spanning-tree”. One turns on PortFast and the other turns on BPDU Guard.

### Why this matters

A loop is a circle of cables between switches. Traffic can go round it again and again until the whole network stops working. Switches send each other small messages called BPDUs to find loops and block them. PCs don’t normally send them.

PortFast is for ports with a PC: the port works at once and skips the wait for the loop check. Skipping the check is only safe if no switch is connected. BPDU Guard makes sure of that. If a BPDU arrives, there must be a switch on the other end, so BPDU Guard turns the port off.

That’s exactly what happened when DESK_SW was plugged in. BPDU Guard did its job.

## Set the port up for a switch

IT approved DESK_SW, so this is no longer a port for a PC. Remove the two PC settings. Then type “shutdown” and “no shutdown”. The port is already off, but an err-disabled port only comes back after you reset it with these two commands.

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

The prompt changes to SW1(config-if)# while you are on the port, then returns to SW1#. A few seconds later, lines that start with % say that Ethernet0/1 came up. That’s what you asked for.

### Why this matters

If you only turned the port off and on, the next BPDU would turn it off again almost at once. Fix the reason first, then bring the port back.

In your own job, check that a switch is approved before you do this. If it isn’t, unplug it and leave BPDU Guard on.

## Check that the port stays on

Ask SW1 for its err-disabled ports again.

On SW1:

```
show interfaces status err-disabled
```

### What you should see

No list at all, only the prompt. That’s good: no port is err-disabled any more.

### Why this matters

DESK_SW is still connected, but BPDU Guard no longer watches this port. BPDUs are now allowed, so the port stays on.

## Prove that it’s fixed

Wait about 40 seconds. Without PortFast, the port checks for loops before it carries traffic. Then run your first test again.

On PC1:

```
ping -c 4 192.168.10.1
```

### What you should see

Four replies and 0% packet loss. If there are none yet, wait a little and try again.

### Why this matters

The user cares that their PC works. This tests the whole path, from PC1 through both switches to the router.
