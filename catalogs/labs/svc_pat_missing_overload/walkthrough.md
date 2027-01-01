# “Only the PC that connects first can get online”

## See the problem for yourself

Ping `198.51.100.100` from `INSIDE_PC` first, then from `INSIDE_PC2`. (`ping` and `-c` are explained in “I can print, but no websites open”.)

On INSIDE_PC:

```
ping -c 4 198.51.100.100
```

On INSIDE_PC2:

```
ping -c 4 198.51.100.100
```

### What you should see

From `INSIDE_PC`:

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes
64 bytes from 198.51.100.100: seq=0 ttl=254 time=1.973 ms
64 bytes from 198.51.100.100: seq=1 ttl=254 time=2.110 ms
64 bytes from 198.51.100.100: seq=2 ttl=254 time=1.916 ms
64 bytes from 198.51.100.100: seq=3 ttl=254 time=1.951 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.916/1.987/2.110 ms
```

From `INSIDE_PC2` (this ping takes about 13 seconds to time out):

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

`INSIDE_PC` gets all four replies from `198.51.100.100`, while `INSIDE_PC2` gets none.

### Why this matters

Only the host that connected first reaches `198.51.100.100`, so the two LANs are competing for a single public address instead of sharing it.

## Find the NAT rule

Check the NAT configuration lines on `EDGE` to see how it maps inside traffic to a public address.

On EDGE:

```
show running-config | include ip nat
```

### How it works

(NAT pools and `overload` are explained in “Only one of us can get online at a time”, and `| include` in “Which router is this switch connected to?”.)

### What you should see

```text
 ip nat outside
 ip nat inside
 ip nat inside
ip nat pool OFFICE 203.0.113.9 203.0.113.9 netmask 255.255.255.252
ip nat inside source list 100 pool OFFICE
```

- Pool `OFFICE` starts and ends at `203.0.113.9`, so it holds only one public address.
- `ip nat inside source list 100 pool OFFICE` does not have `overload` at the end.

### Why this matters

Without `overload`, the first host (`INSIDE_PC`) takes `203.0.113.9` for itself, leaving no address in `OFFICE` for `INSIDE_PC2`.

## Share one public address with overload

Clear the active NAT translations, remove the old rule, and add it back with `overload`. Wait about 40 seconds before checking.

On EDGE:

```
clear ip nat translation *
configure terminal
no ip nat inside source list 100 pool OFFICE
ip nat inside source list 100 pool OFFICE overload
end
<!-- wait 40 -->
```

### How it works

(`clear ip nat translation *` and `overload` are explained in “Only one of us can get online at a time”.)

Clearing active translations releases `203.0.113.9` before you replace the rule so both `10.50.50.101` and `10.50.60.101` can use PAT immediately.

### What you should see

The prompt moves into `EDGE(config)#` and back to `EDGE#`.

### Why this matters

With `overload` enabled, `EDGE` keeps track of each conversation by port number (or ICMP ID for ping), so both LANs can share `203.0.113.9` at the same time.

## Prove that it's fixed

Ping `198.51.100.100` from both `INSIDE_PC` and `INSIDE_PC2`, then inspect the translations and NAT rule on `EDGE`.

On INSIDE_PC:

```
ping -c 4 198.51.100.100
```

On INSIDE_PC2:

```
ping -c 4 198.51.100.100
```

On EDGE:

```
show ip nat translations
show running-config | include ip nat
```

### What you should see

From `INSIDE_PC`:

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes
64 bytes from 198.51.100.100: seq=0 ttl=254 time=2.137 ms
64 bytes from 198.51.100.100: seq=1 ttl=254 time=1.652 ms
64 bytes from 198.51.100.100: seq=2 ttl=254 time=1.959 ms
64 bytes from 198.51.100.100: seq=3 ttl=254 time=1.952 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.652/1.925/2.137 ms
```

From `INSIDE_PC2`:

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes
64 bytes from 198.51.100.100: seq=0 ttl=254 time=2.006 ms
64 bytes from 198.51.100.100: seq=1 ttl=254 time=1.975 ms
64 bytes from 198.51.100.100: seq=2 ttl=254 time=2.069 ms
64 bytes from 198.51.100.100: seq=3 ttl=254 time=2.030 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.975/2.020/2.069 ms
```

From `show ip nat translations` on `EDGE`:

```text
Pro Inside global         Inside local          Outside local         Outside global
icmp 203.0.113.9:1024     10.50.50.101:311      198.51.100.100:311    198.51.100.100:1024
icmp 203.0.113.9:1025     10.50.60.101:311      198.51.100.100:311    198.51.100.100:1025
```

From `show running-config | include ip nat` on `EDGE`:

```text
 ip nat outside
 ip nat inside
 ip nat inside
ip nat pool OFFICE 203.0.113.9 203.0.113.9 netmask 255.255.255.252
ip nat inside source list 100 pool OFFICE overload
```

Both `10.50.50.101` (`INSIDE_PC`) and `10.50.60.101` (`INSIDE_PC2`) appear behind `203.0.113.9` with different translated numbers (`1024` and `1025`; your numbers and times will differ). The rule now ends in `overload`.

### Why this matters

Both PCs reach `198.51.100.100` right after each other, and `show ip nat translations` proves they are sharing `203.0.113.9` at the same time.
