# “Our PCs don’t take the special path we set up”

## See the policy route’s access list

Check access list `121` on `COMPA_CORE` to see which source subnet the policy route matches.

On COMPA_CORE:

```
show access-lists 121
```

### How it works

(Policy-Based Routing and route maps are explained in the lessons *Which route wins, and how to overrule it* and *How prefix lists and route maps decide*. `show access-lists` and wildcard masks are explained in “The wrong office subnet gets translated”.)

- Adding `121` displays only that numbered access list.

### What you should see

```text
Extended IP access list 121
    10 permit ip 10.99.99.0 0.0.0.255 any
```

Access list `121` matches source network `10.99.99.0 0.0.0.255` (`10.99.99.0/24`), not Company A’s user LAN (`10.10.10.0/24`).

### Why this matters

The policy route steers only traffic permitted by this access list, so a wrong source subnet keeps `A_PC1`’s packets from ever being matched.

## Ping the test address from the PC

Send four pings from `A_PC1` to `10.255.10.1` so you can check whether the policy route catches them.

On A_PC1:

```
ping -c 4 10.255.10.1
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”.)

```text
PING 10.255.10.1 (10.255.10.1): 56 data bytes
64 bytes from 10.255.10.1: seq=0 ttl=254 time=1.697 ms
64 bytes from 10.255.10.1: seq=1 ttl=254 time=1.563 ms
64 bytes from 10.255.10.1: seq=2 ttl=254 time=1.749 ms
64 bytes from 10.255.10.1: seq=3 ttl=254 time=1.832 ms

--- 10.255.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.563/1.710/1.832 ms
```

All four pings succeed (`4 packets transmitted, 4 packets received, 0% packet loss`).

### Why this matters

Generating real traffic from `A_PC1` lets you test whether the policy route’s match counter increases, even when normal routing already delivers the packets.

## Check that the policy route catches the user LAN

Display the route map on `COMPA_CORE` and look at the match counter.

On COMPA_CORE:

```
show route-map
```

### How it works

- `show route-map` lists each route map, its action (`permit` or `deny`), and its `sequence` number.
- `Match clauses:` shows what selects traffic (`ip address (access-lists): 121`).
- `Set clauses:` shows the override action (`ip next-hop 10.100.0.5`).
- `Policy routing matches:` counts how many packets and bytes have matched this sequence since counters started.

### What you should see

```text
route-map PBR_NO_MATCH, permit, sequence 10
  Match clauses:
    ip address (access-lists): 121 
  Set clauses:
    ip next-hop 10.100.0.5
  Policy routing matches: 0 packets, 0 bytes
```

`PBR_NO_MATCH` points to access list `121` and sets next hop `10.100.0.5`, but `Policy routing matches` is `0 packets, 0 bytes`.

### Why this matters

A counter of zero right after `A_PC1` pinged confirms that the user LAN is missing the policy route and falling back to normal destination-based routing.

## Make access list 121 match the user LAN

Replace access list `121` on `COMPA_CORE` so it matches `10.10.10.0/24` instead of `10.99.99.0/24`. Wait about 30 seconds before testing the ping again.

On COMPA_CORE:

```
configure terminal
no access-list 121
access-list 121 permit ip 10.10.10.0 0.0.0.255 any
end
<!-- wait 30 -->
```

### How it works

- `no access-list 121` deletes the numbered access list so the wrong entry is gone.
- `access-list 121 permit ip 10.10.10.0 0.0.0.255 any` recreates extended numbered list `121` to permit any IP traffic from source network `10.10.10.0/24`.

### What you should see

The prompt returns to `COMPA_CORE#`. Wait about 30 seconds before running the next step.

### Why this matters

Now that access list `121` names `A_PC1`’s subnet, `PBR_NO_MATCH` can match inbound traffic from the user LAN and send it to `10.100.0.5`.

## Prove that it’s fixed

Send four pings from `A_PC1` to `10.255.10.1`, then check `show route-map` on `COMPA_CORE`.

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
64 bytes from 10.255.10.1: seq=0 ttl=254 time=2.110 ms
64 bytes from 10.255.10.1: seq=1 ttl=254 time=1.586 ms
64 bytes from 10.255.10.1: seq=2 ttl=254 time=1.868 ms
64 bytes from 10.255.10.1: seq=3 ttl=254 time=1.796 ms

--- 10.255.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.586/1.840/2.110 ms
```

From `COMPA_CORE`:

```text
route-map PBR_NO_MATCH, permit, sequence 10
  Match clauses:
    ip address (access-lists): 121 
  Set clauses:
    ip next-hop 10.100.0.5
  Policy routing matches: 4 packets, 392 bytes
```

The pings succeed (`4 packets transmitted, 4 packets received, 0% packet loss`), and `Policy routing matches` now counts `4 packets, 392 bytes`—one match for each ping packet.

### Why this matters

A matching count of four proves the policy route is catching `A_PC1`’s traffic and overriding the normal routing lookup.
