# “Our console keeps warning about a link between two switches”

## See the problem

A native VLAN mismatch breaks no ping in this lab, so there is no failing ping test to start with. Look straight at the trunk settings on `ACC1`'s port toward `DIST1`.

On ACC1:

```
show interfaces Ethernet0/0 switchport
```

### How it works

(`show interfaces ... switchport` is explained in “Please get my desk ready for a phone”, and the native VLAN in “Our management PCs dropped off after last night’s change”.)

- `Trunking Native Mode VLAN` tells you which VLAN crosses this trunk without a tag.
- `(NATIVE)` means that VLAN exists on the switch and is active. `(Inactive)` means the VLAN number configured here does not exist on this switch.

### What you should see

We kept the lines that matter and omitted the rest of the switchport output.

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

Even though pings still work here, you now have the starting state on `ACC1`'s end of the trunk to compare against `DIST1`.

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

Check both the trunk summary and the detailed switchport state on `ACC1`.

On ACC1:

```
show interfaces trunk
show interfaces Ethernet0/0 switchport
```

### What you should see

After waiting, this message appeared by itself on `ACC1`:

```text
*Dec 31 06:26:15.433: %SYS-5-CONFIG_I: Configured from console by console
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
Po12           none
```

Po12 is not in the forwarding list, so only Et0/0 is listed. Spanning tree blocks one end of that link. Run `show interfaces Ethernet0/3 switchport` on DIST1 and compare its native VLAN with ACC1's.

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

Both commands confirm the native VLAN on `ACC1`'s uplink matches `DIST1` and is active.
