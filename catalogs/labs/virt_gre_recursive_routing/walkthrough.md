# “The link to the branch keeps dropping”

## See the problem

Test connectivity from HQ_PC to BRANCH_PC (`10.2.2.101`). Then inspect HQ’s log for tunnel messages, check HQ’s static routes, look up `100.64.0.6` in HQ’s routing table, and check `Tunnel0`.

On HQ_PC:

```
ping -c 4 10.2.2.101
```

On HQ:

```
show logging | include TUN
show running-config | include ip route
show ip route 100.64.0.6
show interfaces Tunnel0
```

### How it works

(`show ip route <network>` is explained in “Why does our traffic use the slow backup link?”, and `| include` in “Which router is this switch connected to?”.)

- A **GRE tunnel** wraps packets from one network inside new IP packets addressed to the tunnel’s remote endpoint (`destination`). Those outer packets have to travel over the real physical network (the **underlay**).
- **Recursive routing** happens when the router tries to reach the tunnel’s `destination` address through the tunnel itself—an impossible loop. IOS disables the tunnel briefly and logs `%TUN-5-RECURDOWN`.
- `show interfaces Tunnel0` shows the tunnel’s status, `Tunnel source` and `destination`, `Tunnel linestate evaluation`, and the last times it changed state.

### What you should see

From HQ_PC’s `ping` (it took about 13 seconds to finish):

```text
--- 10.2.2.101 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

Right away on HQ’s console, `Tunnel0` disables itself:

```text
*Dec 31 07:39:59.367: %TUN-5-RECURDOWN: Tunnel0 temporarily disabled due to recursive routing
*Dec 31 07:39:59.367: %LINEPROTO-5-UPDOWN: Line protocol on Interface Tunnel0, changed state to down
```

From `show logging | include TUN`:

```text
*Dec 31 07:38:49.361: %TUN-5-RECURDOWN: Tunnel0 temporarily disabled due to recursive routing
*Dec 31 07:39:59.367: %TUN-5-RECURDOWN: Tunnel0 temporarily disabled due to recursive routing
*Dec 31 07:39:59.368: %OSPF-5-ADJCHG: Process 10, Nbr 2.2.2.2 on Tunnel0 from EXSTART to DOWN, Neighbor Down: Interface down or detached
```

From `show running-config | include ip route`:

```text
ip route 0.0.0.0 0.0.0.0 100.64.0.1
ip route 100.64.0.6 255.255.255.255 Tunnel0
```

From `show ip route 100.64.0.6`:

```text
% Subnet not in table
```

From `show interfaces Tunnel0` (keeping only the state, tunnel setup, and state-change lines; MTU/bandwidth/TTL details, subblocks, and packet counters are left out):

```text
Tunnel0 is up, line protocol is down 
  Internet address is 172.16.0.1/30
  Tunnel linestate evaluation down - no output interface
  Tunnel source 100.64.0.2 (Ethernet0/0), destination 100.64.0.6
  Tunnel state info: 
    State change to up   : Dec 31 2026 07:39:49
    State change to down : Dec 31 2026 07:39:59
