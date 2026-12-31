# “We added a second link, and now nothing gets across”

## See the problem for yourself

PC1 is on SW1 and PC2 is on SW2, so their traffic has to cross the link between the switches. Ping PC2 (`192.168.10.102`) from PC1 first. A ping with no replies takes about 13 seconds to finish, so wait until the prompt returns.

On PC1:

```
ping -c 4 192.168.10.102
```

### What you should see

```text
PING 192.168.10.102 (192.168.10.102): 56 data bytes

--- 192.168.10.102 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four messages are lost (`100% packet loss`).

### Why this matters

Always confirm the problem yourself before changing anything. Later, running the same ping will prove your fix actually worked.

## Look at the link from SW1

Check how SW1 sees the bundled link to SW2 (`Po1`).

On SW1:

```
show etherchannel summary | include Group|Po1
```

### How it works

(`|` and `include` are explained in “Which router is this switch connected to?”, and `|` meaning “or” inside a filter in “My PC is plugged in, but nothing loads”.)

- An **EtherChannel** (also called a **port-channel**) joins two or more physical cables between the same switches into one logical link (`Po1` here). If one cable breaks, the other carries on.
- **LACP** (Link Aggregation Control Protocol) is a standard protocol two switches use to agree to join their cables and check that both ends match.
- `show etherchannel summary` lists each EtherChannel group in one row:
  - `Group`: the group number (`1`).
  - `Port-channel`: the logical name (`Po1`) and status flags in parentheses (`S` = Layer 2 switch link, `U` = in use/up, `D` = down).
  - `Protocol`: the negotiation protocol (`LACP`, or `-` if no protocol is used).
  - `Ports`: each physical member port and its flag (`P` = bundled in the port-channel, `s` = suspended and not carrying traffic).

### What you should see

```text
Group  Port-channel  Protocol    Ports
1      Po1(SD)         LACP      Gi0/1(s)    Gi0/2(s)
```

- `Po1(SD)` means SW1 treats `Po1` as a Layer 2 link (`S`) that is down (`D`).
- `Protocol` says `LACP`.
- `Gi0/1(s)` and `Gi0/2(s)` are both suspended (`s`), so SW1 has stopped sending traffic over either cable. (`Gi0/1` is short for `GigabitEthernet0/1`.)

### Why this matters

SW1 is trying to negotiate LACP with SW2 and getting no answer, so it refuses to use either cable.

## Look at the same link from SW2

Now run the same command on the other switch.

On SW2:

```
show etherchannel summary | include Group|Po1
```

### What you should see

```text
Group  Port-channel  Protocol    Ports
1      Po1(SU)          -        Gi0/1(P)    Gi0/2(P)
```

- `Po1(SU)` shows SW2 thinks the link is up and in use (`U`).
- `Gi0/1(P)` and `Gi0/2(P)` show both ports bundled (`P`).
- Look at `Protocol`: instead of `LACP`, SW2 shows `-`.

### Why this matters

Every link has two ends, so always check both. If you had only looked at SW2, everything would have seemed fine. Because SW2 bundled the cables with no protocol (`-`), it has no way to know SW1 suspended its side.

## Compare the settings

Check the configuration on `Gi0/1` of SW1, then on `Gi0/1` of SW2, to see why they disagree.

On SW1:

```
show running-config interface Gi0/1
```

On SW2:

```
show running-config interface Gi0/1
```

### How it works

(`show running-config interface` is explained in “Since I moved desks, nothing works”.)

The `channel-group` line decides which group a port joins and how it joins:

- `mode active`: uses LACP and actively sends messages asking the other end to form the bundle.
- `mode passive`: uses LACP, but waits to answer messages from an `active` neighbor.
- `mode on`: forces the port into the bundle with no protocol (`-`). It never checks the other side.

Two `active` ends (or `active` and `passive`) form an LACP bundle. `active` and `on` do not match.

### What you should see

From SW1, leaving out the header lines and `!`:

```text
interface GigabitEthernet0/1
 description to SW2
 switchport trunk allowed vlan 10,20,99
 switchport trunk encapsulation dot1q
 switchport mode trunk
 negotiation auto
 channel-group 1 mode active
