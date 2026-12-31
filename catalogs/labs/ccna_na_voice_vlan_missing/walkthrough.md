# “Please get my desk ready for a phone”

## Check the PC's port

The user at USER_PC is getting a desk phone, and the PC will plug into the back of the phone so both share one port (`Ethernet0/1`). There is no phone in this lab yet. Check the port’s VLAN settings and SW1’s VLAN list.

On SW1:

```
show interfaces Ethernet0/1 switchport
show running-config interface Ethernet0/1
show vlan brief
```

### How it works

(`show running-config interface` and `show vlan brief` are explained in “Since I moved desks, nothing works”.)

- A **voice VLAN** lets a desk phone and a PC share a single switch port while staying in separate VLANs. The PC stays in the access VLAN (`10`, `USERS`), and the phone uses the voice VLAN (`20`, `VOICE`).
- `show interfaces Ethernet0/1 switchport` prints every VLAN and switching setting on that one port. The output is long, so look first at `Access Mode VLAN` and `Voice VLAN`.

### What you should see

From `show interfaces Ethernet0/1 switchport`, keeping only the lines that matter:

```text
Name: Et0/1
Switchport: Enabled
Administrative Mode: static access
Operational Mode: static access
Access Mode VLAN: 10 (USERS)
Voice VLAN: none
```

- `Access Mode VLAN: 10 (USERS)` shows USER_PC is already in VLAN `10`.
- `Voice VLAN: none` shows no VLAN is set for a desk phone.

From `show running-config interface Ethernet0/1`:

```text
interface Ethernet0/1
 description USER_PC
 switchport access vlan 10
 switchport mode access
 spanning-tree portfast
end
```

There is no `switchport voice vlan` line on `Ethernet0/1`.

From `show vlan brief`, leaving out `default` and the `1002`–`1005` rows:

```text
VLAN Name   Status  Ports
10   USERS  active  Et0/1
20   VOICE  active
99   MGMT   active  Et0/2
```

VLAN `20` (`VOICE`) already exists on SW1, with no ports assigned to it yet.

### Why this matters

`Et0/1` is ready for the PC (`VLAN 10`), and VLAN `20` already exists for phones. The only missing piece is telling `Et0/1` to use VLAN `20` for voice.

## Add the voice VLAN

Configure VLAN `20` as the voice VLAN on `Ethernet0/1`. After `end`, wait about 10 seconds for the change to settle.

On SW1:

```
configure terminal
interface Ethernet0/1
switchport voice vlan 20
end
<!-- wait 10 -->
```

### How it works

(Configuration levels, `interface`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `switchport voice vlan 20` tells SW1 to use VLAN `20` for a desk phone plugged into this port. It leaves `switchport access vlan 10` untouched so the PC stays in VLAN `10`.

### What you should see

```text
SW1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW1(config)#interface Ethernet0/1
SW1(config-if)#switchport voice vlan 20
SW1(config-if)#end
```

The `%SYS-5-CONFIG_I` message appears afterward, only noting that the configuration changed.

### Why this matters

Setting `switchport voice vlan 20` prepares the port for the new phone without disconnecting USER_PC from VLAN `10`.

## Prove that it's fixed

Check `Ethernet0/1` and the VLAN list on SW1, then confirm USER_PC can still ping its gateway (`192.168.10.1`).

On SW1:

```
show interfaces Ethernet0/1 switchport
show vlan brief
```

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

From `show interfaces Ethernet0/1 switchport`, keeping only the lines that matter:

```text
Name: Et0/1
Switchport: Enabled
Administrative Mode: static access
Operational Mode: static access
Access Mode VLAN: 10 (USERS)
Voice VLAN: 20 (VOICE)
```

`Access Mode VLAN` is still `10 (USERS)`, and `Voice VLAN` is now `20 (VOICE)`.

From `show vlan brief`, leaving out `default` and the `1002`–`1005` rows:

```text
VLAN Name   Status  Ports
10   USERS  active  Et0/1
20   VOICE  active  Et0/1
99   MGMT   active  Et0/2
```

`Et0/1` now appears in both VLAN `10` (`USERS`) and VLAN `20` (`VOICE`).

From USER_PC:

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes
64 bytes from 192.168.10.1: seq=0 ttl=255 time=4.622 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=2.794 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=2.740 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=2.904 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.740/3.265/4.622 ms
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four replies return with `0% packet loss` and `ttl=255`.

### Why this matters

`Et0/1` is now ready for a desk phone on VLAN `20`, while the passing ping proves USER_PC still works normally in VLAN `10`.
