# “We added a second link, and now nothing gets across”

## See the problem for yourself

PC1 is on SW1 and PC2 is on SW2, so their traffic has to cross the link between the switches. Try pinging PC2 first. When a ping gets no reply, it takes a few seconds to time out, so wait for the prompt to return before moving on.

On PC1:

```
ping -c 4 192.168.10.102
```

### What you should see

100% packet loss, with no replies from PC2.

### Why this matters

Always confirm the problem yourself before changing anything. Later, running the same ping will prove your fix actually worked.

## Look at the link from SW1

Two cables between the same switches can be joined into one faster link, called an EtherChannel or port-channel. Check how SW1 sees its side of that link. The part after the first “|” keeps only the lines you need, and make sure there are no spaces around the second “|”.

On SW1:

```
show etherchannel summary | include Group|Po1
```

### What you should see

You’ll see one line for Po1, the joined link, with LACP in the Protocol column. Next to Po1, the letters in brackets show its state: SD, where S just means it’s a normal switch link and D means it’s down. Both ports show a lowercase s for suspended, meaning SW1 has stopped using them.

### Why this matters

LACP (Link Aggregation Control Protocol) is how two switches agree to join their cables. Right now, SW1 is asking SW2 to agree and getting no answer, so it refuses to send traffic over either cable.

## Look at the same link from SW2

Now run the same command on the other switch.

On SW2:

```
show etherchannel summary | include Group|Po1
```

### What you should see

From SW2, everything looks fine. Po1 shows SU, and the U means the link is up. Both ports have a P, which means they’re part of the joined link.

Now check the Protocol column. Instead of LACP, SW2 only shows a dash.

### Why this matters

Every link has two ends, so always check both. If you had only looked at SW2, everything would have seemed fine. Because SW2 joined the cables without asking SW1, it has no way to know that SW1 has stopped using them.

## Compare the settings

To see why the two switches disagree, check the configuration on the first port, Gi0/1 (short for GigabitEthernet0/1). Run this on SW1 first, then on SW2.

On SW1, SW2:

```
show running-config interface Gi0/1
```

### What you should see

Look for the line starting with “channel-group” on each switch. You’ll see they don’t match: SW1 has “channel-group 1 mode active”, while SW2 has “channel-group 1 mode on”.

### Why this matters

“Active” tells the switch to use LACP and ask the other side to join, while “on” joins the cables without asking anyone. Those two modes don’t work together, so SW1 suspends its ports and nothing gets across. LACP is the better choice because it notices when the two ends don’t match.

## Rebuild the link on SW2

SW1 is already set up correctly, so you only need to change SW2. The two cables connect to ports Gi0/1 and Gi0/2, and “interface range Gi0/1 - 2” lets you configure both together instead of typing every command twice.

Next, shut the ports down, remove them from the old group, add them back with LACP, and bring them back up.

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

The prompt changes to SW2(config-if-range)# while you’re configuring the ports, then returns to SW2# when you finish. You’ll also see status messages starting with % as the ports go down and come back up, which is normal.

### Why this matters

Shutting the ports down first keeps traffic from crossing a half-finished link. It’s a good habit whenever you change how cables are joined.

## Check both sides

Give the switches about 30 seconds to agree on the link, then check SW1 followed by SW2.

On SW1, SW2:

```
show etherchannel summary | include Group|Po1
```

### What you should see

Both switches should now match, showing Po1(SU), LACP, and a P after each port. SU means the joined link is up, and P means the port is part of it.

### Why this matters

Now the two cables work as one link. If one of them breaks, the other carries on.

## Prove that it’s fixed

Run the test you started with.

On PC1:

```
ping -c 4 192.168.10.102
```

### What you should see

Four replies and 0% packet loss. If you don’t get replies yet, wait 30 seconds and try again.

### Why this matters

Now both switches agree, and the ping confirms that real traffic is making it across the link.

A single ping won’t show the extra speed. Each conversation still uses one cable, so the real benefit shows up when many people use the link at the same time.
