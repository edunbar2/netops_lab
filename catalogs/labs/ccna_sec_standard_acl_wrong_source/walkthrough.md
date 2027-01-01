# “The internet stopped working after the access list changed”

## See the problem for yourself

Ask USER to ping the outside server (`198.51.100.100`). A ping with no replies takes about 13 seconds, so wait until the prompt returns.

On USER:

```
ping -c 4 198.51.100.100
```

### What you should see

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four messages are lost (`100% packet loss`).

### Why this matters

You now have a failing test to repeat after your fix.

## Look at the translations

Check EDGE’s NAT translations and access lists, then confirm USER’s IPv4 address.

On EDGE:

```
show ip nat translations
show access-lists
```

On USER:

```
ip addr show eth0
```

### How it works

(NAT, `show ip nat translations`, `show access-lists`, and wildcard masks are explained in “I can reach the router, but not the internet”, and `ip addr show eth0` in “I can print, but no websites open”.)

- A **standard access list** checks **only the source IP address** of a packet—not the destination, protocol, or port (as taught in “How an access list decides”).
- Every access list ends with an **unwritten (implicit) deny**: any source address that does not match a `permit` line is denied by default. Here, that means EDGE skips NAT translation for any subnet not listed.

### What you should see

`show ip nat translations` prints only its column header, with no translation rows.

From `show access-lists`:

```text
Standard IP access list NAT_INSIDE
    10 permit 192.168.60.0, wildcard bits 0.0.0.255
```

From USER’s `ip addr show eth0`, showing only the `inet` line:

```text
    inet 192.168.50.100/24 scope global eth0
```

`NAT_INSIDE` permits only source network `192.168.60.0/24`. Because USER’s source address is `192.168.50.100/24`, it misses line `10` and hits the unwritten deny at the end.

### Why this matters

With the wrong source network in `NAT_INSIDE`, EDGE never translates USER’s private address, so internet traffic cannot get a reply.

## Permit the right network

Remove the wrong `permit` line from `NAT_INSIDE` and permit `192.168.50.0` with wildcard `0.0.0.255`. After `end`, wait about 10 seconds before testing.

On EDGE:

```
configure terminal
ip access-list standard NAT_INSIDE
no permit 192.168.60.0 0.0.0.255
permit 192.168.50.0 0.0.0.255
end
<!-- wait 10 -->
```

### What you should see

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#ip access-list standard NAT_INSIDE
EDGE(config-std-nacl)#no permit 192.168.60.0 0.0.0.255
EDGE(config-std-nacl)#permit 192.168.50.0 0.0.0.255
EDGE(config-std-nacl)#end
```

(`ip access-list standard` is explained in “I can reach the router, but not the internet”.) The `%SYS-5-CONFIG_I` message appears afterward.

### Why this matters

Replacing the source network lets `192.168.50.0/24` match `NAT_INSIDE` instead of falling through to the unwritten deny.

## Prove that it's fixed

Repeat the ping from USER, then check EDGE’s translations and access list match count.

On USER:

```
ping -c 4 198.51.100.100
```

On EDGE:

```
show ip nat translations
show access-lists
```

### What you should see

From USER:

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes
64 bytes from 198.51.100.100: seq=0 ttl=62 time=2.271 ms
64 bytes from 198.51.100.100: seq=1 ttl=62 time=2.489 ms
64 bytes from 198.51.100.100: seq=2 ttl=62 time=2.442 ms
64 bytes from 198.51.100.100: seq=3 ttl=62 time=2.582 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.271/2.446/2.582 ms
```

All four replies return with `0% packet loss` and `ttl=62`.

From `show ip nat translations`, leaving out `Outside local` and `Outside global` (`198.51.100.100:309` and `198.51.100.100:1024`):

```text
Pro  Inside global       Inside local
icmp 203.0.113.2:1024    192.168.50.100:309
```

From `show access-lists`:

```text
Standard IP access list NAT_INSIDE
    10 permit 192.168.50.0, wildcard bits 0.0.0.255 (1 match)
```

USER (`192.168.50.100`) is now translated to `203.0.113.2`, and `(1 match)` proves the corrected rule matched USER’s source address.

### Why this matters

A passing ping, a live translation entry, and a match count on line `10` prove the standard ACL now matches the right inside subnet.
