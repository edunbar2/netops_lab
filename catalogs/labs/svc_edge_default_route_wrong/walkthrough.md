# “Nothing in the office can get out to the internet”

## See the problem for yourself

Ask `INSIDE_PC` to ping the outside test server (`198.51.100.100`). A ping with no replies takes about 13 seconds, so wait until the prompt returns.

On INSIDE_PC:

```
ping -c 4 198.51.100.100
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”.)

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

None of the four packets come back (`100% packet loss`).

### Why this matters

You now have a failing test to repeat after your fix.

## Check the translation is in place

The ticket says NAT looks right, so confirm on `EDGE` whether there are active translations and whether the NAT lines are present.

On EDGE:

```
show ip nat translations
show running-config | include ip nat
```

### What you should see

(`show ip nat translations`, `ip nat inside`, and `ip nat outside` are explained in “Nobody can get online since the router was replaced”; `overload` in “Only one of us can get online at a time”; and `| include` in “Which router is this switch connected to?”.)

`show ip nat translations` prints nothing, because no traffic is being translated yet.

From `show running-config | include ip nat`:

```text
 ip nat outside
 ip nat inside
ip nat inside source list 100 interface Ethernet0/0 overload
```

Both `ip nat outside` and `ip nat inside` are configured, along with the `overload` rule using access list `100` and `Ethernet0/0`. Because `| include` hides the `interface` lines above them, this output alone does not show which port has which role, only that the NAT lines are in place.

### Why this matters

NAT is configured, and nothing is hitting it yet. Check how `EDGE` routes traffic toward the internet next.

## Check the default route

Check whether `EDGE` has an active default route, inspect the static route typed into the running configuration, and list `EDGE`’s interface addresses.

On EDGE:

```
show ip route 0.0.0.0
show running-config | include ^ip route
show ip interface brief
```

### How it works

(`show ip interface brief` is explained in “I can print, but no websites open”, and why an unreachable next hop keeps a static route out of the routing table in “The other office went dark after a change”.)

- In `| include ^ip route`, the `^` means “starts with,” so only lines beginning with `ip route` are shown (skipping comments or indented lines that happen to contain those words).
- `% Network not in table` means `EDGE` has no active default route (`0.0.0.0/0`) in its routing table right now.

### What you should see

From `show ip route 0.0.0.0`:

```text
% Network not in table
```

From `show running-config | include ^ip route`:

```text
ip route 0.0.0.0 0.0.0.0 203.0.113.254
```

From `show ip interface brief`, leaving out the unused `administratively down` ports (`Ethernet0/2` through `Serial9/3`):

```text
Interface              IP-Address      OK? Method Status                Protocol
Ethernet0/0            203.0.113.2     YES manual up                    up
Ethernet0/1            10.50.50.1      YES manual up                    up
Loopback0              10.255.50.1     YES manual up                    up
```

The default route **is** configured, and it points to `203.0.113.254`. `EDGE`’s outside port `Ethernet0/0` is `203.0.113.2`, so check its subnet mask and the address on `ISP` next.

### Why this matters

Because `EDGE` cannot reach `203.0.113.254`, it leaves the default route out of the routing table, and traffic for the internet stops at `EDGE`. `show ip interface brief` hides the subnet mask and does not show the other end of the cable, so check both before you replace the route.

## Find the provider's address

Check the subnet mask on `EDGE`’s outside port, then check `ISP`’s interface addresses to see the real address at the other end of the link.

On EDGE:

```
show ip interface Ethernet0/0 | include Internet address
```

On ISP:

```
show ip interface brief
```

### How it works

(`show ip interface` and subnet masks are explained in “My PC can’t open anything on the other PC”, `show ip interface brief` in “I can print, but no websites open”, and `| include` in “Which router is this switch connected to?”.)

- `show ip interface Ethernet0/0 | include Internet address` keeps only the line showing the port’s address and prefix length (like `/30`), which `show ip interface brief` leaves out.
- A `/30` network (`203.0.113.0/30`) has four addresses: `.0` (network), `.1` and `.2` (the two usable addresses for the two ends of the link), and `.3` (broadcast).

### What you should see

From `EDGE`:

```text
  Internet address is 203.0.113.2/30
```

From `ISP`, leaving out the unused `administratively down` ports (`Ethernet0/1` through `Serial9/3`):

```text
Interface              IP-Address      OK? Method Status                Protocol
Ethernet0/0            203.0.113.1     YES manual up                    up
Loopback0              198.51.100.100  YES manual up                    up
```

`EDGE`’s `Ethernet0/0` is `203.0.113.2/30`, so `203.0.113.254` is not on that link. `ISP`’s `Ethernet0/0` is `203.0.113.1`, the other usable address in the `/30`. (`Loopback0` is the `198.51.100.100` test address you are trying to reach.)

### Why this matters

You now have the provider’s real address straight from the devices, rather than guessing.

## Point the default route at the provider

Remove the wrong default route on `EDGE` and add one pointing to `ISP` (`203.0.113.1`). After `end`, wait about 20 seconds for the change to settle.

On EDGE:

```
configure terminal
no ip route 0.0.0.0 0.0.0.0 203.0.113.254
ip route 0.0.0.0 0.0.0.0 203.0.113.1
end
<!-- wait 20 -->
```

### How it works

(`no`, configuration levels, and `end` are explained in “I can’t reach the shared folder on the other side”; default routes with `0.0.0.0 0.0.0.0` in “Internal sites work, but the internet doesn’t”; and removing a wrong static route first in “The other office went dark after a change”.)

### What you should see

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#no ip route 0.0.0.0 0.0.0.0 203.0.113.254
EDGE(config)#ip route 0.0.0.0 0.0.0.0 203.0.113.1
EDGE(config)#end
```

A `%SYS-5-CONFIG_I` message may appear afterward; it only notes that the configuration changed.

### Why this matters

Removing the bad entry leaves only one clean default route pointing at the provider’s real address.

## Prove that it’s fixed

Repeat the ping from `INSIDE_PC` to `198.51.100.100`, then check how `EDGE` forwards packets to that address.

On INSIDE_PC:

```
ping -c 4 198.51.100.100
```

On EDGE:

```
show ip cef 198.51.100.100
```

### How it works

- **CEF** (Cisco Express Forwarding) is the fast lookup table a router uses when forwarding packets.
- `show ip cef 198.51.100.100` shows the route entry that matches that destination, the next hop IP address, and the outgoing interface.

### What you should see

From `INSIDE_PC`:

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes
64 bytes from 198.51.100.100: seq=0 ttl=254 time=2.303 ms
64 bytes from 198.51.100.100: seq=1 ttl=254 time=2.404 ms
64 bytes from 198.51.100.100: seq=2 ttl=254 time=2.317 ms
64 bytes from 198.51.100.100: seq=3 ttl=254 time=2.291 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.291/2.328/2.404 ms
```

All four replies come back with `0% packet loss`. `ttl=254` confirms the reply left the `ISP` loopback (TTL `255`) and crossed `EDGE` once on the way back.

From `EDGE`:

```text
0.0.0.0/0
  nexthop 203.0.113.1 Ethernet0/0
```

(`%SYS-5-CONFIG_I: Configured from console by console` may print right before the output.) `198.51.100.100` now matches `0.0.0.0/0` and forwards out of `Ethernet0/0` to `203.0.113.1`.

### Why this matters

The passing ping proves traffic leaves the office and replies come back, and the CEF entry confirms `EDGE` is using your new default route to reach the provider.
