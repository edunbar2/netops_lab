# “PC2’s traffic can’t use one of the two paths”

## Find the trunk to ACC2 on DIST2

There is no failing ping in this lab, because `PC2`’s VLAN (VLAN `20`) has a second way around through `ACC1`. The fault shows in the trunk tables instead. Start by checking the trunks on `DIST2` and the configuration of its link to `ACC2` (`Ethernet0/3`).

On DIST2:

```
show interfaces trunk
show running-config interface Ethernet0/3
```

### What you should see

(`show interfaces trunk` is explained in “I can’t reach the management tools”, `show running-config interface` in “Since I moved desks, nothing works”, and `switchport trunk allowed vlan` in “Nobody on this floor can reach other departments”.)

From `show interfaces trunk`:

```text
Port           Mode             Encapsulation  Status        Native vlan
Et0/2          on               802.1q         trunking      100
Et0/3          on               802.1q         trunking      100

Port           Vlans allowed on trunk
Et0/2          10,20,100
Et0/3          10,100

Port           Vlans allowed and active in management domain
Et0/2          10,20,100
Et0/3          10,100

Port           Vlans in spanning tree forwarding state and not pruned
Et0/2          10,20,100
Et0/3          10,100
```

From `show running-config interface Ethernet0/3`:

```text
Building configuration...

Current configuration : 183 bytes
!
interface Ethernet0/3
 description to ACC2
 switchport trunk encapsulation dot1q
 switchport trunk native vlan 100
 switchport trunk allowed vlan 10,100
 switchport mode trunk
end
```

On `DIST2`, `Et0/2` (to `DIST1`) allows VLANs `10,20,100`, while `Et0/3` (`description to ACC2`) only allows `10,100`. VLAN `20` is missing from all three VLAN tables on `Et0/3`, and the running configuration confirms `switchport trunk allowed vlan 10,100`.

### Why this matters

Because `DIST2` does not allow VLAN `20` on `Ethernet0/3`, it will not carry `PC2`’s traffic over the direct trunk to `ACC2`.

## Check the same cable from the other end

Run `show interfaces trunk` on `ACC2` to compare what the other end of the same cable allows.

On ACC2:

```
show interfaces trunk
```

### What you should see

(EtherChannels and port-channels such as `Po12` are explained in “We added a second link, and now nothing gets across”.)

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
Po12           20
```

- `Et0/0` is `ACC2`’s end of the cable from `DIST2`’s `Et0/3`. Here `Et0/0` allows `10,20,100`, while `DIST2`’s `Et0/3` only allows `10,100`.
- `Po12` is the link between `ACC2` and `ACC1`. In the last table (`Vlans in spanning tree forwarding state and not pruned`), `Po12` is forwarding VLAN `20` (and not `10` or `100`). Because VLAN `20` cannot cross `DIST2`’s `Et0/3`, spanning tree keeps `Po12` open for VLAN `20` so it can go around through `ACC1`.

### Why this matters

Comparing both ends proves the mismatch is on `DIST2`’s `Ethernet0/3`, and explains why `PC2`’s VLAN is taking the detour through `ACC1`.

## Allow VLAN 20 on the trunk

Add VLAN `20` back to the allowed list on `DIST2`’s `Ethernet0/3`. After `end`, wait about 30 seconds for spanning tree to settle.

On DIST2:

```
configure terminal
interface Ethernet0/3
switchport trunk allowed vlan 10,20,100
end
<!-- wait 30 -->
```

### How it works

(`configure terminal` and `end` are explained in “I can’t reach the shared folder on the other side”.)

`switchport trunk allowed vlan 10,20,100` replaces the port’s allowed list with those three VLANs. Always include `10` and `100` too — typing only `20` would drop them.

### What you should see

```text
DIST2#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
DIST2(config)#interface Ethernet0/3
DIST2(config-if)#switchport trunk allowed vlan 10,20,100
DIST2(config-if)#end
```

A `%SYS-5-CONFIG_I` message may appear afterward; it only notes that the configuration changed.

### Why this matters

Both ends of the trunk between `DIST2` and `ACC2` now allow the same set of VLANs (`10,20,100`).

## Prove that it’s fixed

Run `show interfaces trunk` again on both `DIST2` and `ACC2`.

On DIST2:

```
show interfaces trunk
```

On ACC2:

```
show interfaces trunk
```

### What you should see

From `DIST2` (`%SYS-5-CONFIG_I: Configured from console by console` may appear right before the output):

```text
Port           Mode             Encapsulation  Status        Native vlan
Et0/2          on               802.1q         trunking      100
Et0/3          on               802.1q         trunking      100

Port           Vlans allowed on trunk
Et0/2          10,20,100
Et0/3          10,20,100

Port           Vlans allowed and active in management domain
Et0/2          10,20,100
Et0/3          10,20,100

Port           Vlans in spanning tree forwarding state and not pruned
Et0/2          10,20,100
Et0/3          10,20,100
```

`Et0/3` now allows, carries, and forwards `10,20,100`, matching `Et0/2`.

From `ACC2`:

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

In the last table on `ACC2`, `Po12` changed from `20` to `none`. Before the fix, `Po12` carried VLAN `20` because the direct link to `DIST2` could not. Now that `Et0/0` carries all three VLANs directly to `DIST2`, spanning tree closes `Po12` for VLAN `20` too so there is no loop. `none` just means `Po12` is waiting on standby as a backup path, not that the link is down.

### Why this matters

Both ends of the trunk agree on `10,20,100`, and VLAN `20` now uses the direct uplink to `DIST2` with `Po12` kept ready as a backup.
