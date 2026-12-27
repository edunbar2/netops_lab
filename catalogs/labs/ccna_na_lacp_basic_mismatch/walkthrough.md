# “We added a second link, and now nothing gets across”

## See the problem for yourself

PC1 is on SW1 and PC2 is on SW2, so their traffic has to cross the link between the switches. A ping without answers takes a few seconds to give up, so wait until the prompt comes back before you go on.

On PC1:

```
ping -c 4 192.168.10.102
```

### What you should see

100% packet loss. Nothing answered.

### Why this matters

Always repeat the failure before you fix it. Later, the same test proves that your fix worked.

## Look at the link from SW1

Two cables between the same switches can be joined into one faster link, called an EtherChannel or port-channel. Ask SW1 how its side is doing. The part after “|” keeps only the lines you need. Don’t put spaces around the second “|”.

On SW1:

```
show etherchannel summary | include Group|Po1
```

### What you should see

One line for Po1, the joined link. The Protocol column says LACP. The letters in brackets show the state: Po1 has SD. The S only says that this is a normal switch link, and the D means down. Both ports have a small s, for suspended: SW1 has stopped using them.

### Why this matters

LACP is how two switches agree to join their cables. SW1 is asking for that agreement and gets no answer. Until it does, it doesn’t send anything over these cables.

## Look at the same link from SW2

Run the same command on the other switch.

On SW2:

```
show etherchannel summary | include Group|Po1
```

### What you should see

SW2 tells a different story. Po1 has SU, where the U means that it’s up. Both ports have a P, for part of the joined link.

But the Protocol column shows a dash instead of LACP.

### Why this matters

A link has two ends, so always look at both. If you had only checked SW2, you’d think that all was well. SW2 joined the cables without asking SW1, so it can’t know that SW1 has stopped using them.

## Compare the settings

Look at the first of the two ports, on SW1 first and then on SW2. Gi0/1 is short for GigabitEthernet0/1.

On SW1, SW2:

```
show running-config interface Gi0/1
```

### What you should see

Find the line that starts with “channel-group”. It’s different on the two switches. SW1 has “channel-group 1 mode active”, and SW2 has “channel-group 1 mode on”.

### Why this matters

“Active” means: use LACP and ask the other side to join. “On” means: join the cables without asking anyone. The two don’t work together, so SW1 suspends its ports and nothing gets across. LACP is the better choice, because it notices when the two ends don’t match.

## Rebuild the link on SW2

SW1 is set up correctly, so change only SW2. The two cables use its ports Gi0/1 and Gi0/2. “interface range Gi0/1 - 2” selects both, so you type each setting only once.

Turn the ports off, take them out of the old group, add them again with LACP, and turn them back on.

On SW2:

```
configure terminal
interface range Gi0/1 - 2
shutdown
no channel-group
channel-group 1 mode active
no shutdown
end
```

### What you should see

The prompt changes to SW2(config-if-range)# while you are on the ports, then returns to SW2#. Lines that start with % report ports that go down and come up. That’s what you asked for.

### Why this matters

Turning the ports off first means that no traffic crosses a half-finished link. It also brings back a port that the switch may have turned off by itself because of the mismatch.

## Check both sides

Give the switches about 30 seconds to agree. Then look at the joined link again, on SW1 first and then on SW2.

On SW1, SW2:

```
show etherchannel summary | include Group|Po1
```

### What you should see

The same on both switches: Po1(SU), LACP, and a P after both ports. SU means that the joined link is up. P means that the port is part of it.

### Why this matters

Now two cables work as one link. If one of them breaks, the other carries on.

## Prove that it’s fixed

Run the test you started with.

On PC1:

```
ping -c 4 192.168.10.102
```

### What you should see

Four replies and 0% packet loss. If there are none yet, wait 30 seconds and try again.

### Why this matters

The switches agree, and now you know that traffic really crosses the link.

A ping can’t show the extra speed. Each conversation still uses one cable, so the gain comes when many people use the link at the same time.
