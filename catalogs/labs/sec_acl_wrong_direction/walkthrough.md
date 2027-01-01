# “My PC can’t reach the other group’s PC”

## See the problem for yourself

Check whether `PC1` can reach its own gateway (`10.10.10.1`) and `PC2` (`10.10.20.102`), and whether `PC2` can reach `PC1` (`10.10.10.101`). Each ping with no replies takes about `13` seconds.

On PC1:

```
ping -c 4 10.10.10.1
ping -c 4 10.10.20.102
```

On PC2:

```
ping -c 4 10.10.10.101
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”.)

From `PC1`:

```text
/ # ping -c 4 10.10.10.1
PING 10.10.10.1 (10.10.10.1): 56 data bytes
64 bytes from 10.10.10.1: seq=1 ttl=255 time=2.856 ms
64 bytes from 10.10.10.1: seq=2 ttl=255 time=2.201 ms
64 bytes from 10.10.10.1: seq=3 ttl=255 time=2.439 ms

--- 10.10.10.1 ping statistics ---
4 packets transmitted, 3 packets received, 25% packet loss
round-trip min/avg/max = 2.201/2.498/2.856 ms
/ # ping -c 4 10.10.20.102
PING 10.10.20.102 (10.10.20.102): 56 data bytes

--- 10.10.20.102 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

From `PC2`:

```text
/ # ping -c 4 10.10.10.101
PING 10.10.10.101 (10.10.10.101): 56 data bytes

--- 10.10.10.101 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

- `PC1` reaches its gateway (`3` of `4` replies; the first packet is lost while the devices learn each other’s hardware addresses).
- Both pings between `PC1` and `PC2` lose `100%` of their packets.

### Why this matters

`PC1` can talk to its gateway, so the problem happens when traffic crosses between VLAN `10` and VLAN `20`.

## Look for a filter on the VLAN 10 gateway

Inspect the access lists on `DIST1`, check which list is applied to `Vlan10`, and view `Vlan10`’s running configuration.

On DIST1:

```
show access-lists
show ip interface Vlan10
show running-config interface Vlan10
```

### How it works

(Extended access lists, `in` and `out`, `show access-lists`, `show ip interface`, and `show running-config interface` are explained in “We blocked that traffic, but it still gets through” and “Since I moved desks, nothing works”.)

- On this switch image, `show access-lists` also lists built-in entries (`implicit_deny`, `implicit_permit`, `meraki-fqdn-dns`, `implicit_deny_v6`, and `implicit_permit_v6`). Leave those alone and focus on named rules added for this network, such as `USERS10_FILTER`.

### What you should see

From `show access-lists`:

```text
Extended IP access list USERS10_FILTER
    10 deny ip 10.10.10.0 0.0.0.255 10.10.20.0 0.0.0.255 (7 matches)
    20 permit ip any any (43 matches)
Extended IP access list implicit_deny
    10 deny ip any any
Extended IP access list implicit_permit
    10 permit ip any any
Extended IP access list meraki-fqdn-dns
IPv6 access list implicit_deny_v6
    deny ipv6 any any sequence 10
IPv6 access list implicit_permit_v6
    permit ipv6 any any sequence 10
```

From `show ip interface Vlan10`, keeping the key lines:

```text
Vlan10 is up, line protocol is up
  Internet address is 10.10.10.2/24
  Outgoing Common access list is not set 
  Outgoing access list is not set
  Inbound Common access list is not set 
  Inbound  access list is USERS10_FILTER
```

From `show running-config interface Vlan10`, leaving out the header lines and `!`:

```text
interface Vlan10
 ip address 10.10.10.2 255.255.255.0
 ip access-group USERS10_FILTER in
 standby 10 ip 10.10.10.1
 standby 10 priority 110
 standby 10 preempt
 ip ospf 10 area 0
