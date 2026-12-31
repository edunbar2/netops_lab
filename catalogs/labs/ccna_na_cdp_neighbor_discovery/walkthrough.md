# “Which router is this switch connected to?”

## Ask the switch for its neighbors

Ask SW1 which neighbors it has heard from using CDP.

On SW1:

```
show cdp neighbors
```

### How it works

(`show` and the `#` prompt are explained in “I can print, but no websites open”.)

- **CDP** (Cisco Discovery Protocol) lets Cisco devices share basic details—such as their name and port—with directly connected neighbors.
- `show cdp neighbors` prints one short row for each neighbor SW1 has heard from.

### What you should see

```text
% CDP is not enabled
```

You do not get an empty table. SW1 says CDP itself is turned off.

### Why this matters

An empty list could mean a bad cable or a missing neighbor. This message points to CDP itself, so check why it is off.

## Find out why it has none to show

Check CDP’s global status and search SW1’s running settings for any lines that mention `cdp`.

On SW1:

```
show cdp
show running-config | include cdp
```

### How it works

(`show running-config` is explained in “Since I moved desks, nothing works”.)

- `show cdp` displays CDP’s global settings and timers for the whole switch.
- `|` (the pipe) sends a command’s output into a filter.
- `include cdp` keeps only the lines that contain `cdp`.

### What you should see

From `show cdp`:

```text
% CDP is not enabled
```

From `show running-config | include cdp`:

```text
no cdp run
```

Putting `no` in front of a command turns it off. `no cdp run` disables CDP for the entire switch. (`no` is explained in “I can’t reach the shared folder on the other side”.)

### Why this matters

You found the cause in one line: CDP is turned off globally on SW1, not on a single port.

## Turn CDP on

Enable CDP for the whole switch. A neighbor only announces itself once a minute, so wait about 90 seconds after `end` before running the next step.

On SW1:

```
configure terminal
cdp run
end
```

### How it works

(Configuration levels, `end`, and running versus saved settings are explained in “I can’t reach the shared folder on the other side”.)

- `cdp run` turns CDP back on globally (it removes `no cdp run`).
- Neighbors send CDP packets every 60 seconds, so waiting about 90 seconds gives R1 time to announce itself.

### What you should see

```text
SW1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW1(config)#cdp run
SW1(config)#end
```

A message may appear on its own, sometimes among the output of the next command (your timestamp will differ):

```text
*Dec 31 00:01:11.496: %SYS-5-CONFIG_I: Configured from console by console
```

That message only notes that the configuration changed. Wait about 90 seconds before checking for neighbors.

### Why this matters

Turning on `cdp run` fixes the global setting without touching any individual port. Waiting gives R1 time to send its next packet before you test.

## Find the router

After waiting about 90 seconds, ask SW1 for its neighbors again, ask for the full details, and check CDP’s global timers.

On SW1:

```
show cdp neighbors
show cdp neighbors detail
show cdp
```

### How it works

- When SW1 has learned a neighbor, `detail` at the end of `show cdp neighbors detail` shows fields such as its IP address, software version, and duplex.
- `show cdp` now prints how often SW1 sends CDP packets, the holdtime it advertises, and which CDP version it uses.

### What you should see

An enabled switch can still show `Total cdp entries displayed : 0` in both neighbor commands before it learns R1. This is different from `% CDP is not enabled`. The examples below show what a learned entry looks like.

From `show cdp neighbors`, leaving out the capability code legend and the `Platform` column (`Linux Uni` here):

```text
Device ID    Local Intrfce Holdtme Capability Port ID
R1.lab.local Eth 0/0       127     R          Eth 0/0

Total cdp entries displayed : 1
```

- `Device ID`: the neighbor’s name (`R1.lab.local`).
- `Local Intrfce`: SW1’s port facing that neighbor (`Eth 0/0`, short for `Ethernet0/0`).
- `Holdtme`: seconds left before SW1 drops this entry if no new packet arrives. Your number will differ.
- `Capability`: the type of device. `R` means Router. The code legend above the table lists the other letters, such as `S` for Switch.
- `Platform`: the neighbor’s hardware or software platform (`Linux Uni` here, left out above to keep the table narrow).
- `Port ID`: the port name on the neighbor’s side (`Eth 0/0` on R1).

From `show cdp neighbors detail`, leaving out the `Version :` software lines:

```text
Device ID: R1.lab.local
Entry address(es):
  IP address: 192.168.10.1
Platform: Linux Unix,  Capabilities: Router
Interface: Ethernet0/0,  Port ID (outgoing port): Ethernet0/0
Holdtime : 126 sec
advertisement version: 2
Peer Source MAC: aabb.cc00.0100
Duplex: full
Management address(es):
  IP address: 192.168.10.1

Total cdp entries displayed : 1
```

`Platform` says `Linux Unix` because this lab router runs Cisco IOS Software on Linux.

Network documentation says which port connects to which device, and CDP lets you check it against what is really plugged in. Read each piece from the output above:

- SW1’s port (`Eth 0/0`, written `Ethernet0/0` in `detail`): `Local Intrfce` in `show cdp neighbors`, or `Interface:` in `detail`.
- The neighbor’s name (`R1.lab.local`): `Device ID` in both commands.
- The neighbor’s port (`Eth 0/0`, written `Ethernet0/0` in `detail`): `Port ID` in `show cdp neighbors`, or `Port ID (outgoing port):` in `detail`.
- The neighbor’s IP address (`192.168.10.1`): `IP address:` under `Entry address(es):` and `Management address(es):` in `detail` (`show cdp neighbors` does not show IP addresses).

From `show cdp`:

```text
Global CDP information:
  Sending CDP packets every 60 seconds
  Sending a holdtime value of 180 seconds
  Sending CDPv2 advertisements is enabled
```

SW1 sends a packet every `60` seconds with a holdtime of `180` seconds, using CDPv2.

### Why this matters

Network documentation says which port connects to which device, and CDP lets you check it. Once SW1 lists R1 as in the example, you can see that SW1’s `Eth 0/0` leads to `Eth 0/0` on `R1.lab.local`, at `192.168.10.1`.
