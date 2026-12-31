# “My port stopped working when I plugged in a new laptop”

## See the problem for yourself

Ask PC1 to ping its gateway (`192.168.10.1`). A ping with no replies takes about `13` seconds.

On PC1:

```
ping -c 4 192.168.10.1
```

### What you should see

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four messages are lost (`100% packet loss`).

### Why this matters

You now have a failing test to repeat after your fix.

## Look at the port

Check SW1’s port status table, port-security summary, `Ethernet0/1` port-security details, `Ethernet0/1` running config, and PC1’s own MAC address.

On SW1:

```
show interfaces status
show port-security
show port-security interface Ethernet0/1
show running-config interface Ethernet0/1
```

On PC1:

```
ip addr show eth0
```

### How it works

(`show interfaces status` is explained in “My desk connection is stuck at an old speed”, `show running-config interface` in “Since I moved desks, nothing works”, and `ip addr show eth0` in “I can print, but no websites open”.)

- **Port security** limits how many—and which—MAC addresses may connect to a switch port.
- **`err-disabled`** is a software shutoff state: when a rule is violated, the switch stops traffic on that port until you fix the cause and restart the port (`shutdown`, then `no shutdown`).
- `show port-security` summarizes every port with port security enabled, its maximum address count, current count, violation count, and action (`Shutdown`).
- `show port-security interface Ethernet0/1` prints the full port-security status for that one port, including `Port Status` and the last MAC address that sent traffic.

### What you should see

From `show interfaces status`, leaving out `Type` (`10/100/1000BaseTX`) and the unused `Et1/0` to `Et7/3` rows:

```text
Port   Name    Status        Vlan  Duplex  Speed
Et0/0  to R1   connected     10    full    auto
Et0/1  PC1     err-disabled  10    full    auto
Et0/2  PC2     connected     10    full    auto
Et0/3  unused  disabled      1     full    auto
```

`Et0/1` says `err-disabled`.

From `show port-security`, leaving out the two footer limit lines:

```text
Secure Port  MaxSecureAddr  CurrentAddr  SecurityViolation  Security Action
                (Count)       (Count)          (Count)
---------------------------------------------------------------------------
      Et0/1              1            1                  1         Shutdown
```

From `show port-security interface Ethernet0/1`, keeping the key lines:

```text
Port Security              : Enabled
Port Status                : Secure-shutdown
Violation Mode             : Shutdown
Maximum MAC Addresses      : 1
Total MAC Addresses        : 1
Configured MAC Addresses   : 1
Sticky MAC Addresses       : 0
Last Source Address:Vlan   : 0242.d3f5.ed00:10
Security Violation Count   : 1
```

From `show running-config interface Ethernet0/1`:

```text
interface Ethernet0/1
 description PC1
 switchport access vlan 10
 switchport mode access
 switchport port-security mac-address 0000.1111.2222
 switchport port-security
 spanning-tree portfast
end
```

From PC1’s `ip addr show eth0`, showing only the `link/ether` and `inet` lines:

```text
    link/ether 02:42:d3:f5:ed:00 brd ff:ff:ff:ff:ff:ff
    inet 192.168.10.101/24 scope global eth0
```

- Notice the MAC address format difference: Linux writes colons (`02:42:d3:f5:ed:00`), while Cisco writes dots in groups of four (`0242.d3f5.ed00`, followed by `:10` for VLAN `10`). They are the same address.
- `Ethernet0/1` only allows `1` MAC address and is locked to `0000.1111.2222` (the old computer). When PC1 sent traffic from `0242.d3f5.ed00`, port security shut the port down into `err-disabled` (`Secure-shutdown`).

### Why this matters

You found the exact mismatch: the new PC’s MAC address does not match the old address pinned on `Ethernet0/1`.

## Remove the old address and restart the port

Remove the old `0000.1111.2222` entry, then shut the port down and bring it back up to clear `err-disabled`. After `end`, wait about `45` seconds.

On SW1:

```
configure terminal
interface Ethernet0/1
no switchport port-security mac-address 0000.1111.2222
shutdown
no shutdown
end
<!-- wait 45 -->
```

### How it works

(`no`, `shutdown`, `no shutdown`, configuration levels, and `end` are explained in “I can’t reach the shared folder on the other side” and “My PC takes ages to get online after I plug in”.)

- `no switchport port-security mac-address 0000.1111.2222` removes the old MAC address while leaving `switchport port-security` enabled.
- Removing the old address alone does not recover an `err-disabled` port, so `shutdown` followed by `no shutdown` restarts it.

### What you should see

```text
SW1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW1(config)#interface Ethernet0/1
SW1(config-if)#no switchport port-security mac-address 0000.1111.2222
SW1(config-if)#shutdown
SW1(config-if)#no shutdown
SW1(config-if)#end
```

During the wait, `%SYS-5-CONFIG_I`, `%LINK-3-UPDOWN` (changed to `up`), and `%LINEPROTO-5-UPDOWN` (changed to `up`) appear on their own.

### Why this matters

`Ethernet0/1` stays protected by port security (still limiting to `1` MAC address), but now clears the old entry and accepts the new PC.

## Prove that it's fixed

Repeat the ping from PC1 to `192.168.10.1`, then check `show port-security interface Ethernet0/1`.

On PC1:

```
ping -c 4 192.168.10.1
```

On SW1:

```
show port-security interface Ethernet0/1
```

### What you should see

From PC1:

```text
PING 192.168.10.1 (192.168.10.1): 56 data bytes
64 bytes from 192.168.10.1: seq=0 ttl=255 time=3.367 ms
64 bytes from 192.168.10.1: seq=1 ttl=255 time=2.004 ms
64 bytes from 192.168.10.1: seq=2 ttl=255 time=1.756 ms
64 bytes from 192.168.10.1: seq=3 ttl=255 time=2.054 ms

--- 192.168.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.756/2.295/3.367 ms
```

From SW1, keeping the key lines:

```text
Port Security              : Enabled
Port Status                : Secure-up
Violation Mode             : Shutdown
Maximum MAC Addresses      : 1
Total MAC Addresses        : 1
Configured MAC Addresses   : 0
Sticky MAC Addresses       : 0
Last Source Address:Vlan   : 0242.d3f5.ed00:10
Security Violation Count   : 1
```

- `Port Status` is now `Secure-up`.
- `Configured MAC Addresses` is `0`, `Total MAC Addresses` is `1` (PC1), and `Port Security` is still `Enabled`.
- `Security Violation Count` stays at `1` from the earlier violation, which is normal.

### Why this matters

A passing ping and `Secure-up` status confirm PC1 is back online while port security still limits the port to one device.
