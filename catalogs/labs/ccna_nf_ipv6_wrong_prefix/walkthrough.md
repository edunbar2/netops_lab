# “The two sites can’t reach each other over IPv6”

## See the problem for yourself

Before you change anything, make the failure happen yourself. Ask R1 to ping R2’s IPv6 address on the link between them (`2001:db8:12::2`). Wait until the prompt comes back.

On R1:

```
ping ipv6 2001:db8:12::2
```

### How it works

(`ping` on a router is explained in “I can’t reach the shared folder on the other side”.)

- `ping ipv6` sends IPv6 ping messages instead of IPv4 ones.
- `2001:db8:12::2` is the IPv6 address R2 should have on the link.

Like IPv4 `ping` on a router, it sends `5` messages and stops on its own. Each `.` means no reply came back.

### What you should see

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 2001:DB8:12::2, timeout is 2 seconds:
.....
Success rate is 0 percent (0/5)
```

Five dots and `0 percent (0/5)` mean no replies came back.

### Why this matters

You now have a failing test to run again after your fix.

## Check the link without IPv6

Ping R2 over IPv4 (`10.12.12.2`) across the same link.

On R1:

```
ping 10.12.12.2
```

### What you should see

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.12.12.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

All five `!` replies came back with `100 percent (5/5)`.

### Why this matters

A working IPv4 ping proves that the cable and both ports are fine. That narrows the fault down to the IPv6 settings.

## Compare the two ends of the link

Check the IPv6 addresses on R1 and R2, then look at which IPv6 neighbors R1 has found.

On R1:

```
show ipv6 interface brief
```

On R2:

```
show ipv6 interface brief
```

On R1:

```
show ipv6 neighbors
```

### How it works

(`show` commands and the `#` prompt are explained in “I can print, but no websites open”. Port states like `up/up` and `administratively down/down` are explained in “I can’t reach the shared folder on the other side”.)

- `show ipv6 interface brief` lists each port on the router, its status in brackets (like `[up/up]`), and its IPv6 addresses underneath. In this lab, the active IPv6 interfaces show both a link-local (`FE80::...`) address and a global address. The brief output does not show the prefix length. (The lesson “What an IPv6 address does” explains those addresses and `/64` prefixes.)
- `show ipv6 neighbors` lists the IPv6 neighbors on directly connected links that the router has learned about, along with each neighbor’s link-layer (MAC) address, state, and port.

### What you should see

From R1’s `show ipv6 interface brief`, showing only the ports that are up:

```text
Ethernet0/0            [up/up]
    FE80::A8BB:CCFF:FE00:100
    2001:DB8:12::1
Ethernet0/1            [up/up]
    FE80::A8BB:CCFF:FE00:110
    2001:DB8:10::1
Loopback0              [up/up]
    FE80::A8BB:CCFF:FE00:100
    2001:DB8:1::1
```

From R2’s `show ipv6 interface brief`, showing only the ports that are up:

```text
Ethernet0/0            [up/up]
    FE80::A8BB:CCFF:FE00:200
    2001:DB8:21::2
Ethernet0/1            [up/up]
    FE80::A8BB:CCFF:FE00:210
    2001:DB8:20::1
Loopback0              [up/up]
    FE80::A8BB:CCFF:FE00:200
    2001:DB8:2::2
```

All the other ports are unused and show `[administratively down/down]` with `unassigned`. Look at `Ethernet0/0` on each router: R1 has `2001:DB8:12::1`, while R2 has `2001:DB8:21::2`. The two digits are swapped (`21` instead of `12`), so the two ends do not share the same `/64` prefix.

In this run, R1’s `show ipv6 neighbors` printed no entries before the fix. If the table has entries, here is how to read the columns:

- `IPv6 Address` is the neighbor’s address.
- `Link-layer Addr` is its MAC address.
- `State` says how sure the router is that the neighbor is reachable (`STALE` means it heard from the device earlier, not just now).
- `Interface` is the port leading to that neighbor.
- The full output also includes an `Age` column showing how long since the entry was last confirmed.

An entry on `Et0/1` (the port to PC1) is not evidence that R1 can reach R2. Look for R2’s intended global address on `Et0/0`; it is missing before the fix.

### Why this matters

You have found the mismatch: R2’s `Ethernet0/0` is configured with `2001:db8:21::2/64` instead of `2001:db8:12::2/64`. R2 does not have the global address R1 is trying to reach. The absence of that address from the neighbor table agrees with the failed ping; it does not rule out link-local communication.

## Give R2 the right address

Remove the wrong IPv6 address from R2’s `Ethernet0/0` and add the right one. Wait about 20 seconds after `end` before checking R2’s interfaces again.

On R2:

```
configure terminal
interface Ethernet0/0
no ipv6 address 2001:db8:21::2/64
ipv6 address 2001:db8:12::2/64
end
<!-- wait 20 -->
```

On R2:

```
show ipv6 interface brief
```

### How it works

(Configuration levels, `no`, `end`, and running versus saved settings are explained in “I can’t reach the shared folder on the other side”.)

- `ipv6 address <address>/<prefix>` sets a global IPv6 address on an interface. Include `/64` so the router knows the prefix length. IPv6 letters are not case-sensitive, so `db8` and `DB8` are the same.
- Putting `no` in front removes that address.

An interface can have several IPv6 addresses at once, so adding the right one does not replace the wrong one. If you skipped the `no` line, `2001:db8:21::2/64` would stay on `Ethernet0/0` alongside `2001:db8:12::2/64`. Remove the wrong one first.

### What you should see

After you enter the commands, the prompt returns to `R2#`. A `%SYS-5-CONFIG_I` message may appear on its own to note that the configuration changed.

From R2’s `show ipv6 interface brief`, showing only the ports that are up:

```text
Ethernet0/0            [up/up]
    FE80::A8BB:CCFF:FE00:200
    2001:DB8:12::2
Ethernet0/1            [up/up]
    FE80::A8BB:CCFF:FE00:210
    2001:DB8:20::1
Loopback0              [up/up]
    FE80::A8BB:CCFF:FE00:200
    2001:DB8:2::2
```

`Ethernet0/0` now shows `2001:DB8:12::2`, and `2001:DB8:21::2` is gone.

### Why this matters

Checking `show ipv6 interface brief` after the wait confirms that only the right address is on `Ethernet0/0` before you re-test.

## Prove that it's fixed

Repeat the IPv6 ping from R1 to R2, then check R1’s IPv6 neighbor table again.

On R1:

```
ping ipv6 2001:db8:12::2
show ipv6 neighbors
```

### What you should see

From `ping ipv6 2001:db8:12::2`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 2001:DB8:12::2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/2/5 ms
```

Five `!` marks and `100 percent (5/5)` prove R1 can reach R2 over IPv6.

From `show ipv6 neighbors` (leaving out the `Age` column so it fits neatly):

```text
IPv6 Address             Link-layer Addr State Interface
2001:DB8:12::2           aabb.cc00.0200  REACH Et0/0
FE80::A8BB:CCFF:FE00:200 aabb.cc00.0200  REACH Et0/0
```

In this run, both `Et0/0` entries point to R2’s link-layer address (`aabb.cc00.0200`). Both the global address `2001:DB8:12::2` and the link-local address say `REACH`, meaning R1 recently confirmed their reachability. The generated link-local and MAC addresses, and the neighbor states, may differ on your run.

### Why this matters

The matching global prefixes in the interface output and the passing IPv6 ping show that the two ends now share the intended prefix and can talk over IPv6.
