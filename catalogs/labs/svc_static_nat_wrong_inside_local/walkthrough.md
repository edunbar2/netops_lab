# “Nobody outside can reach my PC’s public address”

## See the problem

Ping the public address `203.0.113.50` from `ISP` to reproduce the failure.

On ISP:

```
ping 203.0.113.50
```

### What you should see

(`ping` from a router is explained in “I can’t reach the shared folder on the other side”.)

```text
Sending 5, 100-byte ICMP Echos to 203.0.113.50, timeout is 2 seconds:
.....
Success rate is 0 percent (0/5)
```

All five pings time out (takes about 10 seconds).

### Why this matters

You now have a failing test from the outside network to repeat after your fix.

## Find the mapping on EDGE

Check the static NAT rule and the current translation table on `EDGE`.

On EDGE:

```
show running-config | include ip nat inside source static
show ip nat translations
```

### How it works

(`Inside global`, `Inside local`, and `show ip nat translations` are explained in “Nobody can get online since the router was replaced”.)

- `ip nat inside source static <inside-local> <inside-global>` permanently ties one private address (`inside local`) to one public address (`inside global`).
- In `show ip nat translations`, the row starting with `---` is the permanent static mapping. The `icmp` row above it is the active entry created by your ping.

### What you should see

```text
ip nat inside source static 10.50.50.250 203.0.113.50
```

```text
Pro Inside global         Inside local          Outside local         Outside global
icmp 203.0.113.50:0       10.50.50.250:0        203.0.113.1:0         203.0.113.1:0
icmp 203.0.113.50:1       10.50.50.250:1        203.0.113.1:1         203.0.113.1:1
--- 203.0.113.50          10.50.50.250          ---                   ---
```

`EDGE` translates `203.0.113.50` to `10.50.50.250`.

### Why this matters

Now you need to compare `10.50.50.250` against `INSIDE_PC`'s real address.

## Find INSIDE_PC’s own address

Check the IPv4 address configured on `INSIDE_PC`.

On INSIDE_PC:

```
ip addr show eth0
```

### What you should see

We kept the IPv4 line and omitted the link-layer and IPv6 lines.

```text
    inet 10.50.50.101/24 scope global eth0
```

`INSIDE_PC`'s address is `10.50.50.101`, not `10.50.50.250`.

### Why this matters

The static NAT rule points the public address at the wrong inside host, so outside traffic never reaches `INSIDE_PC`.

## Point the public address at INSIDE_PC

Clear the active translation table, delete the wrong static mapping, and add the right one pointing to `10.50.50.101`.

On EDGE:

```
clear ip nat translation *
configure terminal
no ip nat inside source static 10.50.50.250 203.0.113.50
ip nat inside source static 10.50.50.101 203.0.113.50
end
<!-- wait 30 -->
```

### How it works

(`clear ip nat translation *` is explained in “Only one of us can get online at a time”.)

- Clearing active translations first helps the old static rule come out cleanly. If an entry is still busy, the router may ask whether to delete child entries.

Wait about 30 seconds after returning to `EDGE#`.

### What you should see

The prompt returns to `EDGE#`.

### Why this matters

The public address `203.0.113.50` now maps to `INSIDE_PC`'s real address (`10.50.50.101`).

## Prove that it’s fixed

Repeat the ping from `ISP` and confirm the static NAT rule on `EDGE`.

On ISP:

```
ping 203.0.113.50
```

On EDGE:

```
show running-config | include ip nat inside source static
```

### What you should see

`ISP` shows:

```text
Sending 5, 100-byte ICMP Echos to 203.0.113.50, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 2/2/2 ms
```

This message appeared by itself on `EDGE`:

```text
*Dec 31 06:31:54.543: %SYS-5-CONFIG_I: Configured from console by console
```

And the rule now reads:

```text
ip nat inside source static 10.50.50.101 203.0.113.50
```

All five pings succeed from `ISP`, and the static rule points to `10.50.50.101`.

### Why this matters

Confirming both the ping and the running rule proves outside reachability to `INSIDE_PC`'s public address is restored.
