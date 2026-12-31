# “Why does our traffic use the slow backup link?”

## See which way R1 sends the traffic

R1 and R2 have two links between them: the main link (`10.12.12.1` to `10.12.12.2`) and a backup link (`10.12.13.1` to `10.12.13.2`). Ask R1 how it reaches `192.168.20.0`.

On R1:

```
show ip route 192.168.20.0
```

### How it works

(`show ip route` is explained in “I can’t reach the shared folder on the other side”, and static routes in “We can’t reach the other office”.)

- `show ip route 192.168.20.0` shows the full routing details for one network instead of the whole routing table.
- **Administrative distance** (AD) measures how much a router trusts a route source (as taught in “How routers pick a route”). The lowest number wins. A normal static route defaults to distance `1`.
- A **floating static route** is a backup static route with a higher AD (for example `10`). While the main route (distance `1`) works, the backup stays out of the table. If the main route disappears, the backup “floats” in and takes over.

### What you should see

```text
Routing entry for 192.168.20.0/24
  Known via "static", distance 1, metric 0
  Routing Descriptor Blocks:
    10.12.13.2
      Route metric is 0, traffic share count is 1
  * 10.12.12.2
      Route metric is 0, traffic share count is 1
```

- `distance 1` is the administrative distance for both paths listed below.
- `Routing Descriptor Blocks:` lists **two** next hops: `10.12.13.2` (the backup link) and `10.12.12.2` (the main link, marked with `*`).
- Because both have `traffic share count is 1` at the same distance, R1 uses both links together.

### Why this matters

R1 is sharing traffic across the backup link instead of saving it for an outage.

## Compare the static routes

Check the static route lines in the running configuration on both R1 and R2. R2 already uses its backup link properly.

On R1:

```
show running-config | include ip route
```

On R2:

```
show running-config | include ip route
```

### What you should see

From R1:

```text
ip route 192.168.20.0 255.255.255.0 10.12.12.2
ip route 192.168.20.0 255.255.255.0 10.12.13.2
```

From R2:

```text
ip route 192.168.10.0 255.255.255.0 10.12.12.1
ip route 192.168.10.0 255.255.255.0 10.12.13.1 10
```

(`| include` is explained in “Which router is this switch connected to?”.)

On R2, the backup line (`10.12.13.1`) ends with `10`, giving it an AD of `10`. On R1, the backup line (`10.12.13.2`) has no number at the end, so it defaults to `1`—a tie with `10.12.12.2`.

### Why this matters

Comparing R1 with working R2 shows the missing AD number (`10`) on R1’s backup route.

## Make the backup route wait its turn

Remove R1’s backup static route without an AD, then add it back with AD `10`. After `end`, wait about 10 seconds for the change to settle.

On R1:

```
configure terminal
no ip route 192.168.20.0 255.255.255.0 10.12.13.2
ip route 192.168.20.0 255.255.255.0 10.12.13.2 10
end
<!-- wait 10 -->
```

### How it works

(`no`, configuration levels, and `end` are explained in “I can’t reach the shared folder on the other side”, and removing a static route with `no ip route` in “The other office went dark after a change”.)

- Putting `10` at the end of `ip route` sets that route’s administrative distance to `10`.

### What you should see

```text
R1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
R1(config)#no ip route 192.168.20.0 255.255.255.0 10.12.13.2
R1(config)#ip route 192.168.20.0 255.255.255.0 10.12.13.2 10
R1(config)#end
```

The `%SYS-5-CONFIG_I` message appears afterward, only noting that the configuration changed.

### Why this matters

Giving `10.12.13.2` an AD of `10` keeps it saved as a backup while letting the main link (`10.12.12.2`, AD `1`) carry all normal traffic.

## Prove that it's fixed

Inspect `192.168.20.0` in R1’s routing table, verify R1’s configured static routes, and ping PC2 (`192.168.20.100`) from PC1.

On R1:

```
show ip route 192.168.20.0
show running-config | include ip route
```

On PC1:

```
ping -c 4 192.168.20.100
```

### What you should see

From `show ip route 192.168.20.0`:

```text
Routing entry for 192.168.20.0/24
  Known via "static", distance 1, metric 0
  Routing Descriptor Blocks:
  * 10.12.12.2
      Route metric is 0, traffic share count is 1
```

Only `10.12.12.2` appears now. `10.12.13.2` is hidden from the active table while the main route is up.

From `show running-config | include ip route`:

```text
ip route 192.168.20.0 255.255.255.0 10.12.12.2
ip route 192.168.20.0 255.255.255.0 10.12.13.2 10
```

The backup route is still saved in the configuration with AD `10`.

From PC1:

```text
PING 192.168.20.100 (192.168.20.100): 56 data bytes
64 bytes from 192.168.20.100: seq=0 ttl=62 time=2.475 ms
64 bytes from 192.168.20.100: seq=1 ttl=62 time=2.678 ms
64 bytes from 192.168.20.100: seq=2 ttl=62 time=2.478 ms
64 bytes from 192.168.20.100: seq=3 ttl=62 time=2.504 ms

--- 192.168.20.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.475/2.533/2.678 ms
```

All four replies return with `0% packet loss` and `ttl=62`.

### Why this matters

Checking both `show ip route 192.168.20.0` and the running config proves R1 uses only the main link right now while keeping the backup route ready if `10.12.12.2` fails.
