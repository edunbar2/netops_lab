# “Our PCs never get an answer from the internet”

## See the problem for yourself

Ping `198.51.100.100` from `INSIDE_PC`, then check NAT statistics on `EDGE`. A ping with no replies takes about 13 seconds, so wait until the prompt returns.

On INSIDE_PC:

```
ping -c 4 198.51.100.100
```

On EDGE:

```
show ip nat statistics
```

### What you should see

(`show ip nat statistics` is explained in “Nobody can get online since the router was replaced”, and `CEF Translated packets` in “Our PCs can’t reach the test address on the internet”.)

From `INSIDE_PC`:

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

From `EDGE`:

```text
Total active translations: 0 (0 static, 0 dynamic; 0 extended)
Outside interfaces:
  Ethernet0/0
Inside interfaces: 
  Ethernet0/1
Hits: 0  Misses: 0
CEF Translated packets: 0, CEF Punted packets: 0
 Reserved port setting disabled provisioned no
 Dynamic overload mapping configured: 1
Expired translations: 0
Dynamic mappings:
-- Inside Source
[Id: 1] access-list 100 interface Ethernet0/0 refcount 0
nat-limit statistics:
 max entry: max allowed 0, used 0, missed 0
```

All four pings are lost, `Total active translations` is `0`, and `CEF Translated packets` is `0`. The inside and outside interfaces are set properly (`Ethernet0/1` inside, `Ethernet0/0` outside), and the dynamic NAT rule references `access-list 100` with `refcount 0`.

### Why this matters

Because `EDGE` has the right interface roles yet created no translations at all, the next suspect is `access-list 100`, which picks which internal addresses get translated.

## Find the ACL that selects the inside users

Read the access lists configured on `EDGE`.

On EDGE:

```
show access-lists
```

### How it works

(NAT access lists, wildcard masks, and `show access-lists` are explained in “I can reach the router, but not the internet”.)

- Unlike a named standard ACL, `100` is a numbered **extended** IP access list. Its rule `permit ip <source> <wildcard> any` matches IP traffic from that source subnet to `any` destination.

### What you should see

```text
Extended IP access list 100
    10 permit ip 10.60.60.0 0.0.0.255 any
```

Access list `100` only permits `10.60.60.0/24` (`10.60.60.0 0.0.0.255`), not `INSIDE_PC`’s subnet (`10.50.50.0/24`).

### Why this matters

When a NAT ACL does not match a host’s private address, the router does not drop the packet—it sends it out untranslated, so no reply can come back.

## Match the users’ subnet

Remove the wrong `10.60.60.0` entry from access list `100` and add `10.50.50.0 0.0.0.255`. After `end`, wait about 40 seconds before testing.

On EDGE:

```
configure terminal
no access-list 100 permit ip 10.60.60.0 0.0.0.255 any
access-list 100 permit ip 10.50.50.0 0.0.0.255 any
end
<!-- wait 40 -->
```

### What you should see

The prompt returns to `EDGE#`. Wait about 40 seconds before repeating the ping.

### Why this matters

Access list `100` now selects the `10.50.50.0/24` subnet so `EDGE` translates `INSIDE_PC`’s traffic.

## Prove that it’s fixed

Repeat the ping from `INSIDE_PC`, then check `EDGE`’s NAT translation table.

On INSIDE_PC:

```
ping -c 4 198.51.100.100
```

On EDGE:

```
show ip nat translations
```

### What you should see

From `INSIDE_PC`:

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes
64 bytes from 198.51.100.100: seq=0 ttl=254 time=1.382 ms
64 bytes from 198.51.100.100: seq=1 ttl=254 time=1.551 ms
64 bytes from 198.51.100.100: seq=2 ttl=254 time=1.470 ms
64 bytes from 198.51.100.100: seq=3 ttl=254 time=1.250 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.250/1.413/1.551 ms
```

On `EDGE`, a `%SYS-5-CONFIG_I: Configured from console by console` message may appear first; it only notes that the configuration changed. Then `show ip nat translations` shows:

```text
Pro Inside global         Inside local          Outside local         Outside global
icmp 203.0.113.2:1024     10.50.50.101:311      198.51.100.100:311    198.51.100.100:1024
```

All four replies return (`0% packet loss`), and `EDGE` now translates `INSIDE_PC` (`10.50.50.101`) to `203.0.113.2`. The latency and port/ID numbers after `:` may differ.

### Why this matters

Both the passing ping and the active translation entry confirm `EDGE` is now translating `10.50.50.0/24` as intended.
