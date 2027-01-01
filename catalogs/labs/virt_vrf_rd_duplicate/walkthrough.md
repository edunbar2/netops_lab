# “Server PCs can’t get to the shared services”

## See the problem for yourself

Test whether `SERVER_PC` can ping `SHARED_PC` (`10.30.30.101`). A ping with no replies takes about 13 seconds. Then check the VRFs on `VRF_RTR`.

On SERVER_PC:

```
ping -c 4 10.30.30.101
```

On VRF_RTR:

```
show ip vrf
```

### How it works

(What VRFs, Route Distinguishers, and Route Targets do is explained in the lesson *Sharing routes between VRFs*.)

- `show ip vrf` lists every VRF configured with the classic `ip vrf` syntax, showing three columns: `Name`, `Default RD` (its Route Distinguisher), and `Interfaces` assigned to it.

### What you should see

From `SERVER_PC`:

```text
PING 10.30.30.101 (10.30.30.101): 56 data bytes

--- 10.30.30.101 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

From `VRF_RTR`:

```text
  Name                             Default RD            Interfaces
  SERVERS                          <not set>             Et0/1
  SHARED                           65000:30              Et0/2
  USERS                            65000:10              Et0/0
```

`SERVER_PC` gets `100% packet loss`. On `VRF_RTR`, `USERS` has RD `65000:10` and `SHARED` has RD `65000:30`, while `SERVERS` shows `<not set>`.

### Why this matters

BGP needs every VRF to have its own unique Route Distinguisher before it can tag and leak routes for that VRF.

## Find the RD of SERVERS

Inspect all `ip vrf` sections in `VRF_RTR`’s running configuration to compare `SERVERS` with `SHARED` and `USERS`.

On VRF_RTR:

```
show running-config | section ip vrf
```

### What you should see

```text
ip vrf SERVERS
 route-target export 65000:20
 route-target import 65000:20
 route-target import 65000:30
ip vrf SHARED
 rd 65000:30
 route-target export 65000:30
 route-target import 65000:30
 route-target import 65000:10
 route-target import 65000:20
ip vrf USERS
 rd 65000:10
 route-target export 65000:10
 route-target import 65000:10
 route-target import 65000:30
 ip vrf forwarding USERS
 ip vrf forwarding SERVERS
 ip vrf forwarding SHARED
```

(`| section` is explained in “The new branch can’t reach head office”.) The three indented `ip vrf forwarding` lines at the bottom live under the router’s interfaces and show that all three interfaces are attached to their VRFs.

`USERS` has `rd 65000:10` matching its export/import target `65000:10`, and `SHARED` has `rd 65000:30` matching `65000:30`. `SERVERS` already exports and imports `65000:20` (and `SHARED` already imports `65000:20`), but `SERVERS` is missing its `rd` line—which should be `65000:20`, unique from the other two VRFs.

### Why this matters

The route targets for two-way leaking between `SERVERS` and `SHARED` are already in place, so the missing pieces are `SERVERS`’s RD and putting its connected subnet into BGP.

## Give SERVERS its own RD and redistribute its routes in BGP

Set `rd 65000:20` under `ip vrf SERVERS`, then enter `address-family ipv4 vrf SERVERS` under `router bgp 65000` and redistribute connected routes. After `end`, wait about 60 seconds for BGP to leak the routes.

On VRF_RTR:

```
configure terminal
ip vrf SERVERS
rd 65000:20
exit
router bgp 65000
address-family ipv4 vrf SERVERS
redistribute connected
exit-address-family
end
<!-- wait 60 -->
```

### How it works

- `ip vrf SERVERS` opens the classic VRF configuration block, and `rd 65000:20` assigns it a unique Route Distinguisher.
- Under `router bgp 65000`, `address-family ipv4 vrf SERVERS` creates BGP’s routing section for that VRF.
- `redistribute connected` puts `SERVERS`’s connected subnet into BGP so its export route target (`65000:20`) can carry it to `SHARED`.
- `exit-address-family` leaves the address-family sub-mode cleanly.

### What you should see

The prompt returns to `VRF_RTR#`. The `%SYS-5-CONFIG_I` message may appear afterward to note that the configuration changed.

### Why this matters

Both the RD and the BGP VRF address family are required: the RD makes `SERVERS`’s prefixes unique in BGP, and `redistribute connected` actually hands those prefixes to BGP so `SHARED` can import them.

## Prove that it's fixed

Verify `show ip vrf` and the `ip vrf` running configuration on `VRF_RTR`, then repeat the ping from `SERVER_PC` to `SHARED_PC`.

On VRF_RTR:

```
show ip vrf
show running-config | section ip vrf
```

On SERVER_PC:

```
ping -c 4 10.30.30.101
```

### What you should see

From `show ip vrf`:

```text
  Name                             Default RD            Interfaces
  SERVERS                          65000:20              Et0/1
  SHARED                           65000:30              Et0/2
  USERS                            65000:10              Et0/0
```

From `show running-config | section ip vrf`:

```text
ip vrf SERVERS
 rd 65000:20
 route-target export 65000:20
 route-target import 65000:20
 route-target import 65000:30
ip vrf SHARED
 rd 65000:30
 route-target export 65000:30
 route-target import 65000:30
 route-target import 65000:10
 route-target import 65000:20
ip vrf USERS
 rd 65000:10
 route-target export 65000:10
 route-target import 65000:10
 route-target import 65000:30
 ip vrf forwarding USERS
 ip vrf forwarding SERVERS
 ip vrf forwarding SHARED
```

From `SERVER_PC`:

```text
PING 10.30.30.101 (10.30.30.101): 56 data bytes
64 bytes from 10.30.30.101: seq=0 ttl=63 time=1.761 ms
64 bytes from 10.30.30.101: seq=1 ttl=63 time=1.784 ms
64 bytes from 10.30.30.101: seq=2 ttl=63 time=1.484 ms
64 bytes from 10.30.30.101: seq=3 ttl=63 time=1.750 ms

--- 10.30.30.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.484/1.694/1.784 ms
```

Every VRF now has a unique RD (`SERVERS` shows `65000:20`), and all four pings succeed (`0% packet loss`; reply times will vary).

### Why this matters

Seeing `65000:20` on `SERVERS` and a passing end-to-end ping proves routes are now flowing both ways between `SERVERS` and `SHARED`.
