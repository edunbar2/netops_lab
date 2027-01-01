# “The routes to one part of our network look wrong”

## See the problem for yourself

Ping `10.20.20.101` (`SERVER_PC`) from `AREA10_PC`, then check `R2_AREA0`’s OSPF routes.

On AREA10_PC:

```
ping -c 4 10.20.20.101
```

On R2_AREA0:

```
show ip route ospf
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”, `show ip route ospf` in “The new branch can’t reach head office”, and `O IA` / `O E2` in “R1_ABR and R3_AREA10 never become neighbors”.)

From `AREA10_PC`:

```text
PING 10.20.20.101 (10.20.20.101): 56 data bytes
64 bytes from 10.20.20.101: seq=0 ttl=60 time=3.498 ms
64 bytes from 10.20.20.101: seq=1 ttl=60 time=3.986 ms
64 bytes from 10.20.20.101: seq=2 ttl=60 time=3.494 ms
64 bytes from 10.20.20.101: seq=3 ttl=60 time=3.397 ms

--- 10.20.20.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 3.397/3.593/3.986 ms
```

From `R2_AREA0`, leaving out the code legend:

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 9 subnets, 4 masks
O IA     10.0.0.0/8 [110/20] via 10.0.12.1, 00:00:37, Ethernet0/0
O        10.20.20.0/24 [110/20] via 10.0.24.2, 00:00:36, Ethernet0/1
O        10.255.1.1/32 [110/11] via 10.0.12.1, 00:00:37, Ethernet0/0
O        10.255.4.4/32 [110/11] via 10.0.24.2, 00:00:36, Ethernet0/1
      172.16.0.0/24 is subnetted, 1 subnets
O E2     172.16.100.0 [110/20] via 10.0.24.2, 00:00:36, Ethernet0/1
```

The ping works today because more specific routes (such as `10.20.20.0/24`) still win by longest-prefix match—but look at the summary route from `R1_ABR`: `O IA 10.0.0.0/8` claims to reach **every** `10.x.x.x` address through `R1_ABR` (`10.0.12.1`), even addresses that belong in Area `0` or somewhere else.

### Why this matters

An overly broad summary route can attract traffic meant for unused or remote `10.x.x.x` subnets straight toward Area `10`, where they get dropped.

## Find the summary on the area border router

Check `R1_ABR`’s OSPF routing table and look for any `area 10 range` command in its running configuration.

On R1_ABR:

```
show ip route ospf
show running-config | include area 10 range
```

### How it works

(How an ABR summarizes networks at an area border is explained in the lesson *Why OSPF has areas*. `| include` is explained in “Which router is this switch connected to?”.)

- `area 10 range <network> <mask>` tells the ABR to replace matching Area `10` subnets with one summary LSA when advertising them into Area `0`.
- `is a summary, ..., Null0` is a discard route that the ABR installs automatically alongside a summary. Any packet matching the summary that does not match a more specific route gets dropped instead of looping.

### What you should see

From `R1_ABR`’s `show ip route ospf`, leaving out the code legend:

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 12 subnets, 4 masks
O        10.0.0.0/8 is a summary, 00:00:41, Null0
O        10.0.24.0/30 [110/20] via 10.0.12.2, 00:00:41, Ethernet0/0
O        10.10.3.3/32 [110/11] via 10.0.13.2, 00:00:41, Ethernet0/1
O        10.10.10.0/24 [110/20] via 10.0.13.2, 00:00:41, Ethernet0/1
O        10.20.20.0/24 [110/30] via 10.0.12.2, 00:00:40, Ethernet0/0
O        10.255.2.2/32 [110/11] via 10.0.12.2, 00:00:42, Ethernet0/0
O        10.255.4.4/32 [110/21] via 10.0.12.2, 00:00:40, Ethernet0/0
      172.16.0.0/24 is subnetted, 1 subnets
O E2     172.16.100.0 [110/20] via 10.0.12.2, 00:00:40, Ethernet0/0
```

From `R1_ABR`’s `show running-config | include area 10 range`:

```text
 area 10 range 10.0.0.0 255.0.0.0
```

`R1_ABR` has `area 10 range 10.0.0.0 255.0.0.0`, which installs `10.0.0.0/8` to `Null0` locally and advertises that whole `/8` into Area `0`.

### Why this matters

You found the exact line producing the overly broad `10.0.0.0/8` summary.

## Compare with the networks in area 10

Check `R3_AREA10`’s routing table to see which subnets actually live in Area `10`, and inspect `R1_ABR`’s summary LSAs.

On R3_AREA10:

```
show ip route
```

On R1_ABR:

```
show ip ospf database summary
```

### How it works

(`show ip route` is explained in “I can’t reach the shared folder on the other side”.)

- `show ip ospf database summary` displays the Type 3 summary LSAs (`Summary Net Link States`) the router holds for each area:
  - `Link State ID` is the advertised network number, and `Network Mask` is its prefix length.
  - `Advertising Router` is the ABR’s router ID (`1.1.1.1` for `R1_ABR`).
  - `Metric` is the OSPF cost the ABR advertises for reaching that prefix.

### What you should see

From `R3_AREA10`’s `show ip route`, leaving out the code legend:

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 11 subnets, 3 masks
O IA     10.0.12.0/30 [110/20] via 10.0.13.1, 00:00:47, Ethernet0/0
C        10.0.13.0/30 is directly connected, Ethernet0/0
L        10.0.13.2/32 is directly connected, Ethernet0/0
O IA     10.0.24.0/30 [110/30] via 10.0.13.1, 00:00:47, Ethernet0/0
C        10.10.3.3/32 is directly connected, Loopback0
C        10.10.10.0/24 is directly connected, Ethernet0/1
L        10.10.10.1/32 is directly connected, Ethernet0/1
O IA     10.20.20.0/24 [110/40] via 10.0.13.1, 00:00:46, Ethernet0/0
O IA     10.255.1.1/32 [110/11] via 10.0.13.1, 00:00:47, Ethernet0/0
O IA     10.255.2.2/32 [110/21] via 10.0.13.1, 00:00:47, Ethernet0/0
O IA     10.255.4.4/32 [110/31] via 10.0.13.1, 00:00:46, Ethernet0/0
      172.16.0.0/24 is subnetted, 1 subnets
O E2     172.16.100.0 [110/20] via 10.0.13.1, 00:00:46, Ethernet0/0
```

