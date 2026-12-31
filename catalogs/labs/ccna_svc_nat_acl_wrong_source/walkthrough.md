# “I can reach the router, but not the internet”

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

Check whether EDGE translated USER’s traffic, read the access lists on EDGE, and confirm USER’s IP address.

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

(`ip addr show eth0` is explained in “I can print, but no websites open”.)

- **NAT** (Network Address Translation) rewrites private internal addresses into a public address when traffic leaves for the internet, and changes replies back. (The lesson “Sharing one public address” explains NAT in full, and the later NAT labs build on it.)
- Here, an **access list** (ACL) does not block packets itself—it simply picks which internal source addresses EDGE should translate.
- `show ip nat translations` lists active translations between private (`Inside local`) and public (`Inside global`) addresses.
- `show access-lists` prints every access list on the router, including each rule’s line number (`10`, `20`, …) and wildcard mask.
- A **wildcard mask** is the opposite of a subnet mask: `0` means “must match” and `255` means “any value.” So `192.168.60.0` with wildcard `0.0.0.255` matches `192.168.60.0` through `192.168.60.255` (a `/24` subnet).

### What you should see

`show ip nat translations` prints nothing at all—no traffic was translated.

From `show access-lists`:

```text
Standard IP access list NAT_INSIDE
    10 permit 192.168.60.0, wildcard bits 0.0.0.255
```

From USER’s `ip addr show eth0`, showing only the `inet` line:

```text
    inet 192.168.50.100/24 scope global eth0
```

`NAT_INSIDE` matches `192.168.60.0/24`, but USER is on `192.168.50.100/24` (`192.168.50.0/24`).

### Why this matters

Because USER’s subnet is not permitted by `NAT_INSIDE`, EDGE refuses to translate USER’s private address, so the ping cannot reach `198.51.100.100` and return.

## Permit the right network

Edit the named standard access list `NAT_INSIDE` to remove `192.168.60.0` and permit `192.168.50.0`. After `end`, wait about 10 seconds before testing.

On EDGE:

```
configure terminal
ip access-list standard NAT_INSIDE
no permit 192.168.60.0 0.0.0.255
permit 192.168.50.0 0.0.0.255
end
<!-- wait 10 -->
```

### How it works

(`no`, configuration levels, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `ip access-list standard NAT_INSIDE` enters edit mode (`EDGE(config-std-nacl)#`) for the named standard access list `NAT_INSIDE`.
- `no permit 192.168.60.0 0.0.0.255` removes the wrong network line.
- `permit 192.168.50.0 0.0.0.255` adds USER’s `/24` network so EDGE translates it.

### What you should see

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#ip access-list standard NAT_INSIDE
EDGE(config-std-nacl)#no permit 192.168.60.0 0.0.0.255
EDGE(config-std-nacl)#permit 192.168.50.0 0.0.0.255
EDGE(config-std-nacl)#end
```

The `%SYS-5-CONFIG_I` message appears afterward, only noting that the configuration changed.

### Why this matters

Updating `NAT_INSIDE` lets EDGE translate traffic from `192.168.50.0/24` without touching any other NAT settings.

## Prove that it's fixed

Repeat the ping from USER to `198.51.100.100`, then check EDGE’s translations and access list again.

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
64 bytes from 198.51.100.100: seq=0 ttl=62 time=3.104 ms
64 bytes from 198.51.100.100: seq=1 ttl=62 time=2.111 ms
64 bytes from 198.51.100.100: seq=2 ttl=62 time=1.959 ms
64 bytes from 198.51.100.100: seq=3 ttl=62 time=1.926 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.926/2.275/3.104 ms
```

All four replies return with `0% packet loss` and `ttl=62` (two routers crossed).

From `show ip nat translations`, leaving out the `Outside local` and `Outside global` columns (`198.51.100.100:310` and `198.51.100.100:1024`):

```text
Pro  Inside global       Inside local
icmp 203.0.113.2:1024    192.168.50.100:310
```

EDGE translated USER’s `192.168.50.100` (`Inside local`) into its public address `203.0.113.2` (`Inside global`). Your port/ID numbers after `:` may differ.

From `show access-lists`:

```text
Standard IP access list NAT_INSIDE
    10 permit 192.168.50.0, wildcard bits 0.0.0.255 (1 match)
```

Line `10` now permits `192.168.50.0` with wildcard `0.0.0.255`, and `(1 match)` shows traffic matched the new rule.

### Why this matters

Checking the ping, the translation table, and the ACL match count proves `NAT_INSIDE` now selects USER’s subnet and EDGE translates it cleanly.
