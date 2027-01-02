# “Our console keeps warning about a link between two switches”

## See the problem

A native VLAN mismatch breaks no ping in this lab, so there is no failing ping test to start with. Look for the warning in `ACC1`'s log, then at the trunk settings on its port toward `DIST1`.

On ACC1:

```
<!-- wait 70 -->
show logging | include NATIVE|PVID|Inconsistent
show interfaces Ethernet0/0 switchport
```

### How it works

(`show interfaces ... switchport` is explained in “Please get my desk ready for a phone”, and the native VLAN in “Our management PCs dropped off after last night’s change”.)

- `show logging | include` keeps only the log lines that contain one of the words after it. `|` between the words means “or”.
- CDP, the protocol that lets Cisco devices announce themselves to their neighbors, also sends the native VLAN. A switch that gets a different number from its own logs `%CDP-4-NATIVE_VLAN_MISMATCH`, and keeps repeating it, about once a minute after the first few.
- `Trunking Native Mode VLAN` tells you which VLAN crosses this trunk without a tag.
- `(NATIVE)` means that VLAN exists on the switch and is active. `(Inactive)` means the VLAN number configured here does not exist on this switch.

### What you should see

The log repeats the warning. Your times will differ, and the oldest lines can show `(1)` for `DIST1`. The last two lines:

```text
*Jan  1 16:44:51.378: %CDP-4-NATIVE_VLAN_MISMATCH: Native VLAN mismatch discovered on Ethernet0/0 (999), with DIST1.lab.local Ethernet0/3 (100).
*Jan  1 16:45:45.890: %CDP-4-NATIVE_VLAN_MISMATCH: Native VLAN mismatch discovered on Ethernet0/0 (999), with DIST1.lab.local Ethernet0/3 (100).
```

Each line names both ends of the link and their native VLANs: `999` on `ACC1`'s `Ethernet0/0` and `100` on `DIST1`'s `Ethernet0/3`.

For the switchport output, we kept the lines that matter and omitted the rest.

```text
Name: Et0/0
Switchport: Enabled
Administrative Mode: trunk
Operational Mode: trunk
Administrative Trunking Encapsulation: dot1q
Operational Trunking Encapsulation: dot1q
Trunking Native Mode VLAN: 999 (Inactive)
Trunking VLANs Enabled: 10,20,100
```

`Et0/0` is a trunk carrying VLANs `10,20,100`, and its native VLAN is set to `999 (Inactive)`.

### Why this matters

You now have the starting state on `ACC1`'s end of the trunk to compare against `DIST1`.

## Find the native VLAN on the other end

A trunk joins two switches, so check `DIST1`'s port on the same link.

On DIST1:

```
show interfaces Ethernet0/3 switchport
```

### What you should see

Again, we kept the lines that matter and omitted the rest of the switchport output.

```text
Name: Et0/3
Switchport: Enabled
Administrative Mode: trunk
Operational Mode: trunk
Administrative Trunking Encapsulation: dot1q
Operational Trunking Encapsulation: dot1q
Trunking Native Mode VLAN: 100 (NATIVE)
Trunking VLANs Enabled: 10,20,100
```

`DIST1` uses native VLAN `100 (NATIVE)` on `Et0/3`.

### Why this matters

`ACC1` uses native VLAN `999` while `DIST1` uses `100`. Untagged frames sent by one switch are dropped into the wrong VLAN at the other end, so both sides must match.

## Set the native VLAN back to 100

Change `ACC1`'s trunk port to match `DIST1`'s native VLAN of `100`.

On ACC1:

```
configure terminal
interface Ethernet0/0
switchport trunk native vlan 100
end
<!-- wait 30 -->
```

### How it works

(Configuration mode is explained in “I can’t reach the shared folder on the other side”, and `no switchport trunk native vlan` in “Our management PCs dropped off after last night’s change”.)

- `switchport trunk native vlan 100` sets VLAN `100` as the untagged native VLAN on this trunk.

After returning to `ACC1#`, wait about 30 seconds before checking.

### What you should see

The prompt returns to `ACC1#`. A `%SYS-5-CONFIG_I` message may appear to note that the configuration changed.

### Why this matters

You changed one line on the mismatched switch so both ends of the trunk agree on VLAN `100`.

## Prove that it’s fixed

Clear the old warnings on both switches, wait to see whether new ones arrive, then check the trunk summary and the detailed switchport state on `ACC1`.

On ACC1:

```
clear logging
```

On DIST1:

```
clear logging
<!-- wait 70 -->
```

On ACC1:

```
show logging | include NATIVE|PVID|Inconsistent
```

On DIST1:

```
show logging | include NATIVE|PVID|Inconsistent
```

On ACC1:

```
show interfaces trunk
show interfaces Ethernet0/0 switchport
```

### How it works

- `clear logging` empties the log, so that only new messages show up. It shows `[confirm]`. If your prompt does not come back by itself, press Enter once.

### What you should see

This message appeared by itself on `ACC1`. Your time will differ:

```text
*Jan  1 17:16:04.245: %SYS-5-CONFIG_I: Configured from console by console
```

`clear logging` asks for confirmation. On these switches it also prints an `Error` line first. You can carry on: the search below finds none of the old warnings. This is what it printed:

```text
Error: Failed to set Clear Logging Chasfs Property
Clear logging buffer [confirm]
```

After the wait, the log check prints nothing on either switch. No new mismatch warning has arrived:

```text
ACC1#show logging | include NATIVE|PVID|Inconsistent
```

```text
DIST1#show logging | include NATIVE|PVID|Inconsistent
```

Then `show interfaces trunk` shows:

```text
Port           Mode             Encapsulation  Status        Native vlan
Et0/0          on               802.1q         trunking      100
Po12           on               802.1q         trunking      100

Port           Vlans allowed on trunk
Et0/0          10,20,100
Po12           10,20,100

Port           Vlans allowed and active in management domain
Et0/0          10,20,100
Po12           10,20,100

Port           Vlans in spanning tree forwarding state and not pruned
Et0/0          10,20,100
Po12           10,20,100
```

Both trunks forward VLANs `10,20,100`.

And the key lines of `show interfaces Ethernet0/0 switchport` (other lines omitted) now show:

```text
Name: Et0/0
Switchport: Enabled
Administrative Mode: trunk
Operational Mode: trunk
Administrative Trunking Encapsulation: dot1q
Operational Trunking Encapsulation: dot1q
Trunking Native Mode VLAN: 100 (NATIVE)
Trunking VLANs Enabled: 10,20,100
```

`Et0/0` now shows `Native vlan` `100` and `100 (NATIVE)`, matching `DIST1`, and VLANs `10,20,100` are forwarding.

### Why this matters

The warning has stopped, and the native VLAN on `ACC1`'s uplink matches `DIST1` and is active.
