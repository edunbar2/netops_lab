# “My PC can’t reach anything beyond our own network”

## See the problem for yourself

Ask `A_PC1` to ping `COMPA_EDGE1`’s loopback (`10.255.10.1`). A ping with no replies takes about 13 seconds.

On A_PC1:

```
ping -c 4 10.255.10.1
```

### What you should see

```text
PING 10.255.10.1 (10.255.10.1): 56 data bytes

--- 10.255.10.1 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

(`ping` and `-c` are explained in “I can print, but no websites open”.) All four packets are lost (`100% packet loss`).

### Why this matters

You now have a failing test to repeat after your fix.

## Check where the policy sends A_PC1's traffic

Check whether Policy-Based Routing (PBR) is active on `COMPA_CORE`, and inspect the route map it uses.

On COMPA_CORE:

```
show ip policy
show route-map
```

### How it works

(What PBR does and that it runs inbound before normal routing are covered in the lesson *Which route wins, and how to overrule it*.)

- `show ip policy` lists every interface that has a PBR route map attached and names that route map.
- `show route-map` shows each sequence number (here `permit, sequence 10`), its `Match clauses` (which traffic matches), its `Set clauses` (what the router does to matching traffic), and `Policy routing matches` (a running count of packets and bytes steered by that entry).

### What you should see

From `show ip policy`:

```text
Interface      Route map
Ethernet0/2    BAD_PBR
```

From `show route-map`:

```text
route-map BAD_PBR, permit, sequence 10
  Match clauses:
    ip address (access-lists): 120
  Set clauses:
    ip next-hop 10.10.10.101
  Policy routing matches: 4 packets, 392 bytes
```

`BAD_PBR` is applied on `Ethernet0/2` (the LAN facing `A_PC1`), and its match counter already shows `4 packets`—matching the four pings you just sent. It sets `ip next-hop 10.10.10.101`.

### Why this matters

`10.10.10.101` is `A_PC1`’s own address on the `10.10.10.0/24` LAN. A PC is not a router and does not forward packets, so PBR is sending `A_PC1`’s traffic straight back to `A_PC1`.

## Find the address of the router on the link to COMPA_CORE

Check `COMPA_CORE`’s interface addresses to see which subnet connects it to `COMPA_EDGE1`.

On COMPA_CORE:

```
show ip interface brief
```

### What you should see

Showing the header and the active interfaces (all other interfaces are `unassigned` and `administratively down`):

```text
Interface              IP-Address      OK? Method Status                Protocol
Ethernet0/0            10.100.0.6      YES manual up                    up
Ethernet0/1            10.100.0.10     YES manual up                    up
Ethernet0/2            10.10.10.1      YES manual up                    up
Loopback0              10.255.10.10    YES manual up                    up
```

(`show ip interface brief` is explained in “I can print, but no websites open”.)

`Ethernet0/0` (the link to `COMPA_EDGE1`) uses `10.100.0.6` on the `10.100.0.4/30` point-to-point subnet, where the two usable host addresses are `10.100.0.5` and `10.100.0.6`. That makes `10.100.0.5` `COMPA_EDGE1`’s address on that link.

### Why this matters

A PBR `set ip next-hop` must point to a router on a directly connected link—here, `COMPA_EDGE1` at `10.100.0.5`—not a host on the LAN.

## Point the policy at COMPA_EDGE1's address on that link

Update sequence `10` of route map `BAD_PBR` to remove `10.10.10.101` and set `10.100.0.5` as the next hop. After `end`, wait about 30 seconds before you check.

On COMPA_CORE:

```
configure terminal
route-map BAD_PBR permit 10
no set ip next-hop 10.10.10.101
set ip next-hop 10.100.0.5
end
<!-- wait 30 -->
```

### How it works

- `route-map BAD_PBR permit 10` opens the existing sequence `10` so you can edit it in place without deleting the `match` clause.
- `no set ip next-hop 10.10.10.101` removes the wrong next hop before `set ip next-hop 10.100.0.5` sets the right one.

### What you should see

The prompt returns to `COMPA_CORE#`. The `%SYS-5-CONFIG_I` message may appear afterward to note that the configuration changed.

### Why this matters

PBR still matches `A_PC1`’s traffic via access list `120`, and now forwards it to `COMPA_EDGE1` instead of bouncing it back onto the LAN.

## Prove that it's fixed

Repeat the ping from `A_PC1`, then check `show route-map` on `COMPA_CORE` to confirm the policy itself matched the new packets.

On A_PC1:

```
ping -c 4 10.255.10.1
```

On COMPA_CORE:

```
show route-map
```

### What you should see

From `A_PC1`:

```text
PING 10.255.10.1 (10.255.10.1): 56 data bytes
64 bytes from 10.255.10.1: seq=0 ttl=254 time=1.930 ms
64 bytes from 10.255.10.1: seq=1 ttl=254 time=1.848 ms
64 bytes from 10.255.10.1: seq=2 ttl=254 time=1.888 ms
64 bytes from 10.255.10.1: seq=3 ttl=254 time=2.072 ms

--- 10.255.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.848/1.934/2.072 ms
```

From `COMPA_CORE`:

```text
route-map BAD_PBR, permit, sequence 10
  Match clauses:
    ip address (access-lists): 120
  Set clauses:
    ip next-hop 10.100.0.5
  Policy routing matches: 8 packets, 784 bytes
```

All four replies return (`0% packet loss`, reply times will vary), and `Policy routing matches` climbed from `4 packets, 392 bytes` to `8 packets, 784 bytes` while pointing at `10.100.0.5`.

### Why this matters

Checking both the ping and the match counter proves the fix works and that traffic is still taking the policy route through `COMPA_EDGE1`.
