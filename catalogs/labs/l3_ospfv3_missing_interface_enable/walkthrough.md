# “R1 and R3 never become neighbors on the new addresses”

## See the problem

Check R1’s OSPFv3 neighbors, then inspect R3’s interface facing R1 (`Ethernet0/0`).

On R1:

```
show ipv6 ospf neighbor
```

On R3:

```
show running-config interface Ethernet0/0
```

### How it works

(`show running-config interface` is explained in “Since I moved desks, nothing works”, and `show ipv6 ospf neighbor` in “Our branch can only reach other sites on the old address”.)

- In `show ipv6 ospf neighbor`, `Interface ID` is a number the router assigns to the link (instead of an IPv4 address), and `Interface` names the local port facing that neighbor.

### What you should see

From R1:

```text
            OSPFv3 Router with ID (1.1.1.1) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
2.2.2.2           1   FULL/DR         00:00:33    1               Ethernet0/0
```

From R3:

```text
interface Ethernet0/0
 description to R1
 ip address 10.60.13.2 255.255.255.252
 ipv6 address 2001:DB8:60:13::2/64
end
```

- R1 is neighbors with R2 (`2.2.2.2`), not R3 (`3.3.3.3`).
- R3’s `Ethernet0/0` has both its IPv4 and IPv6 addresses, but no `ipv6 ospf` line.

### Why this matters

Even with working IPv4 and IPv6 addresses on the link, OSPFv3 will not send hello packets or form a neighbor on an interface until OSPFv3 is enabled on that port.

## Compare with a working OSPFv3 interface

Look at the other end of the same link—`Ethernet0/1` on R1—to see what is missing on R3.

On R1:

```
show running-config interface Ethernet0/1
```

### What you should see

```text
interface Ethernet0/1
 description to R3
 ip address 10.60.13.1 255.255.255.252
 ipv6 address 2001:DB8:60:13::1/64
 ipv6 ospf 10 area 0
end
```

R1’s `Ethernet0/1` has `ipv6 ospf 10 area 0`. R3’s `Ethernet0/0` is missing that line.

### Why this matters

Comparing both ends confirms the process ID (`10`) and area (`0`) you need on R3. You have found the cause.

## Enable OSPFv3 on R3’s link to R1

Turn on OSPFv3 process `10` in area `0` on R3’s `Ethernet0/0`, then wait about 60 seconds for the neighbor relationship to settle.

On R3:

```
configure terminal
interface Ethernet0/0
ipv6 ospf 10 area 0
end
<!-- wait 60 -->
```

### How it works

(`ipv6 ospf 10 area 0` is explained in “Our branch can only reach other sites on the old address”.)

OSPFv3 does not use `network` statements here—it runs only on interfaces where `ipv6 ospf <process> area <area>` is set.

### What you should see

The prompt moves to `R3(config-if)#` and returns to `R3#` after `end`. Wait about 60 seconds before checking.

### Why this matters

Adding this one line starts OSPFv3 on the R3–R1 link without disturbing R3’s other ports.

## Prove that it’s fixed

Verify that R3 (`3.3.3.3`) appears as a `FULL` neighbor on R1, and ping R1’s link address (`2001:db8:60:13::1`) from R3.

On R1:

```
show ipv6 ospf neighbor
```

On R3:

```
ping 2001:db8:60:13::1
```

### What you should see

R1 logs the adjacency message and `show ipv6 ospf neighbor` lists `3.3.3.3`:

```text
*Dec 31 07:27:35.343: %OSPFv3-5-ADJCHG: Process 10, Nbr 3.3.3.3 on Ethernet0/1 from LOADING to FULL, Loading Done
```

```text
            OSPFv3 Router with ID (1.1.1.1) (Process ID 10)

Neighbor ID     Pri   State           Dead Time   Interface ID    Interface
3.3.3.3           1   FULL/BDR        00:00:35    1               Ethernet0/1
2.2.2.2           1   FULL/DR         00:00:39    1               Ethernet0/0
```

R3 logs the adjacency message (along with `%SYS-5-CONFIG_I`) and the ping succeeds:

```text
*Dec 31 07:27:35.344: %OSPFv3-5-ADJCHG: Process 10, Nbr 1.1.1.1 on Ethernet0/0 from LOADING to FULL, Loading Done
```

```text
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/2/5 ms
```

### Why this matters

R1 and R3 are now `FULL` OSPFv3 neighbors on process `10`, area `0`, confirming that the missing interface line on R3 `Ethernet0/0` was the fault.