```

- HQ_PC cannot reach BRANCH_PC (`100% packet loss`).
- HQ logged `%TUN-5-RECURDOWN` twice (`07:38:49` and `07:39:59`), and `Tunnel0` went from `up` at `07:39:49` to `down` ten seconds later. The OSPF neighbor (`2.2.2.2`) drops with it.
- `show ip route 100.64.0.6` prints `% Subnet not in table` here because `Tunnel0` is down at that moment, so IOS withdrew the static route pointing through it. (It will still print `% Subnet not in table` after the fix, because only the default route `0.0.0.0/0` covers `100.64.0.6`.)
- `show running-config | include ip route` shows the real fault: `ip route 100.64.0.6 255.255.255.255 Tunnel0` sends traffic for the tunnel’s own destination (`100.64.0.6`) back into `Tunnel0`.

### Why this matters

Every time `Tunnel0` comes up, the `/32` static route takes over and loops the outer GRE packets back into `Tunnel0`. IOS catches the loop, shuts the tunnel down, waits, and tries again—so the link flaps continuously. You have found the cause.

## Route the tunnel’s destination through the underlay

Remove the static route pointing `100.64.0.6/32` into `Tunnel0` so HQ uses its default route (`0.0.0.0/0` via `100.64.0.1`) over the underlay instead. Wait about a minute afterward for `Tunnel0` to recover.

On HQ:

```
configure terminal
no ip route 100.64.0.6 255.255.255.255 Tunnel0
end
<!-- wait 60 -->
```

### How it works

(`no ip route` is explained in “The other office went dark after a change”.)

- Deleting the bad `/32` static route leaves the existing default route (`ip route 0.0.0.0 0.0.0.0 100.64.0.1`), which reaches `100.64.0.6` through the physical WAN link (`Ethernet0/0`) instead of `Tunnel0`.

### What you should see

The prompt returns to `HQ#`. Wait about 60 seconds—in the recording, `Tunnel0` comes back up nearly a minute after the change (from `07:40:06` to `07:40:59`).

### Why this matters

Removing the recursive route lets the outer GRE packets travel over the real network without looping.

## Prove that it’s fixed

Check HQ’s tunnel log, route lookup, and `Tunnel0` status, then repeat the ping from HQ_PC to BRANCH_PC.

On HQ:

```
show logging | include TUN
show ip route 100.64.0.6
show interfaces Tunnel0
```

On HQ_PC:

```
ping -c 4 10.2.2.101
```

### What you should see

While waiting on HQ, `Tunnel0` and OSPF come back up by themselves:

```text
*Dec 31 07:40:59.371: %LINEPROTO-5-UPDOWN: Line protocol on Interface Tunnel0, changed state to up
*Dec 31 07:40:59.385: %OSPF-5-ADJCHG: Process 10, Nbr 2.2.2.2 on Tunnel0 from LOADING to FULL, Loading Done
```

From `show logging | include TUN`:

```text
*Dec 31 07:38:49.361: %TUN-5-RECURDOWN: Tunnel0 temporarily disabled due to recursive routing
*Dec 31 07:39:59.367: %TUN-5-RECURDOWN: Tunnel0 temporarily disabled due to recursive routing
```

From `show ip route 100.64.0.6`:

```text
% Subnet not in table
```

From `show interfaces Tunnel0` (again keeping only the state, tunnel setup, and state-change lines):

```text
Tunnel0 is up, line protocol is up 
  Internet address is 172.16.0.1/30
  Tunnel linestate evaluation up
  Tunnel source 100.64.0.2 (Ethernet0/0), destination 100.64.0.6
  Tunnel state info: 
    State change to up   : Dec 31 2026 07:40:59
    State change to down : Dec 31 2026 07:39:59
    Last state info      : down - no output interface
```

From HQ_PC’s `ping`:

```text
64 bytes from 10.2.2.101: seq=0 ttl=62 time=3.877 ms
64 bytes from 10.2.2.101: seq=1 ttl=62 time=3.960 ms
64 bytes from 10.2.2.101: seq=2 ttl=62 time=3.806 ms
64 bytes from 10.2.2.101: seq=3 ttl=62 time=3.576 ms

--- 10.2.2.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 3.576/3.804/3.960 ms
```

- No new `%TUN-5-RECURDOWN` message appeared after `07:39:59` (only the two earlier entries remain in the log).
- `show ip route 100.64.0.6` still prints `% Subnet not in table`, because only the default route `0.0.0.0/0` covers `100.64.0.6`—that is normal here, not a sign the fix failed.
- `Tunnel0` is `up/up` with `Tunnel linestate evaluation up`, OSPF neighbor `2.2.2.2` reached `FULL`, and HQ_PC gets all four replies from BRANCH_PC.

### Why this matters

The tunnel stays up, OSPF reaches `FULL`, and end-to-end pings succeed, confirming that removing the recursive static route fixed the flapping link.