From `R1_ABR`’s `show ip ospf database summary`, keeping the `Area 0` summary LSA (Area `10` holds the specific `O IA` entries `10.0.12.0/30`, `10.0.24.0/30`, `10.20.20.0/24`, `10.255.1.1/32`, `10.255.2.2/32`, and `10.255.4.4/32`):

```text
            OSPF Router with ID (1.1.1.1) (Process ID 10)

		Summary Net Link States (Area 0)

  LS age: 89
  Options: (No TOS-capability, DC, Upward)
  LS Type: Summary Links(Network)
  Link State ID: 10.0.0.0 (summary Network Number)
  Advertising Router: 1.1.1.1
  LS Seq Number: 80000001
  Checksum: 0x4DD7
  Length: 28
  Network Mask: /8
	MTID: 0 	Metric: 10
```

Area `10`’s internal networks are `10.10.3.3/32`, `10.10.10.0/24`, and the transit link `10.0.13.0/30`. Meanwhile, Area `0` also uses `10.x.x.x` addresses (`10.0.12.0/30`, `10.0.24.0/30`, `10.20.20.0/24`, `10.255.x.x`). Summarizing Area `10` as `10.10.0.0/16` (`255.255.0.0`) covers Area `10`’s `10.10.x.x` subnets without overlapping Area `0`’s `10.0.x.x`, `10.20.x.x`, or `10.255.x.x` space.

### Why this matters

Checking both Area `10`’s routes and the summary LSA confirms the right prefix to advertise into Area `0` is `10.10.0.0/16`, not `10.0.0.0/8`.

## Make the summary cover only area 10

Replace `area 10 range 10.0.0.0 255.0.0.0` with `area 10 range 10.10.0.0 255.255.0.0` on `R1_ABR`, then wait about 60 seconds for the updated summary LSA to reach Area `0`.

On R1_ABR:

```
configure terminal
router ospf 10
no area 10 range 10.0.0.0 255.0.0.0
area 10 range 10.10.0.0 255.255.0.0
end
<!-- wait 60 -->
```

### How it works

(`no` is explained in “I can’t reach the shared folder on the other side”.)

- Removing the `/8` range withdraws the `10.0.0.0/8` summary LSA, and adding `area 10 range 10.10.0.0 255.255.0.0` advertises only `10.10.0.0/16` for Area `10`’s `10.10.x.x` prefixes. The point-to-point transit link `10.0.13.0/30` falls outside `10.10.0.0/16`, so `R1_ABR` advertises it on its own.

### What you should see

The prompt returns to `R1_ABR#`. Wait about 60 seconds before checking.

### Why this matters

Area `10` stays summarized cleanly without swallowing unrelated `10.x.x.x` space.

## Prove that it’s fixed

Verify the `range` line on `R1_ABR`, check `R2_AREA0`’s OSPF routing table, and confirm `AREA10_PC` still reaches `SERVER_PC` (`10.20.20.101`).

On R1_ABR:

```
show running-config | include area 10 range
```

On R2_AREA0:

```
show ip route ospf
```

On AREA10_PC:

```
ping -c 4 10.20.20.101
```

### What you should see

From `R1_ABR`:

```text
 area 10 range 10.10.0.0 255.255.0.0
```

From `R2_AREA0`, leaving out the code legend:

```text
Gateway of last resort is not set

      10.0.0.0/8 is variably subnetted, 10 subnets, 4 masks
O IA     10.0.13.0/30 [110/20] via 10.0.12.1, 00:01:04, Ethernet0/0
O IA     10.10.0.0/16 [110/21] via 10.0.12.1, 00:01:03, Ethernet0/0
O        10.20.20.0/24 [110/20] via 10.0.24.2, 00:01:54, Ethernet0/1
O        10.255.1.1/32 [110/11] via 10.0.12.1, 00:01:55, Ethernet0/0
O        10.255.4.4/32 [110/11] via 10.0.24.2, 00:01:54, Ethernet0/1
      172.16.0.0/24 is subnetted, 1 subnets
O E2     172.16.100.0 [110/20] via 10.0.24.2, 00:01:54, Ethernet0/1
```

From `AREA10_PC`:

```text
PING 10.20.20.101 (10.20.20.101): 56 data bytes
64 bytes from 10.20.20.101: seq=0 ttl=60 time=3.420 ms
64 bytes from 10.20.20.101: seq=1 ttl=60 time=3.152 ms
64 bytes from 10.20.20.101: seq=2 ttl=60 time=3.763 ms
64 bytes from 10.20.20.101: seq=3 ttl=60 time=3.077 ms

--- 10.20.20.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 3.077/3.353/3.763 ms
```

`O IA 10.0.0.0/8` is gone from `R2_AREA0`, replaced by `O IA 10.10.0.0/16` and `O IA 10.0.13.0/30`, and `AREA10_PC` still pings `SERVER_PC` with `0% packet loss`.

### Why this matters

Area `0` now receives an accurate summary covering Area `10`’s `10.10.x.x` subnets instead of claiming all of `10.0.0.0/8`.
