# “I can’t reach the management tools”

## See the problem for yourself

The management tools run on MGMT_PC (`192.168.99.100`). Ping it from USER_PC first. A ping with no replies takes about 13 seconds to finish, so wait until the prompt returns.

On USER_PC:

```
ping -c 4 192.168.99.100
```

### What you should see

```text
PING 192.168.99.100 (192.168.99.100): 56 data bytes

--- 192.168.99.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four messages are lost (`100% packet loss`).

### Why this matters

You now have a test that fails. When the same test works, you’re done.

## Check the first stop

USER_PC is in VLAN `10` and MGMT_PC is in VLAN `99`. (VLANs are explained in the lesson “What a VLAN does”.) Devices in different VLANs need a router to carry traffic between them, so ping USER_PC’s gateway on R1 (`192.168.10.1`).

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes
64 bytes from 192.168.10.1: seq=0 ttl=255 time=1.935 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=2.125 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=2.053 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=2.117 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.935/2.057/2.125 ms
```

All four replies return with `0% packet loss`.

### Why this matters

USER_PC, its switch port, and the cable from SW1 to R1 all work. The problem is further along the path.

## Check from the other side

Now ping MGMT_PC’s gateway (`192.168.99.1`) from MGMT_PC.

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

`100% packet loss`. MGMT_PC can’t reach its own gateway.

### Why this matters

That narrows the search: the fault is in VLAN `99`, either on SW1 or on R1 itself.

## Rule out the switch

Check the first four ports on SW1, and list its trunks.

On SW1:

```
show interfaces status | include Port|Et0/
show interfaces trunk
```

### How it works

(`show interfaces status | include Port|Et0/` is explained in “My PC is plugged in, but nothing loads”.)

- A **trunk** is a link that carries several VLANs over one cable.
- To keep those VLANs separate on the shared cable, the switch adds a small label with the VLAN number to each frame. That label is an **802.1Q tag** (also called `dot1q` or `dot1Q`).
- `show interfaces trunk` prints every active trunk in four short blocks:
  - First block: `Port`, `Mode` (`on` means set to trunk), `Encapsulation` (`802.1q`), `Status` (`trunking`), and `Native vlan` (explained in a later lab).
  - `Vlans allowed on trunk`: VLANs permitted across the link.
  - `Vlans allowed and active in management domain`: permitted VLANs that exist and are active on this switch.
  - `Vlans in spanning tree forwarding state and not pruned`: VLANs currently forwarding traffic.

### What you should see

From `show interfaces status | include Port|Et0/`, leaving out `Type` (`10/100/1000BaseTX`) and extra spaces so it fits:

```text
Port   Name         Status     Vlan   Duplex Speed
Et0/0  trunk to R1  connected  trunk  full   auto
Et0/1  USER_PC      connected  10     full   auto
Et0/2  MGMT_PC      connected  99     full   auto
Et0/3  unused       disabled   1      full   auto
```

`Et0/2` (`MGMT_PC`) is in VLAN `99`, and `Et0/0` (to R1) says `trunk`.

From `show interfaces trunk`, leaving out extra spaces in the first block so it fits:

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

`Et0/0` is trunking with `802.1q`, and VLANs `10,20,99` are allowed, active, and forwarding.

### Why this matters

SW1 places `MGMT_PC` in VLAN `99` and carries VLAN `99` across the trunk properly. Only R1 is left.

## Look at the router’s addresses

List `Ethernet0/0` and its parts on R1.

On R1:

```
show ip interface brief | include Interface|Ethernet0/0
```

### How it works

(`show ip interface brief` is explained in “I can print, but no websites open”, and `|` with `include` in “Which router is this switch connected to?” and “My PC is plugged in, but nothing loads”.)

- Rather than run one cable per VLAN, a router can split one physical port (`Ethernet0/0`) into virtual **subinterfaces**—one per VLAN. This setup is called “router-on-a-stick”.
- The number after the dot (`.10`, `.20`) matches the VLAN by convention so it is easy to read. The `encapsulation` line you will inspect next is what actually links each subinterface to its VLAN tag.
- The physical port `Ethernet0/0` stays `unassigned`, because each VLAN’s gateway address lives on its own subinterface.

### What you should see

Leaving out `OK?` and `Method` (`YES manual`, or `YES NVRAM` on `Ethernet0/0`) and extra spaces so it fits:

