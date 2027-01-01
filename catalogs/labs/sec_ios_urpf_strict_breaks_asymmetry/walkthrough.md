# “Nothing I send from my PC gets a reply”

## Ping the outside client from the user PC

Start on `USER_PC` and ping `OUTSIDE_CLIENT` (`198.51.100.100`) to see the failure for yourself.

On USER_PC:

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

None of the four pings get a reply (`100% packet loss`).

### Why this matters

You have a clear failing test to repeat after you change `EDGE_R`.

## Look at the firewall-facing port on EDGE_R

Return traffic from `OUTSIDE_CLIENT` comes back into `EDGE_R` through `Ethernet0/0` (toward `ASAV1`). Check the port’s configuration, its interface drop counter, and `EDGE_R`’s default route.

On EDGE_R:

```
show running-config interface Ethernet0/0
show ip interface Ethernet0/0
show ip route 0.0.0.0
```

### How it works

(`show running-config interface` is explained in “Since I moved desks, nothing works”, `show ip interface` in “My PC can’t open anything on the other PC”, and `show ip route <network>` in “Why does our traffic use the slow backup link?”.)

- `ip verify unicast source reachable-via rx` turns on **strict Unicast Reverse Path Forwarding (uRPF)** on packets entering the interface.
- For each arriving packet, the router checks its routing table for the packet’s source address and asks: would I send a reply back out this same port? If not, the packet is dropped.
- By default, strict uRPF does **not** treat a default route (`0.0.0.0/0`) as a valid match.
- In `show ip interface`, the `IP verify source reachable-via RX` block shows whether strict uRPF is active and counts how many packets it has dropped (`verification drops`).

### What you should see

From `show running-config interface Ethernet0/0` (the header lines are omitted):

```text
interface Ethernet0/0
 description to ASAV inside
 ip address 10.150.254.1 255.255.255.252
 ip verify unicast source reachable-via rx
end
```

From `show ip interface Ethernet0/0` (unrelated lines are omitted):

```text
Ethernet0/0 is up, line protocol is up
  Internet address is 10.150.254.1/30
```

```text
  Input features: uRPF, MCI Check
```

```text
  IP verify source reachable-via RX
   4 verification drops
   0 suppressed verification drops
   0 verification drop-rate
```

From `show ip route 0.0.0.0`:

```text
Routing entry for 0.0.0.0/0, supernet
  Known via "static", distance 1, metric 0, candidate default path
  Routing Descriptor Blocks:
  * 10.150.254.2
      Route metric is 0, traffic share count is 1
```

Look at the verification drops the counter shows (`verification drops`); they include the four pings you just sent from `USER_PC`. `EDGE_R`’s only route back to `198.51.100.100` is the static default route (`0.0.0.0/0`) via `10.150.254.2` (`ASAV1`), and strict uRPF on `Ethernet0/0` does not allow the default route to satisfy the check. Your drop count will differ if you sent more or fewer packets.

### Why this matters

The drop counter rises with the missing replies, proving that strict uRPF—not routing or the firewall—is dropping the return packets.

## Allow the default route in the source check

Replace the strict uRPF command on `Ethernet0/0` with the version that includes `allow-default`, then wait about 30 seconds before testing.

On EDGE_R:

```
configure terminal
interface Ethernet0/0
no ip verify unicast source reachable-via rx
ip verify unicast source reachable-via rx allow-default
end
<!-- wait 30 -->
```

### How it works

- `allow-default` keeps strict uRPF checking that the return interface matches `Ethernet0/0`, but lets the default route (`0.0.0.0/0`) count as a valid route for the source address.

### What you should see

Your prompt returns to `EDGE_R#`. Wait about 30 seconds before running the test again.

### Why this matters

Adding `allow-default` stops `EDGE_R` from dropping legitimate return packets that rely on the default route while keeping source-address checking enabled.

## Prove that it’s fixed

Repeat the ping from `USER_PC` to `OUTSIDE_CLIENT` (`198.51.100.100`).

On USER_PC:

```
ping -c 4 198.51.100.100
```

### What you should see

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes
64 bytes from 198.51.100.100: seq=0 ttl=62 time=14.408 ms
64 bytes from 198.51.100.100: seq=1 ttl=62 time=12.857 ms
64 bytes from 198.51.100.100: seq=2 ttl=62 time=11.746 ms
64 bytes from 198.51.100.100: seq=3 ttl=62 time=12.065 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 11.746/12.769/14.408 ms
```

All four pings now get replies (`4 packets received, 0% packet loss`). Your round-trip times will differ.

### Why this matters

Return traffic from `198.51.100.100` now passes the uRPF check on `Ethernet0/0`, restoring reachability from `USER_PC` to `OUTSIDE_CLIENT`.
