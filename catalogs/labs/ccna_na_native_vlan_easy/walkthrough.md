# “Our management PCs dropped off after last night’s change”

## See the problem for yourself

Ask MGMT_PC to ping its gateway (`192.168.99.1`). A ping with no replies takes about 13 seconds to finish, so wait until the prompt returns.

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

### What you should see

```text
PING 192.168.99.1 (192.168.99.1): 56 data bytes

--- 192.168.99.1 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four messages are lost (`100% packet loss`).

### Why this matters

Always repeat the failure before you fix it. Later, the same test proves that your fix worked.

## Test a PC that works

MGMT_PC is in VLAN `99` and USER_PC is in VLAN `10`. (VLANs are explained in the lesson “What a VLAN does”.) USER_PC uses the same switch, the same cable to R1, and the same router.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes
64 bytes from 192.168.10.1: seq=0 ttl=255 time=2.642 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=1.149 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=1.383 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=1.104 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.104/1.569/2.642 ms
```

All four replies return with `0% packet loss`.

### Why this matters

One working PC rules out a lot. SW1, R1, and the cable between them all work, so look for something different about VLAN `99`: MGMT_PC’s own port, or how the trunk treats VLAN `99`.

## Check the ports on the switch

List the first four ports on SW1.

On SW1:

```
show interfaces status | include Port|Et0/
```

### What you should see

Leaving out `Type` (`10/100/1000BaseTX`) and extra spaces so it fits:

```text
Port   Name         Status     Vlan   Duplex Speed
Et0/0  trunk to R1  connected  trunk  full   auto
Et0/1  USER_PC      connected  10     full   auto
Et0/2  MGMT_PC      connected  99     full   auto
Et0/3  unused       disabled   1      full   auto
```

(`show interfaces status | include Port|Et0/` is explained in “My PC is plugged in, but nothing loads”.) `Et0/2` (`MGMT_PC`) is in VLAN `99`, and `Et0/0` (to R1) says `trunk`.

### Why this matters

MGMT_PC’s own port is right, so check the trunk next. You know it works for VLAN `10`, but a trunk can treat one VLAN differently from the others.

## Look at the trunk

Check SW1’s trunk settings, especially the `Native vlan` column.

On SW1:

```
show interfaces trunk
```

### How it works

(Trunks, 802.1Q tags, and `show interfaces trunk` are explained in “I can’t reach the management tools”.)

- On an 802.1Q trunk, one VLAN is the exception to tagging: the **native VLAN** travels across the cable **without** a VLAN tag.
- By default, the native VLAN is `1`.
- Both ends of a trunk must agree on the native VLAN. If one end sends a VLAN untagged and the other expects a tag for it, traffic for that VLAN drops.

### What you should see

Leaving out extra spaces in the first block so it fits:

```text
Port   Mode  Encapsulation  Status    Native vlan
Et0/0  on    802.1q         trunking  99

Port   Vlans allowed on trunk
Et0/0  10,20,99

Port   Vlans allowed and active in management domain
Et0/0  10,20,99

Port   Vlans in spanning tree forwarding state and not pruned
Et0/0  10,20,99
```

`Et0/0` is trunking with VLANs `10,20,99` allowed, active, and forwarding, but `Native vlan` is `99` instead of `1`.

### Why this matters

Because the native VLAN is `99`, SW1 sends VLAN `99` traffic to R1 without a tag. Check whether R1 expects a tag.

## See what the router expects

Read the running settings of R1’s subinterface for VLAN `99` (`Ethernet0/0.99`).

On R1:

```
show running-config interface Ethernet0/0.99
```

### What you should see

(`show running-config interface` is explained in “Since I moved desks, nothing works”, and `encapsulation dot1Q` in “I can’t reach the management tools”.) Leaving out the header lines and `!`:

```text
interface Ethernet0/0.99
 description VLAN 99 management
 encapsulation dot1Q 99
 ip address 192.168.99.1 255.255.255.0
end
```

`encapsulation dot1Q 99` tells R1 to accept VLAN `99` only with tag `99`.

### Why this matters

Now you have the cause. SW1 sends VLAN `99` without a tag, while R1 expects it tagged `99`.

## Undo the change on the trunk

Remove the native VLAN override on `Ethernet0/0` so SW1 returns to the default (`1`).

On SW1:

```
configure terminal
interface Ethernet0/0
no switchport trunk native vlan
end
<!-- wait 40 -->
```

### How it works

(Configuration levels, `no`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `no switchport trunk native vlan` clears the custom native VLAN setting and restores the default native VLAN (`1`).

### What you should see

```text
SW1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW1(config)#interface Ethernet0/0
SW1(config-if)#no switchport trunk native vlan
SW1(config-if)#end
```

### Why this matters

You could also change R1 to match. Because SW1 was changed last night and worked before that, undoing the change on SW1 is the safer choice.

## Check the trunk again

Wait about 40 seconds, then check `show interfaces trunk` again.

On SW1:

```
show interfaces trunk
```

### What you should see

During the wait, `%SYS-5-CONFIG_I` appears on its own. Leaving out extra spaces in the first block so it fits:

```text
Port   Mode  Encapsulation  Status    Native vlan
Et0/0  on    802.1q         trunking  1

Port   Vlans allowed on trunk
Et0/0  10,20,99

Port   Vlans allowed and active in management domain
Et0/0  10,20,99

Port   Vlans in spanning tree forwarding state and not pruned
Et0/0  10,20,99
```

`Native vlan` on `Et0/0` is back to `1`, so VLAN `99` is sent tagged again like VLANs `10` and `20`.

### Why this matters

Check the change itself before testing the PCs. If the ping still fails, you know the native VLAN is right and can look elsewhere.

## Prove that it’s fixed

Test MGMT_PC first, then USER_PC to be sure you didn’t break the working VLAN.

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

From MGMT_PC:

```text
PING 192.168.99.1 (192.168.99.1): 56 data bytes
64 bytes from 192.168.99.1: seq=0 ttl=255 time=2.194 ms
64 bytes from 192.168.99.1: seq=1 ttl=255 time=1.674 ms
64 bytes from 192.168.99.1: seq=2 ttl=255 time=1.699 ms
64 bytes from 192.168.99.1: seq=3 ttl=255 time=1.608 ms

--- 192.168.99.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.608/1.793/2.194 ms
```

From USER_PC:

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes
64 bytes from 192.168.10.1: seq=0 ttl=255 time=1.780 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=1.284 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=1.314 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=1.352 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.284/1.432/1.780 ms
```

Both PCs get four replies and `0% packet loss`.

### Why this matters

Your change was on a cable both PCs share. Testing USER_PC too confirms you fixed VLAN `99` without breaking VLAN `10`.