end
```

- `USERS10_FILTER` is applied inbound (`in`) on `Vlan10`, where packets from `PC1` (`10.10.10.0/24`) enter `DIST1`.
- Line `10` (`deny ip 10.10.10.0 0.0.0.255 10.10.20.0 0.0.0.255`) already has `7 matches` (your count may differ), and line `20` permits everything else (`43 matches`).

### Why this matters

Because `USERS10_FILTER` denies traffic from `10.10.10.0/24` to `10.10.20.0/24` and is applied `in` on `Vlan10`, it drops packets from `PC1` to `PC2`—and also drops `PC1`’s replies when `PC2` pings `PC1`, since those replies match the same source and destination entering `Vlan10`.

## Remove the filter from Vlan10

Detach `USERS10_FILTER` from `Vlan10`, then remove the extended access list itself.

On DIST1:

```
configure terminal
interface Vlan10
no ip access-group USERS10_FILTER in
exit
no ip access-list extended USERS10_FILTER
end
```

### How it works

(Configuration levels, `no`, `exit`, and `end` are explained in “I can’t reach the shared folder on the other side” and “Our internal server can’t reach the internet”.)

- `no ip access-group USERS10_FILTER in` removes the filter from `Vlan10`.
- `exit` steps back from interface configuration mode to global configuration mode (`DIST1(config)#`).
- `no ip access-list extended USERS10_FILTER` deletes the named extended access list itself so the unwanted rule is not left behind on the switch.

### What you should see

```text
DIST1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
DIST1(config)#interface Vlan10
DIST1(config-if)#no ip access-group USERS10_FILTER in
DIST1(config-if)#exit
DIST1(config)#no ip access-list extended USERS10_FILTER
DIST1(config)#end
```

### Why this matters

Detaching the ACL from `Vlan10` stops the block immediately, and deleting `USERS10_FILTER` removes the rule cleanly without touching any built-in lists or the HSRP/OSPF lines on `Vlan10`.

## Prove that it’s fixed

Repeat both pings between `PC1` and `PC2`, and confirm `USERS10_FILTER` is gone on `DIST1`.

On PC1:

```
ping -c 4 10.10.20.102
```

On PC2:

```
ping -c 4 10.10.10.101
```

On DIST1:

```
show access-lists
```

### What you should see

From `PC1`:

```text
/ # ping -c 4 10.10.20.102
PING 10.10.20.102 (10.10.20.102): 56 data bytes
64 bytes from 10.10.20.102: seq=1 ttl=63 time=5.748 ms
64 bytes from 10.10.20.102: seq=2 ttl=63 time=5.783 ms
64 bytes from 10.10.20.102: seq=3 ttl=63 time=6.127 ms

--- 10.10.20.102 ping statistics ---
4 packets transmitted, 3 packets received, 25% packet loss
round-trip min/avg/max = 5.748/5.886/6.127 ms
```

From `PC2`:

```text
/ # ping -c 4 10.10.10.101
PING 10.10.10.101 (10.10.10.101): 56 data bytes
64 bytes from 10.10.10.101: seq=0 ttl=63 time=6.417 ms
64 bytes from 10.10.10.101: seq=1 ttl=63 time=5.991 ms
64 bytes from 10.10.10.101: seq=2 ttl=63 time=5.515 ms
64 bytes from 10.10.10.101: seq=3 ttl=63 time=6.782 ms

--- 10.10.10.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 5.515/6.176/6.782 ms
```

`PC1` receives `3` of `4` replies (the first packet is lost while the devices learn each other’s hardware addresses), and `PC2` receives all `4` replies (`0% packet loss`).

On `DIST1`, a `%SYS-5-CONFIG_I: Configured from console by console` line may appear by itself before the command.

From `show access-lists`:

```text
Extended IP access list implicit_deny
    10 deny ip any any
Extended IP access list implicit_permit
    10 permit ip any any
Extended IP access list meraki-fqdn-dns
IPv6 access list implicit_deny_v6
    deny ipv6 any any sequence 10
IPv6 access list implicit_permit_v6
    permit ipv6 any any sequence 10
```

`USERS10_FILTER` is gone, leaving only the built-in access lists.

### Why this matters

Traffic now flows both ways between `PC1` and `PC2`, and `DIST1` no longer carries the unwanted `USERS10_FILTER` rule.
