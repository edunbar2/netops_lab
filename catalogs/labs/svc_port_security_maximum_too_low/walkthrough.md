# “My desk phone can’t make calls”

## See what the phone can reach

Test whether `PHONE` can reach both the user VLAN gateway (`10.130.10.1`) and the voice VLAN gateway (`10.130.20.1`).

On PHONE:

```
ping 10.130.10.1
ping 10.130.20.1
```

### What you should see

(`ping` from a Cisco device is explained in “I can’t reach the shared folder on the other side”.)

```text
PHONE#ping 10.130.10.1
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.130.10.1, timeout is 2 seconds:
.!!!!
Success rate is 80 percent (4/5), round-trip min/avg/max = 9/10/15 ms
PHONE#ping 10.130.20.1
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.130.20.1, timeout is 2 seconds:
.....
Success rate is 0 percent (0/5)
```

- `10.130.10.1` answers four out of five pings (`.!!!!`; the first packet is lost while the devices learn each other’s hardware addresses).
- `10.130.20.1` fails completely (`.....`, `0 percent (0/5)`), and takes about `10` seconds to give up.

### Why this matters

`PHONE` reaches the user network gateway but not the voice network gateway. That gives you a failing test to repeat after your fix.

## Look at the port to PHONE

Check which port connects to `PHONE`, read the port-security summary and `Gi1/0` details, and inspect `Gi1/0`’s running configuration.

On ACCESS1:

```
show interfaces status
show port-security
show port-security interface Gi1/0
show running-config interface Gi1/0
```

### How it works

(`show interfaces status`, `show running-config interface`, port security, `show port-security`, and `show port-security interface` are explained in “My desk connection is stuck at an old speed”, “Since I moved desks, nothing works”, *How a switch port protects itself*, and “My port stopped working when I plugged in a new laptop”.)

- The default port-security limit is `1` MAC address, so IOS omits `switchport port-security maximum 1` from `show running-config interface`. You see it in `show port-security` (`MaxSecureAddr`) and `show port-security interface` (`Maximum MAC Addresses`).
- A desk phone port carries two VLANs—here a native data VLAN (`10`) and a voice VLAN (`20`)—so port security needs room for more than one address across those VLANs.
- Compare `Gi1/0` (`MaxSecureAddr 1`) against `Gi0/2` (`USER_PC`), which allows `2`. Because `CurrentAddr` already equals `MaxSecureAddr` (`1`), extra traffic from the second VLAN does not get through, even though `SecurityViolation` stays `0`.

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

From `show port-security`, leaving out the two footer limit lines:

```text
Secure Port  MaxSecureAddr  CurrentAddr  SecurityViolation  Security Action
                (Count)       (Count)          (Count)
---------------------------------------------------------------------------
      Gi0/2              2            1                  0         Restrict
      Gi1/0              1            1                  0         Shutdown
```

From `show port-security interface Gi1/0`:

```text
Port Security              : Enabled
Port Status                : Secure-up
Violation Mode             : Shutdown
Aging Time                 : 0 mins
Aging Type                 : Absolute
SecureStatic Address Aging : Disabled
Maximum MAC Addresses      : 1
Total MAC Addresses        : 1
Configured MAC Addresses   : 0
Sticky MAC Addresses       : 0
Last Source Address:Vlan   : aabb.cc00.0c00:10
Security Violation Count   : 0
```

From `show running-config interface Gi1/0`, leaving out the header lines and `!`:

```text
interface GigabitEthernet1/0
 description PHONE
 switchport trunk allowed vlan 10,20
 switchport trunk encapsulation dot1q
 switchport trunk native vlan 10
 switchport mode trunk
 switchport port-security
 negotiation auto
 spanning-tree portfast edge trunk
 spanning-tree bpduguard enable
end
```

- `Gi1/0` carries VLANs `10` (native) and `20`, and `Last Source Address:Vlan` shows `aabb.cc00.0c00:10` (VLAN `10`). Your MAC address may differ.
- `MaxSecureAddr` is `1` and `CurrentAddr` is already `1`, with `SecurityViolation` still `0`.

### Why this matters

`Gi1/0` is full at `1` address, taken by VLAN `10`. That explains why `PHONE` reaches `10.130.10.1` but not `10.130.20.1` without incrementing the violation counter.

## Give the port room for both VLANs of the phone

Clear the old maximum setting and set `Gi1/0` to allow `3` MAC addresses. Wait about 10 seconds before you check.

On ACCESS1:

```
configure terminal
interface Gi1/0
no switchport port-security maximum
switchport port-security maximum 3
end
<!-- wait 10 -->
```

### How it works

(Configuration levels, `no`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `no switchport port-security maximum` resets the port’s address limit back to default.
- `switchport port-security maximum 3` raises the cap to `3` while keeping `switchport port-security` enabled, giving both VLANs on `PHONE` room without removing port security.

### What you should see

```text
ACCESS1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
ACCESS1(config)#interface Gi1/0
ACCESS1(config-if)#no switchport port-security maximum
ACCESS1(config-if)#switchport port-security maximum 3
ACCESS1(config-if)#end
```

Wait about 10 seconds before verifying.

### Why this matters

Raising the maximum keeps port security on while letting `PHONE` communicate in both VLAN `10` and VLAN `20`.

## Prove that it’s fixed

Repeat the ping from `PHONE` to the voice gateway (`10.130.20.1`), then check `Gi1/0` and the port-security summary on `ACCESS1`.

On PHONE:

```
ping 10.130.20.1
```

On ACCESS1:

```
show port-security interface Gi1/0
show port-security
```

### What you should see

From `PHONE`:

```text
PHONE#ping 10.130.20.1
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.130.20.1, timeout is 2 seconds:
.!!!!
Success rate is 80 percent (4/5), round-trip min/avg/max = 13/19/25 ms
```

Four out of five replies return (`.!!!!`); the first packet is lost while the devices learn each other’s hardware addresses.

On `ACCESS1`, a `%SYS-5-CONFIG_I: Configured from console by console` line may appear by itself before the commands.

From `show port-security interface Gi1/0`:

```text
Port Security              : Enabled
Port Status                : Secure-up
Violation Mode             : Shutdown
Aging Time                 : 0 mins
Aging Type                 : Absolute
SecureStatic Address Aging : Disabled
Maximum MAC Addresses      : 3
Total MAC Addresses        : 1
Configured MAC Addresses   : 0
Sticky MAC Addresses       : 0
Last Source Address:Vlan   : aabb.cc00.0c00:10
Security Violation Count   : 0
```

From `show port-security`, leaving out the two footer limit lines:

```text
Secure Port  MaxSecureAddr  CurrentAddr  SecurityViolation  Security Action
                (Count)       (Count)          (Count)
---------------------------------------------------------------------------
      Gi0/2              2            1                  0         Restrict
      Gi1/0              3            1                  0         Shutdown
```

- `Port Security` is still `Enabled`, and `Maximum MAC Addresses` / `MaxSecureAddr` on `Gi1/0` is now `3`.
- Notice that `Total MAC Addresses` still reads `1` and `Last Source Address:Vlan` still shows `aabb.cc00.0c00:10` right after the ping; the passing ping to `10.130.20.1` confirms the voice VLAN now works.

### Why this matters

`PHONE` can now reach `10.130.20.1` while `Gi1/0` keeps port security turned on with a maximum of `3`.