end
```

From SW2, leaving out the header lines and `!`:

```text
interface GigabitEthernet0/1
 description to SW1
 switchport trunk allowed vlan 10,20,99
 switchport trunk encapsulation dot1q
 switchport mode trunk
 negotiation auto
 channel-group 1 mode on
end
```

SW1 has `channel-group 1 mode active`, while SW2 has `channel-group 1 mode on`. (The `switchport trunk` lines let the link carry VLANs `10`, `20`, and `99`; later labs cover trunks and 802.1Q.)

### Why this matters

Because `active` and `on` cannot work together, SW1 suspends its ports and nothing gets across. LACP is safer than `on` because it catches mismatches like this instead of silently bringing one side up.

## Rebuild the link on SW2

SW1 is already set up correctly, so change only SW2. Shut both ports down, remove the old group, add them back with LACP `mode active`, and bring them back up.

On SW2:

```
configure terminal
interface range Gi0/1 - 2
shutdown
no channel-group
channel-group 1 mode active
no shutdown
end
<!-- wait 40 -->
```

### How it works

(Configuration levels, `no`, and `end` are explained in “I can’t reach the shared folder on the other side”, and `shutdown` and `no shutdown` in “My PC takes ages to get online after I plug in”.)

- `interface range Gi0/1 - 2` selects both `Gi0/1` and `Gi0/2` at once, so every command you type applies to both ports.
- `no channel-group` removes the old `mode on` membership before you enter `channel-group 1 mode active`.

### What you should see

The prompt changes to `SW2(config-if-range)#` while you edit both ports, then returns to `SW2#`:

```text
SW2#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW2(config)#interface range Gi0/1 - 2
SW2(config-if-range)#shutdown
SW2(config-if-range)#no channel-group
```

Status messages starting with `%` (`%LINK-5-CHANGED`, `%LINK-3-UPDOWN`, and `%LINEPROTO-5-UPDOWN`) appear as the ports and `Port-channel1` go down and may even cut across what you type, which is normal. After `no shutdown` and `end`, more messages report them coming back up.

### Why this matters

Shutting the ports down first keeps traffic from crossing a half-finished link. It is a good habit whenever you change how cables are joined.

## Check both sides

Wait about 40 seconds for the switches to negotiate the link, then check SW1 and SW2.

On SW1:

```
show etherchannel summary | include Group|Po1
```

On SW2:

```
show etherchannel summary | include Group|Po1
```

### What you should see

During the wait, `%SYS-5-CONFIG_I`, `%LINK-3-UPDOWN`, and `%LINEPROTO-5-UPDOWN` messages appear as `Gi0/1`, `Gi0/2`, and `Port-channel1` come up (`%PLATFORM-5-SIGNATURE_VERIFIED` may also appear).

From SW1:

```text
Group  Port-channel  Protocol    Ports
1      Po1(SU)         LACP      Gi0/1(P)    Gi0/2(P)
```

From SW2:

```text
Group  Port-channel  Protocol    Ports
1      Po1(SU)         LACP      Gi0/1(P)    Gi0/2(P)
```

Both switches now match: `Po1(SU)`, `LACP`, and `(P)` on both `Gi0/1` and `Gi0/2`.

### Why this matters

Both cables now work as one LACP bundle. If one cable breaks, the other carries on.

## Prove that it’s fixed

Repeat the ping you started with from PC1 to PC2 (`192.168.10.102`).

On PC1:

```
ping -c 4 192.168.10.102
```

### What you should see

```text
PING 192.168.10.102 (192.168.10.102): 56 data bytes
64 bytes from 192.168.10.102: seq=0 ttl=64 time=42.677 ms
64 bytes from 192.168.10.102: seq=1 ttl=64 time=25.608 ms
64 bytes from 192.168.10.102: seq=2 ttl=64 time=19.756 ms
64 bytes from 192.168.10.102: seq=3 ttl=64 time=27.499 ms

--- 192.168.10.102 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 19.756/28.885/42.677 ms
```

All four replies return with `0% packet loss`.

### Why this matters

Both switches agree on LACP, and the ping proves traffic gets across again. A ping can’t show the extra speed—each conversation still uses one cable—so the real gain shows up when many people use the link at the same time.
