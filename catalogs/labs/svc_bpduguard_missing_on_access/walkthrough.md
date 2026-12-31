# Protect a user port if someone plugs in a switch

## Look at the ports to USER_PC and PHONE

Compare the running configuration and spanning-tree details of `Gi0/2` (`USER_PC`) with `Gi1/0` (`PHONE`).

On ACCESS1:

```
show running-config interface Gi0/2
show running-config interface Gi1/0
show spanning-tree interface Gi0/2 detail
show spanning-tree interface Gi1/0 detail
```

### How it works

(`show running-config interface`, `show spanning-tree interface ... detail`, PortFast, BPDUs, and BPDU Guard are explained in “Since I moved desks, nothing works”, “My PC takes ages to get online after I plug in”, “My desk port died after I plugged in a small switch”, and *How a switch port protects itself*.)

- On this switch image, PortFast shows as `spanning-tree portfast edge` on an access port (`The port is in the portfast edge mode`) and `spanning-tree portfast edge trunk` on the trunk port to `PHONE` (`The port is in the portfast edge trunk mode`).
- When BPDU Guard is enabled on a port, `show spanning-tree interface <port> detail` prints the line `Bpdu guard is enabled`. When it is off, that line is missing.

### What you should see

From `show running-config interface Gi0/2`, leaving out the header lines and `!`:

```text
interface GigabitEthernet0/2
 description USER_PC
 switchport access vlan 10
 switchport mode access
 switchport port-security maximum 2
 switchport port-security violation restrict
 switchport port-security
 negotiation auto
 spanning-tree portfast edge
end
```

From `show running-config interface Gi1/0`, leaving out the header lines and `!`:

```text
interface GigabitEthernet1/0
 description PHONE
 switchport trunk allowed vlan 10,20
 switchport trunk encapsulation dot1q
 switchport trunk native vlan 10
 switchport mode trunk
 switchport port-security maximum 3
 switchport port-security
 negotiation auto
 spanning-tree portfast edge trunk
 spanning-tree bpduguard enable
end
```

From `show spanning-tree interface Gi0/2 detail`, keeping the key lines:

```text
 Port 3 (GigabitEthernet0/2) of VLAN0010 is designated forwarding 
   The port is in the portfast edge mode
   Link type is point-to-point by default
   BPDU: sent 47, received 0
```

From `show spanning-tree interface Gi1/0 detail` (printed once for `VLAN0010` and once for `VLAN0020`), keeping the key lines for `VLAN0010`:

```text
 Port 5 (GigabitEthernet1/0) of VLAN0010 is designated forwarding 
   The port is in the portfast edge trunk mode
   Link type is point-to-point by default
   Bpdu guard is enabled
   BPDU: sent 44, received 0
```

(Your `BPDU: sent` counts will differ.)

- `Gi0/2` has `spanning-tree portfast edge` but is missing `spanning-tree bpduguard enable`—and `Bpdu guard is enabled` is absent from its detail output.
- `Gi1/0` has both `spanning-tree portfast edge trunk` and `spanning-tree bpduguard enable`, and shows `Bpdu guard is enabled` on both `VLAN0010` and `VLAN0020`.

### Why this matters

`Gi0/2` skips spanning tree’s waiting states because of PortFast, yet nothing turns it off if someone plugs a switch into that wall jack.

## See that the network works right now

Confirm that `USER_PC` and `PHONE` can both reach their gateways before you add the guard.

On USER_PC:

```
ping -c 4 10.130.10.1
```

On PHONE:

```
ping 10.130.20.1
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”.)

From `USER_PC`:

```text
PING 10.130.10.1 (10.130.10.1): 56 data bytes
64 bytes from 10.130.10.1: seq=0 ttl=255 time=15.321 ms
64 bytes from 10.130.10.1: seq=1 ttl=255 time=12.781 ms
64 bytes from 10.130.10.1: seq=2 ttl=255 time=15.978 ms
64 bytes from 10.130.10.1: seq=3 ttl=255 time=22.287 ms

--- 10.130.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 12.781/16.591/22.287 ms
```

From `PHONE`:

```text
PHONE#ping 10.130.20.1
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.130.20.1, timeout is 2 seconds:
.!!!!
Success rate is 80 percent (4/5), round-trip min/avg/max = 14/18/27 ms
```

Both devices reach their gateways (`0% packet loss` from `USER_PC`, and `.!!!!`, `4/5`, from `PHONE`, where the first packet is lost while the devices learn each other’s hardware addresses).

### Why this matters

Hardening should not interrupt working users. Having a working baseline lets you prove `USER_PC` stays online after you enable BPDU Guard.

## Turn BPDU Guard on for the port to USER_PC

Enable BPDU Guard on `Gi0/2` so it matches `Gi1/0`.

On ACCESS1:

```
configure terminal
interface Gi0/2
spanning-tree bpduguard enable
end
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `spanning-tree bpduguard enable` turns on BPDU Guard for `Gi0/2` only. If a switch ever sends a BPDU into `Gi0/2`, `ACCESS1` puts the port into `err-disabled`.

### What you should see

```text
ACCESS1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
ACCESS1(config)#interface Gi0/2
ACCESS1(config-if)#spanning-tree bpduguard enable
ACCESS1(config-if)#end
```

### Why this matters

`Gi0/2` keeps PortFast for fast PC startup while gaining protection against accidental switches.

## Prove that the port is protected

Read `Gi0/2`’s running configuration and spanning-tree details, then ping the gateway from `USER_PC`.

On ACCESS1:

```
show running-config interface Gi0/2
show spanning-tree interface Gi0/2 detail
```

On USER_PC:

```
ping -c 4 10.130.10.1
```

### What you should see

A `%SYS-5-CONFIG_I: Configured from console by console` line may appear right after `Building configuration...`; ignore it when reading the interface settings.

From `show running-config interface Gi0/2`, leaving out the header lines and `!`:

```text
interface GigabitEthernet0/2
 description USER_PC
 switchport access vlan 10
 switchport mode access
 switchport port-security maximum 2
 switchport port-security violation restrict
 switchport port-security
 negotiation auto
 spanning-tree portfast edge
 spanning-tree bpduguard enable
end
```

From `show spanning-tree interface Gi0/2 detail`, keeping the key lines:

```text
 Port 3 (GigabitEthernet0/2) of VLAN0010 is designated forwarding 
   The port is in the portfast edge mode
   Link type is point-to-point by default
   Bpdu guard is enabled
   BPDU: sent 57, received 0
```

From `USER_PC`:

```text
PING 10.130.10.1 (10.130.10.1): 56 data bytes
64 bytes from 10.130.10.1: seq=0 ttl=255 time=11.217 ms
64 bytes from 10.130.10.1: seq=1 ttl=255 time=16.899 ms
64 bytes from 10.130.10.1: seq=2 ttl=255 time=12.682 ms
64 bytes from 10.130.10.1: seq=3 ttl=255 time=13.499 ms

--- 10.130.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 11.217/13.574/16.899 ms
```

- `Gi0/2` now shows `spanning-tree bpduguard enable` and `Bpdu guard is enabled`, with `BPDU: sent 57, received 0`.
- `USER_PC` still reaches `10.130.10.1` with `0% packet loss`.

### Why this matters

`Gi0/2` stays up for `USER_PC` because a PC does not send BPDUs, and it is now protected if a switch is plugged in later.
