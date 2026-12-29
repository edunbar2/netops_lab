# “Only one of us can get online at a time”

## See the problem for yourself

Ping `198.51.100.100` from USER first, then from COLLECTOR, and check COLLECTOR’s local gateway (`192.168.51.1`). The failing ping takes about 13 seconds.

On USER:

```
ping -c 4 198.51.100.100
```

On COLLECTOR:

```
ping -c 4 198.51.100.100
ping -c 4 192.168.51.1
```

### What you should see

From USER:

```text
64 bytes from 198.51.100.100: seq=0 ttl=62 time=3.307 ms
64 bytes from 198.51.100.100: seq=1 ttl=62 time=2.199 ms
64 bytes from 198.51.100.100: seq=2 ttl=62 time=2.530 ms
64 bytes from 198.51.100.100: seq=3 ttl=62 time=2.559 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.199/2.648/3.307 ms
```

From COLLECTOR to `198.51.100.100`:

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

From COLLECTOR to `192.168.51.1`:

```text
64 bytes from 192.168.51.1: seq=0 ttl=255 time=1.479 ms
64 bytes from 192.168.51.1: seq=1 ttl=255 time=1.250 ms
64 bytes from 192.168.51.1: seq=2 ttl=255 time=1.070 ms
64 bytes from 192.168.51.1: seq=3 ttl=255 time=1.013 ms

--- 192.168.51.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.013/1.203/1.479 ms
```

USER reaches `198.51.100.100`, while COLLECTOR reaches its own gateway (`192.168.51.1`) but fails to reach `198.51.100.100`.

### Why this matters

COLLECTOR’s local link works, yet only the host that went first (USER) gets out. That points to a shortage in how EDGE hands out its public address.

## Look at the translations

Inspect EDGE’s active translations, NAT statistics, and NAT configuration lines.

On EDGE:

```
show ip nat translations
show ip nat statistics
show running-config | include ip nat
```

### How it works

(`show ip nat translations` and `show ip nat statistics` are explained in “Nobody can get online since the router was replaced”.)

- A **NAT pool** is a named list (range) of public addresses the router can hand out. Here `OFFICE` starts and ends at `203.0.113.9`, so it holds only one address.

### What you should see

From `show ip nat translations`, leaving out the `Outside local` and `Outside global` columns:

```text
Pro  Inside global    Inside local
icmp 203.0.113.9:309  192.168.50.100:309
---  203.0.113.9      192.168.50.100
```

The second line (`---`) reserves the whole address `203.0.113.9` for `192.168.50.100` (USER) alone.

From `show ip nat statistics`, keeping the key lines:

```text
Total active translations: 2 (0 static, 2 dynamic; 1 extended)
 Dynamic overload mapping configured: 0
Dynamic mappings:
-- Inside Source
[Id: 1] access-list NAT_INSIDE pool OFFICE refcount 2
 pool OFFICE: id 1, netmask 255.255.255.252
	start 203.0.113.9 end 203.0.113.9
	type generic, total addresses 1, allocated 1 (100%), misses 4
```

- `Dynamic overload mapping configured: 0` shows port sharing (overload) is off.
- `total addresses 1, allocated 1 (100%), misses 4` shows the single address in `OFFICE` is used up, and COLLECTOR’s four pings missed.

From `show running-config | include ip nat`:

```text
 ip nat inside
 ip nat outside
 ip nat inside
ip nat pool OFFICE 203.0.113.9 203.0.113.9 netmask 255.255.255.252
ip nat inside source list NAT_INSIDE pool OFFICE
```

The `ip nat inside source` line is missing `overload` at the end.

### Why this matters

Without `overload`, the first host claims the pool’s only public address for itself, leaving nothing for COLLECTOR.

## Let many devices share the address

Clear the active translation table, remove the old NAT rule, and add it back with `overload`.

On EDGE:

```
clear ip nat translation *
configure terminal
no ip nat inside source list NAT_INSIDE pool OFFICE
ip nat inside source list NAT_INSIDE pool OFFICE overload
end
```

### How it works

- `clear ip nat translation *` clears all dynamic entries from the translation table so the router releases `203.0.113.9` and lets you replace the rule cleanly.
- `overload` turns on **PAT** (Port Address Translation), explained in “Sharing one public address”. Instead of giving one whole address to one host, the router pairs the shared public address with a different port number (or ICMP query ID for ping) for each conversation. Those numbers after `:` tell the router which internal host should receive each reply.

### What you should see

The prompt moves into configuration mode and back to `EDGE#`:

```text
EDGE#clear ip nat translation *
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#no ip nat inside source list NAT_INSIDE pool OFFICE
EDGE(config)#ip nat inside source list NAT_INSIDE pool OFFICE overload
EDGE(config)#end
```

### Why this matters

Adding `overload` lets both USER and COLLECTOR—and more internal devices later—share `203.0.113.9` at the same time.

## Prove that it's fixed

Ping `198.51.100.100` from both USER and COLLECTOR, then check EDGE’s translations and statistics again.

On USER:

```
ping -c 4 198.51.100.100
```

On COLLECTOR:

```
ping -c 4 198.51.100.100
```

On EDGE:

```
show ip nat translations
show ip nat statistics
```

### What you should see

Both USER and COLLECTOR get `4 packets transmitted, 4 packets received, 0% packet loss` with `ttl=62`.

From `show ip nat translations`, leaving out the `Outside local` and `Outside global` columns:

```text
Pro  Inside global     Inside local
icmp 203.0.113.9:1024  192.168.50.100:310
icmp 203.0.113.9:1025  192.168.51.200:309
```

Both `192.168.50.100` (USER) and `192.168.51.200` (COLLECTOR) share `203.0.113.9` using different numbers after `:` (`1024` and `1025`), and the whole-address `---` entry is gone. (Your numbers after `:` will differ.)

From `show ip nat statistics`, keeping the key lines:

```text
Total active translations: 2 (0 static, 2 dynamic; 2 extended)
 Dynamic overload mapping configured: 1
 pool OFFICE: id 1, netmask 255.255.255.252
	start 203.0.113.9 end 203.0.113.9
	type generic, total addresses 1, allocated 1 (100%), misses 4
```

- `2 extended` and `Dynamic overload mapping configured: 1` confirm PAT is active.
- `allocated 1 (100%)` and `misses 4` are normal here: the pool still has one address (now shared), and `misses 4` keeps the earlier count from before your fix.

### Why this matters

Both endpoints reach `198.51.100.100` at the same time, and the translation table proves EDGE now keeps their conversations apart by port/ID number behind one public address.