```text
Interface         IP-Address    Status  Protocol
Ethernet0/0       unassigned    up      up
Ethernet0/0.10    192.168.10.1  up      up
Ethernet0/0.20    192.168.20.1  up      up
```

`Ethernet0/0.10` has `192.168.10.1` and `Ethernet0/0.20` has `192.168.20.1`. There is no `Ethernet0/0.99` and no `192.168.99.1`.

### Why this matters

This is the cause, and it breaks both directions. A router knows only the networks it has an address in. R1 has no address in VLAN `99`, so it cannot forward USER_PC’s traffic there, and MGMT_PC’s gateway (`192.168.99.1`) does not exist.

## See how a working one is set up

Use the working subinterface for VLAN `10` as your example.

On R1:

```
show running-config interface Ethernet0/0.10
```

### How it works

(`show running-config interface` is explained in “Since I moved desks, nothing works”.)

- `encapsulation dot1Q 10` tells R1 that this subinterface receives frames carrying 802.1Q tag `10`, and tags outgoing replies with `10`.

### What you should see

Leaving out the header lines and `!`:

```text
interface Ethernet0/0.10
 description VLAN 10 users
 encapsulation dot1Q 10
 ip address 192.168.10.1 255.255.255.0
end
```

The two key lines are `encapsulation dot1Q 10` and `ip address 192.168.10.1 255.255.255.0` (the gateway address and mask for VLAN `10`).

### Why this matters

Copying a pattern that works on the same device is quicker and safer than writing the settings from memory.

## Add the missing subinterface

Create `Ethernet0/0.99` for VLAN `99` on R1. Check the number before pressing Enter: it is `0/0.99`.

On R1:

```
configure terminal
interface Ethernet0/0.99
description VLAN 99 management
encapsulation dot1Q 99
ip address 192.168.99.1 255.255.255.0
end
<!-- wait 15 -->
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”.)

- Typing `interface Ethernet0/0.99` creates the subinterface automatically and enters `R1(config-subif)#`.
- `description` sets a human-readable label.
- Enter `encapsulation dot1Q 99` before `ip address 192.168.99.1 255.255.255.0`. The router refuses an IP address on a subinterface until its VLAN tag is set.

### What you should see

```text
R1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
R1(config)#interface Ethernet0/0.99
R1(config-subif)#description VLAN 99 management
R1(config-subif)#encapsulation dot1Q 99
R1(config-subif)#ip address 192.168.99.1 255.255.255.0
R1(config-subif)#end
```

### Why this matters

The order matters: `encapsulation dot1Q 99` binds the subinterface to VLAN `99`, and `ip address` gives VLAN `99` its gateway.

## Check the router again

Wait about 15 seconds, then list `Ethernet0/0` and its subinterfaces again.

On R1:

```
show ip interface brief | include Interface|Ethernet0/0
```

### What you should see

During the wait, `%SYS-5-CONFIG_I` appears on its own, noting the configuration change.

Leaving out `OK?`, `Method`, and extra spaces so it fits:

```text
Interface         IP-Address    Status  Protocol
Ethernet0/0       unassigned    up      up
Ethernet0/0.10    192.168.10.1  up      up
Ethernet0/0.20    192.168.20.1  up      up
Ethernet0/0.99    192.168.99.1  up      up
```

`Ethernet0/0.99` now appears with `192.168.99.1`, `up`, and `up`.

### Why this matters

Check the change itself before you test the PCs. If the ping still fails, you know this part is right.

## Prove that it’s fixed

Repeat the ping you started with from USER_PC to MGMT_PC (`192.168.99.100`).

On USER_PC:

```
ping -c 4 192.168.99.100
```

### What you should see

```text
PING 192.168.99.100 (192.168.99.100): 56 data bytes
64 bytes from 192.168.99.100: seq=0 ttl=63 time=4.068 ms
64 bytes from 192.168.99.100: seq=1 ttl=63 time=2.482 ms
64 bytes from 192.168.99.100: seq=2 ttl=63 time=2.147 ms
64 bytes from 192.168.99.100: seq=3 ttl=63 time=2.556 ms

--- 192.168.99.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.147/2.813/4.068 ms
```

All four replies return with `0% packet loss` and `ttl=63` (one router crossed).

### Why this matters

This is what the user was trying to do. The ping crosses both VLANs and R1, so it tests the whole path.
