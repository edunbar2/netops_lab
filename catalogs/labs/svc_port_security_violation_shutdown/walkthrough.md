# “A user port turns off completely when devices change”

## See that the network works for now

Confirm that `USER_PC` can reach its gateway (`10.130.10.1`) before you change anything.

On USER_PC:

```
ping -c 4 10.130.10.1
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”.)

```text
PING 10.130.10.1 (10.130.10.1): 56 data bytes
64 bytes from 10.130.10.1: seq=0 ttl=255 time=13.323 ms
64 bytes from 10.130.10.1: seq=1 ttl=255 time=13.890 ms
64 bytes from 10.130.10.1: seq=2 ttl=255 time=28.266 ms
64 bytes from 10.130.10.1: seq=3 ttl=255 time=19.192 ms

--- 10.130.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 13.323/18.667/28.266 ms
```

All four replies return with `0% packet loss`. Your round-trip times will differ.

### Why this matters

This problem is about what happens when an extra device connects, not a broken link right now. Checking first gives you a working baseline to confirm again after your change.

## Look at what the port to USER_PC does when a device breaks its rule

Find `USER_PC`’s port on `ACCESS1`, then read its port-security status and running configuration.

On ACCESS1:

```
show interfaces status
show port-security
show port-security interface Gi0/2
show running-config interface Gi0/2
```

### How it works

(`show interfaces status` is explained in “My desk connection is stuck at an old speed”, `show running-config interface` in “Since I moved desks, nothing works”, and port security, `show port-security`, `show port-security interface`, and the `protect`/`restrict`/`shutdown` modes in *How a switch port protects itself* and “My port stopped working when I plugged in a new laptop”.)

- When a port uses the default violation mode (`shutdown`), IOS omits the `switchport port-security violation` line from `show running-config interface`. You have to check `show port-security` or `show port-security interface` to see the active mode.

### What you should see

From `show interfaces status`, keeping the connected ports:

```text
Port      Name               Status       Vlan       Duplex  Speed Type 
Gi0/0     trusted uplink to  connected    trunk      a-full   auto RJ45
Gi0/1     trusted uplink to  connected    trunk      a-full   auto RJ45
Gi0/2     USER_PC            connected    10         a-full   auto RJ45
Gi0/3     DHCP_SERVER        connected    99         a-full   auto RJ45
Gi1/0     PHONE              connected    trunk      a-full   auto RJ45
```

`USER_PC` is on `Gi0/2` in VLAN `10`.

From `show port-security`, leaving out the two footer limit lines:

```text
Secure Port  MaxSecureAddr  CurrentAddr  SecurityViolation  Security Action
                (Count)       (Count)          (Count)
---------------------------------------------------------------------------
      Gi0/2              2            1                  0         Shutdown
      Gi1/0              3            1                  0         Shutdown
```

From `show port-security interface Gi0/2`:

```text
Port Security              : Enabled
Port Status                : Secure-up
Violation Mode             : Shutdown
Aging Time                 : 0 mins
Aging Type                 : Absolute
SecureStatic Address Aging : Disabled
Maximum MAC Addresses      : 2
Total MAC Addresses        : 1
Configured MAC Addresses   : 0
Sticky MAC Addresses       : 0
Last Source Address:Vlan   : 0242.577b.4b00:10
Security Violation Count   : 0
```

From `show running-config interface Gi0/2`, leaving out the header lines and `!`:

```text
interface GigabitEthernet0/2
 description USER_PC
 switchport access vlan 10
 switchport mode access
 switchport port-security maximum 2
 switchport port-security
 negotiation auto
 spanning-tree portfast edge
 spanning-tree bpduguard enable
end
```

- `Gi0/2` allows `2` MAC addresses (`Maximum MAC Addresses : 2`) and currently sees `1` (`0242.577b.4b00:10`; your learned MAC address may differ).
- There is no `switchport port-security violation` line in the running configuration, so `Violation Mode` defaults to `Shutdown`.

### Why this matters

If a third MAC address arrives on `Gi0/2`, `Shutdown` will turn the entire port off and disconnect `USER_PC` too. Leave `Gi1/0` (`PHONE`) alone—this ticket is about `USER_PC` on `Gi0/2`.

## Drop the extra device instead of shutting the port down

Change the violation mode on `Gi0/2` to `restrict`.

On ACCESS1:

```
configure terminal
interface Gi0/2
switchport port-security violation restrict
end
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `switchport port-security violation restrict` replaces the default `shutdown` behavior on `Gi0/2`. Frames from any extra MAC address are dropped and counted (with alerts sent), while `USER_PC` stays connected.

### What you should see

```text
ACCESS1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
ACCESS1(config)#interface Gi0/2
ACCESS1(config-if)#switchport port-security violation restrict
ACCESS1(config-if)#end
```

### Why this matters

`restrict` stops unauthorized devices without letting them take down the legitimate user’s port, and it still raises the violation count and logs the event.

## Prove that it’s fixed

Check `Gi0/2` and the port-security summary on `ACCESS1`, then re-test `USER_PC`’s gateway ping.

On ACCESS1:

```
show port-security interface Gi0/2
show port-security
```

On USER_PC:

```
ping -c 4 10.130.10.1
```

### What you should see

From `show port-security interface Gi0/2`:

```text
Port Security              : Enabled
Port Status                : Secure-up
Violation Mode             : Restrict
Aging Time                 : 0 mins
Aging Type                 : Absolute
SecureStatic Address Aging : Disabled
Maximum MAC Addresses      : 2
Total MAC Addresses        : 1
Configured MAC Addresses   : 0
Sticky MAC Addresses       : 0
Last Source Address:Vlan   : 0242.577b.4b00:10
Security Violation Count   : 0
```

A `%SYS-5-CONFIG_I: Configured from console by console` line may appear right after; it only notes that the configuration changed.

From `show port-security`, leaving out the two footer limit lines:

```text
Secure Port  MaxSecureAddr  CurrentAddr  SecurityViolation  Security Action
                (Count)       (Count)          (Count)
---------------------------------------------------------------------------
      Gi0/2              2            1                  0         Restrict
      Gi1/0              3            1                  0         Shutdown
```

- `Gi0/2` still shows `Port Status : Secure-up` and `Maximum MAC Addresses : 2`, and `Violation Mode` / `Security Action` now says `Restrict`.
- `Gi1/0` is unchanged (`Shutdown`).

From `USER_PC`:

```text
PING 10.130.10.1 (10.130.10.1): 56 data bytes
64 bytes from 10.130.10.1: seq=0 ttl=255 time=98.544 ms
64 bytes from 10.130.10.1: seq=1 ttl=255 time=15.245 ms
64 bytes from 10.130.10.1: seq=2 ttl=255 time=21.015 ms
64 bytes from 10.130.10.1: seq=3 ttl=255 time=19.233 ms

--- 10.130.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 15.245/38.509/98.544 ms
```

All four replies return with `0% packet loss`.

### Why this matters

`Gi0/2` keeps port security active with a limit of `2` MAC addresses, now drops and counts unauthorized traffic in `Restrict` mode instead of shutting the port down, and `USER_PC` still reaches its gateway.
