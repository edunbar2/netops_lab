# “The branch is cut off from head office”

## See the problem for yourself

Test whether `HQ_PC` can reach `BRANCH_PC` (`10.2.2.101`), and check whether `BRANCH` has an OSPF neighbor over `Tunnel0`.

On HQ_PC:

```
ping -c 4 10.2.2.101
```

On BRANCH:

```
show ip ospf neighbor
```

### What you should see

From `HQ_PC` (this ping takes about 13 seconds to time out):

```text
PING 10.2.2.101 (10.2.2.101): 56 data bytes

--- 10.2.2.101 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

On `BRANCH`, `show ip ospf neighbor` prints nothing at all—there is no OSPF neighbor over `Tunnel0`.

### Why this matters

You now have both a failing end-to-end ping and a missing OSPF adjacency to verify after the fix.

## Find the tunnel source

Inspect `Tunnel0` on `BRANCH` to see which source interface and address it uses for its outer GRE packets.

On BRANCH:

```
show interface tunnel0
```

### How it works

(`tunnel source`, `tunnel destination`, and why a GRE tunnel can show `up`/`up` while broken are explained in “HQ PCs can’t reach the branch PCs” and the lesson *What a GRE tunnel does*.)

- `show interface tunnel0` shows the tunnel’s live state, its resolved `Tunnel source` IP and interface, its `Tunnel destination`, and its packet counters.
- `src-track` lists which interface IOS tracks to decide whether the tunnel source is up.
- `Tunnel transport MTU 1476 bytes` reflects standard 24-byte GRE overhead (a 20-byte outer IPv4 header plus a 4-byte GRE header) subtracted from a 1500-byte Ethernet MTU.
- Comparing `packets input` and `packets output` shows whether traffic is only leaving one way.

### What you should see

Keeping the state, tunnel setup, timing, and packet-counter lines (queue, error, and rate lines are left out):

```text
Tunnel0 is up, line protocol is up 
  Internet address is 172.16.0.2/30
  Tunnel linestate evaluation up
  Tunnel source 10.2.2.1 (Ethernet0/1), destination 100.64.0.2
   Tunnel Subblocks:
      src-track:
         Tunnel0 source tracking subblock associated with Ethernet0/1
          Set of tunnels with source Ethernet0/1, 1 member (includes iterators), on interface <OK>
  Tunnel protocol/transport GRE/IP
  Tunnel transport MTU 1476 bytes
  Last input never, output 00:00:03, output hang never
     0 packets input, 0 bytes, 0 no buffer
     9 packets output, 1080 bytes, 0 underruns
```

- `Tunnel source 10.2.2.1 (Ethernet0/1)` uses `Ethernet0/1`, which is `BRANCH`’s LAN port (in the same `10.2.2.0/24` subnet as `BRANCH_PC` at `10.2.2.101`)—not the WAN-facing port toward `100.64.0.2`.
- `Last input never` and `0 packets input` alongside a non-zero `packets output` count confirm that `BRANCH` sends outer GRE packets but receives none back.

### Why this matters

Because `BRANCH` sends outer GRE packets from `10.2.2.1` instead of its WAN-facing interface (`Ethernet0/0`), `HQ` and the transit network cannot match or return the tunnel traffic.

## Use the WAN-facing port as the tunnel source

Change `tunnel source` on `BRANCH`’s `Tunnel0` to `Ethernet0/0`. Wait about 60 seconds for OSPF to come up over the tunnel.

On BRANCH:

```
configure terminal
interface Tunnel0
tunnel source Ethernet0/0
end
<!-- wait 60 -->
```

### How it works

Entering `tunnel source Ethernet0/0` replaces the old `tunnel source Ethernet0/1` setting directly, so `BRANCH` builds outer GRE packets using `Ethernet0/0`’s IP address instead.

### What you should see

The prompt moves into `BRANCH(config-if)#` and back to `BRANCH#`.

### Why this matters

Both ends of the GRE tunnel now use their WAN-facing addresses as their source and match each other’s `tunnel destination`.

## Prove that it's fixed

Check `Tunnel0` and OSPF neighbors on `BRANCH`, then repeat the ping from `HQ_PC` to `BRANCH_PC`.

On BRANCH:

```
show interface tunnel0
show ip ospf neighbor
```

On HQ_PC:

```
ping -c 4 10.2.2.101
```

### What you should see

While waiting on `BRANCH`, this message appears by itself when OSPF forms over `Tunnel0`:

```text
*Dec 31 17:51:59.426: %OSPF-5-ADJCHG: Process 10, Nbr 1.1.1.1 on Tunnel0 from LOADING to FULL, Loading Done
```

From `show interface tunnel0` (keeping the same key lines as before):

```text
Tunnel0 is up, line protocol is up 
  Internet address is 172.16.0.2/30
  Tunnel linestate evaluation up
  Tunnel source 100.64.0.6 (Ethernet0/0), destination 100.64.0.2
   Tunnel Subblocks:
      src-track:
         Tunnel0 source tracking subblock associated with Ethernet0/0
          Set of tunnels with source Ethernet0/0, 1 member (includes iterators), on interface <OK>
  Tunnel protocol/transport GRE/IP
  Tunnel transport MTU 1476 bytes
  Last input 00:00:03, output 00:00:00, output hang never
     15 packets input, 1712 bytes, 0 no buffer
     23 packets output, 2708 bytes, 0 underruns
```

From `show ip ospf neighbor` on `BRANCH`:

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
1.1.1.1           0   FULL/  -        00:00:34    172.16.0.1      Tunnel0
```

From `HQ_PC`:

```text
PING 10.2.2.101 (10.2.2.101): 56 data bytes
64 bytes from 10.2.2.101: seq=0 ttl=62 time=2.574 ms
64 bytes from 10.2.2.101: seq=1 ttl=62 time=2.460 ms
64 bytes from 10.2.2.101: seq=2 ttl=62 time=2.291 ms
64 bytes from 10.2.2.101: seq=3 ttl=62 time=2.664 ms

--- 10.2.2.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.291/2.497/2.664 ms
```

- `Tunnel source` is now `100.64.0.6 (Ethernet0/0)` with `src-track` on `Ethernet0/0`, and `packets input` rose from `0` to `15`.
- `1.1.1.1` (`HQ`) is in state `FULL/  -` over `Tunnel0` (`FULL/  -` is normal on a point-to-point tunnel, as noted in “HQ PCs can’t reach the branch PCs”).
- `HQ_PC` gets all four replies from `10.2.2.101`. (Your packet counts, dead time, and ping times will differ.)

### Why this matters

Two-way tunnel counters, a `FULL` OSPF neighbor, and a working ping from `HQ_PC` to `BRANCH_PC` prove that the branch is connected again.
