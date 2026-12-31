# “We blocked that traffic, but it still gets through”

## See the problem for yourself

Before changing anything, prove that Telnet still gets through from `USER` to `203.0.113.1` on port `23`.

On USER:

```
nc -vz -w 3 203.0.113.1 23
```

### How it works

`nc` (netcat) tests whether a network port is open on another device. Unlike `ping`, which only checks reachability with ICMP, `nc` tests a specific TCP or UDP port.

- `-v` prints a clear message telling you whether the connection worked.
- `-z` only checks whether the port accepts a connection, without sending any data.
- `-w 3` waits up to `3` seconds before giving up.
- `203.0.113.1` is the destination address, and `23` is the port number for Telnet. (Why Telnet is unsafe is explained in “Make remote access encrypted only”.)

### What you should see

```text
203.0.113.1 (203.0.113.1:23) open
```

The word `open` means `USER` connected to TCP port `23` on `203.0.113.1`. Telnet is not blocked.

### Why this matters

You now have a failing test to run again after your fix. When the rule works, port `23` will no longer say `open`.

## Read the rule and where it is applied

Look at the access lists on `EDGE`, check which direction `USER_FILTER` uses on `Ethernet0/0`, and view that port’s settings.

On EDGE:

```
show access-lists
show ip interface Ethernet0/0 | include access list
show running-config interface Ethernet0/0
```

### How it works

(The lesson “How an access list decides” covers top-down matching and the hidden deny at the end. `| include` is explained in “Which router is this switch connected to?”, and `show running-config interface` in “Since I moved desks, nothing works”.)

- An **extended access list** can check more than the source address. It can also match the **destination address**, the **protocol** (such as `tcp` or `ip`), and the **port number** (such as `eq telnet`, meaning “equal to port `23`”). By contrast, a **standard access list** checks only the source address.
- `show access-lists` prints each access list on the router and its numbered rules, along with how many packets matched each line.
- `show ip interface Ethernet0/0` displays the IPv4 settings for that one interface. Adding `| include access list` keeps only the lines about access lists.
- Direction (`in` or `out`) is always seen **from inside the router**, facing the interface:
  - **`in`** checks packets **entering** the router through that interface (here, traffic coming from `USER`).
  - **`out`** checks packets **leaving** the router through that interface (here, traffic heading toward `USER`).

### What you should see

From `show access-lists`:

```text
Standard IP access list NAT_INSIDE
    10 permit 192.168.50.0, wildcard bits 0.0.0.255 (1 match)
Extended IP access list USER_FILTER
    10 deny tcp any any eq telnet
    20 permit ip any any (19 matches)
```

- `NAT_INSIDE` is a standard access list that only selects source addresses in `192.168.50.0/24` for NAT (wildcard bits `0.0.0.255` ignore the last number). Leave it alone.
- `USER_FILTER` is an extended access list with two lines:
  - Line `10` (`deny tcp any any eq telnet`) blocks TCP traffic from any source (`any`) to any destination (`any`) on port `23` (`telnet`). Notice it has no match count yet.
  - Line `20` (`permit ip any any`) allows all other IP traffic so the hidden deny at the end does not block everything else. It already shows `19 matches`.

From `show ip interface Ethernet0/0 | include access list`:

```text
  Outgoing Common access list is not set
  Outgoing access list is USER_FILTER
  Inbound Common access list is not set
  Inbound  access list is not set
```

`Outgoing access list is USER_FILTER`, and `Inbound  access list is not set`.

From `show running-config interface Ethernet0/0`, leaving out the header lines:

```text
interface Ethernet0/0
 description inside LAN
 ip address 192.168.50.1 255.255.255.0
 ip nat inside
 ip access-group USER_FILTER out
end
```

`Ethernet0/0` is the inside LAN interface facing `USER`. Its `ip access-group` line applies `USER_FILTER` in the `out` direction.

### Why this matters

The rule in `USER_FILTER` is right, so do not rewrite it. It fails only because `out` watches traffic *leaving* `EDGE` toward `USER`. Telnet packets from `USER` *enter* `EDGE` on `Ethernet0/0`, so they slip past unchecked.

## Turn the list around

Remove `USER_FILTER` from the `out` direction on `Ethernet0/0`, and apply it to the `in` direction instead. After `end`, wait about 10 seconds before testing.

On EDGE:

```
configure terminal
interface Ethernet0/0
no ip access-group USER_FILTER out
ip access-group USER_FILTER in
end
<!-- wait 10 -->
```

### How it works

(Configuration levels, `no`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

An access list does nothing until you attach it to an interface with `ip access-group <name> <direction>`.

- `no ip access-group USER_FILTER out` detaches `USER_FILTER` from the outbound direction. The list itself stays on the router.
- `ip access-group USER_FILTER in` attaches the same list to the inbound direction, so `EDGE` checks traffic as it arrives from `USER`.

### What you should see

The prompt changes as you enter interface mode and then returns to `EDGE#`:

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#interface Ethernet0/0
EDGE(config-if)#no ip access-group USER_FILTER out
EDGE(config-if)#ip access-group USER_FILTER in
EDGE(config-if)#end
```

A `%SYS-5-CONFIG_I` message may appear afterward, noting that the configuration changed.

### Why this matters

One interface can apply one IPv4 access list `in` and one `out`. Removing `out` first ensures `USER_FILTER` only filters traffic entering `EDGE` from `USER`, not traffic coming back toward `USER`.

## Prove that it's fixed

Repeat the Telnet test from `USER`, confirm that normal traffic to `198.51.100.100` still works, and check the match counts on `EDGE`.

On USER:

```
nc -vz -w 3 203.0.113.1 23
ping -c 4 198.51.100.100
```

On EDGE:

```
show access-lists
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”.)

From `nc -vz -w 3 203.0.113.1 23` on `USER`:

```text
nc: 203.0.113.1 (203.0.113.1:23): Host is unreachable
```

Port `23` is no longer `open`. When an access list denies the connection, the router answers with an ICMP administratively prohibited message, which `nc` reports as `Host is unreachable`.

From `ping -c 4 198.51.100.100` on `USER`:

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes
64 bytes from 198.51.100.100: seq=0 ttl=62 time=2.915 ms
64 bytes from 198.51.100.100: seq=1 ttl=62 time=2.954 ms
64 bytes from 198.51.100.100: seq=2 ttl=62 time=2.741 ms
64 bytes from 198.51.100.100: seq=3 ttl=62 time=2.681 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.681/2.822/2.954 ms
```

All four pings succeed with `0% packet loss`, so allowed traffic still gets through.

Before the command output on `EDGE`, the `%SYS-5-CONFIG_I` message from your earlier change may appear by itself (your timestamp will differ):

```text
*Dec 29 13:20:36.839: %SYS-5-CONFIG_I: Configured from console by console
```

From `show access-lists` on `EDGE`:

```text
Standard IP access list NAT_INSIDE
    10 permit 192.168.50.0, wildcard bits 0.0.0.255 (2 matches)
Extended IP access list USER_FILTER
    10 deny tcp any any eq telnet (1 match)
    20 permit ip any any (25 matches)
```

Line `10` (`deny tcp any any eq telnet`) now shows `(1 match)`, proving it caught the blocked Telnet test. Line `20` (`permit ip any any`) kept counting (`25 matches` here; your numbers may differ).

### Why this matters

Testing only what should fail is half the job. A blocked Telnet test, a passing `ping`, and the new match on line `10` together prove the rule stops Telnet without breaking everything else.
