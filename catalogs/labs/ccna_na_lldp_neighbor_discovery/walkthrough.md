# “What’s on the other end of this cable?”

## Look for neighbors

Check which neighbors SW1 sees using CDP first, then using LLDP.

On SW1:

```
show cdp neighbors
show lldp neighbors
```

### How it works

(`show cdp neighbors` is explained in “Which router is this switch connected to?”.)

- **LLDP** (Link Layer Discovery Protocol) does the same job as CDP: it lets directly connected devices share basic details such as their name and port.
- The key difference is compatibility: **CDP** is Cisco’s own protocol, while **LLDP** is an open standard that works across different brands of switches and routers.
- `show lldp neighbors` prints one short row for each neighbor SW1 has heard from over LLDP.

### What you should see

From `show cdp neighbors`, leaving out the capability code legend and the `Platform` column (`Linux Uni`):

```text
Device ID    Local Intrfce Holdtme Capability Port ID
R1.lab.local Eth 0/0       88      R          Eth 0/0

Total cdp entries displayed : 1
```

From `show lldp neighbors`:

```text
% LLDP is not enabled
```

CDP sees `R1.lab.local`, while LLDP says it is not turned on at all. The CDP holdtime counts down, so yours may differ.

### Why this matters

R1 is a Cisco router, so CDP finds it too. Devices from other makers often don’t speak CDP, so SW1 needs LLDP running to discover those.

## Find out why LLDP has none

Check LLDP’s global status and look for any `lldp` lines in SW1’s running configuration.

On SW1:

```
show lldp
show running-config | include lldp
```

### How it works

(`| include` is explained in “Which router is this switch connected to?”.)

- `show lldp` displays LLDP’s global status and timers for the whole switch, just like `show cdp` does for CDP.

### What you should see

From `show lldp`:

```text
% LLDP is not enabled
```

`show running-config | include lldp` prints nothing at all. Unlike CDP, LLDP starts off by default on this switch, so there is no `no lldp run` line in the configuration.

### Why this matters

You know LLDP is simply disabled globally, not broken on one port.

## Turn LLDP on

Enable LLDP globally on SW1. After `end`, wait about 90 seconds so the switch and router have time to announce themselves.

On SW1:

```
configure terminal
lldp run
end
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”, and `cdp run` in “Which router is this switch connected to?”.)

- `lldp run` turns LLDP on for the whole switch.

### What you should see

```text
SW1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW1(config)#lldp run
SW1(config)#end
```

The `%SYS-5-CONFIG_I` message may appear later, even among the output of the next command. It only notes that the configuration changed. Wait about 90 seconds before checking for neighbors.

### Why this matters

Turning on `lldp run` enables the standard discovery protocol without changing any individual port settings.

## Find the router

After waiting about 90 seconds, ask SW1 for its LLDP neighbors, the full neighbor details, and LLDP’s global timers.

On SW1:

```
show lldp neighbors
show lldp neighbors detail
show lldp
```

### How it works

- Once SW1 has learned a neighbor, `detail` shows fields such as its port description, software description, and management IP address.

### What you should see

An enabled switch can still show `Total entries displayed: 0` in both LLDP neighbor commands before it learns R1. This is different from `% LLDP is not enabled`. The examples below show what a learned entry looks like.

From `show lldp neighbors`, leaving out the capability code legend:

```text
Device ID     Local Intf Hold-time Capability Port ID
R1.lab.local  Et0/0      120       R          Et0/0

Total entries displayed: 1
```

From `show lldp neighbors detail`, leaving out the `Copyright` and `Compiled` lines and the `not advertised` / `not supported` lines:

```text
Local Intf: Et0/0
Local Intf service instance: -
Chassis id: aabb.cc00.0300
Port id: Et0/0
Port Description: to SW1 access VLAN 10
System Name: R1.lab.local

System Description:
Cisco IOS Software [IOSXE], Linux Software (X86_64BI_LINUX-ADVENTERPRISEK9-M), Version 17.16.1a, RELEASE SOFTWARE (fc1)
Technical Support: http://www.cisco.com/techsupport

Time remaining: 98 seconds
System Capabilities: B,R
Enabled Capabilities: R
Management Addresses:
    IP: 192.168.10.1
Peer Source MAC: aabb.cc00.0300

Total entries displayed: 1
```

- `R` means Router (`B` in `System Capabilities` means Bridge, which is a switch feature, though only `R` is enabled).
- `Time remaining` counts down before SW1 drops this entry if no new packet arrives. Your number will differ.

From `show lldp`:

```text
Global LLDP Information:
    Status: ACTIVE
    LLDP advertisements are sent every 30 seconds
    LLDP hold time advertised is 120 seconds
    LLDP interface reinitialisation delay is 2 seconds
```

LLDP sends packets every `30` seconds and uses a `120`-second hold time (shorter intervals than CDP’s `60` and `180` seconds).

Just like CDP, LLDP neighbor output lets you check network documentation against what is really plugged in. Read each piece from the output above:

- SW1’s port (`Et0/0`): `Local Intf` in both commands.
- The neighbor’s name (`R1.lab.local`): `Device ID` in `show lldp neighbors`, or `System Name:` in `detail`.
- The neighbor’s port (`Et0/0`): `Port ID` in `show lldp neighbors`, or `Port id:` in `detail`.
- The neighbor’s IP address (`192.168.10.1`): `IP:` under `Management Addresses:` in `detail`.

### Why this matters

Neighbor output is how you verify network documentation when you cannot trace every cable by hand. Once SW1 lists R1 as in the example, LLDP shows that SW1’s `Et0/0` connects to `Et0/0` on `R1.lab.local` (`192.168.10.1`).
