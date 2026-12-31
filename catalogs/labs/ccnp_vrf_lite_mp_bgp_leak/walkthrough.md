# CCNP Guided Build: VRF-Lite and MP-BGP Route Leak

## Record the starting table

All four branch networks are currently in the global routing table. Save the output, and write down the IP addresses and subnet masks of `Ethernet0/1`, `Loopback10`, `Loopback11`, and `Loopback12` because moving them into VRFs removes their addresses. (`Ethernet0/0` and `Loopback0` stay in the global table.)

On R4_BRANCH:

```
show ip route connected
show ip interface brief
```

### What you should see

You have the four interface addresses written down (`10.140.200.1`, `10.140.201.1`, `10.140.202.1`, and `10.140.203.1`, all `/24`).

## Create the VRFs

Define `RED` (RD `65010:10`, export and import RT `65010:10`) and `BLUE` (RD `65010:20`, export and import RT `65010:20`), each with an IPv4 address family. Then check with `show vrf`.

On R4_BRANCH:

```
show vrf
```

### How it works

`vrf definition` with `address-family ipv4` is the newer multi-protocol form that supports both IPv4 and IPv6; it pairs with `vrf forwarding` on interfaces instead of the older `ip vrf forwarding`. (Route distinguishers and route targets are covered in “Sharing routes between VRFs”.)

### Commands to enter

Each VRF is a separate routing table. The route targets decide later what one table may take from another.

On R4_BRANCH:

```
configure terminal
vrf definition RED
rd 65010:10
address-family ipv4
route-target export 65010:10
route-target import 65010:10
exit-address-family
vrf definition BLUE
rd 65010:20
address-family ipv4
route-target export 65010:20
route-target import 65010:20
exit-address-family
end
```

### What you should see

Both VRFs are listed with the right RD.

## Move the interfaces

Assign each interface to its VRF: `Ethernet0/1` (`10.140.200.1/24`) and `Loopback10` (`10.140.201.1/24`) go into `RED`; `Loopback11` (`10.140.202.1/24`) and `Loopback12` (`10.140.203.1/24`) go into `BLUE`. IOS disables IPv4 and removes the IP address when you enter `vrf forwarding` (printing a notice), so re-enter each address right after. Then check with the three `show` commands below.

On R4_BRANCH:

```
show vrf
show ip route vrf RED
show ip route vrf BLUE
```

### Commands to enter

The address has to be entered again after each move.

On R4_BRANCH:

```
configure terminal
interface Ethernet0/1
vrf forwarding RED
ip address 10.140.200.1 255.255.255.0
interface Loopback10
vrf forwarding RED
ip address 10.140.201.1 255.255.255.0
interface Loopback11
vrf forwarding BLUE
ip address 10.140.202.1 255.255.255.0
interface Loopback12
vrf forwarding BLUE
ip address 10.140.203.1 255.255.255.0
end
```

### What you should see

`show vrf` lists `Ethernet0/1` and `Loopback10` under `RED`, and `Loopback11` and `Loopback12` under `BLUE`. Each VRF routing table shows its two connected networks and nothing from the other VRF or global table.

### Why this matters

`RED` and `BLUE` are now completely isolated: each table holds only its own interfaces.

## Enable MP-BGP

Start BGP AS `65010` with router ID `10.140.4.4` (matching `Loopback0`) and redistribute connected routes under the IPv4 address family of each VRF. No neighbors are needed, because the leak happens inside this router. BGP can take up to a minute to show the change, so repeat the check if you don’t see all four prefixes yet.

On R4_BRANCH:

```
show bgp vpnv4 unicast all
```

### How it works

`bgp router-id 10.140.4.4` sets a predictable router ID matching `Loopback0`, and `bgp log-neighbor-changes` logs neighbor state changes if peers are added later. Redistributing connected routes under each VRF’s address family puts them into the BGP VPNv4 table tagged with that VRF’s RD and export route target.

### Commands to enter

BGP is what can copy routes from one VRF to another.

On R4_BRANCH:

```
configure terminal
router bgp 65010
bgp router-id 10.140.4.4
bgp log-neighbor-changes
address-family ipv4 vrf RED
redistribute connected
exit-address-family
address-family ipv4 vrf BLUE
redistribute connected
exit-address-family
end
<!-- wait 60 -->
```

### What you should see

The VPNv4 table lists all four prefixes under two RDs (`65010:10` for `RED` and `65010:20` for `BLUE`).

## Mark the approved prefixes

You want to share only `10.140.200.0/24` from `RED` and `10.140.202.0/24` from `BLUE`, keeping `10.140.201.0/24` and `10.140.203.0/24` private. For each VRF, write a prefix list matching its one approved prefix and a route map that adds an extra leak route target (`65010:98` for `RED`, `65010:99` for `BLUE`). End the route map with an empty `permit 20`, and attach it as the VRF’s `export map`. BGP can take up to a minute to show the change, so repeat the check if you don’t see it yet.

On R4_BRANCH:

```
show bgp vpnv4 unicast vrf RED 10.140.200.0
show bgp vpnv4 unicast vrf BLUE 10.140.202.0
```

### How it works

- We use new route targets (`65010:98` and `65010:99`) instead of importing `65010:10` and `65010:20` because those normal tags mark *every* route in each VRF, including the private subnets (`10.140.201.0/24` and `10.140.203.0/24`).
- `additive` adds the leak route target alongside the VRF’s own route target instead of replacing it.
- The empty `permit 20` statement keeps the private prefixes exporting with their normal route target; without it, the route map’s implicit deny would block them.

### Commands to enter

Only the approved prefix gets the extra tag. The empty permit lets the other routes keep their normal tag.

On R4_BRANCH:

```
configure terminal
ip prefix-list RED-SHARED seq 5 permit 10.140.200.0/24
route-map RED-EXPORT permit 10
match ip address prefix-list RED-SHARED
set extcommunity rt 65010:98 additive
route-map RED-EXPORT permit 20
vrf definition RED
address-family ipv4
export map RED-EXPORT
exit-address-family
exit
ip prefix-list BLUE-SHARED seq 5 permit 10.140.202.0/24
route-map BLUE-EXPORT permit 10
match ip address prefix-list BLUE-SHARED
set extcommunity rt 65010:99 additive
route-map BLUE-EXPORT permit 20
vrf definition BLUE
address-family ipv4
export map BLUE-EXPORT
exit-address-family
exit
end
<!-- wait 60 -->
```

### What you should see

`10.140.200.0/24` carries both `65010:10` and `65010:98`, and `10.140.202.0/24` carries both `65010:20` and `65010:99`. The private prefixes keep only their own route target.

## Import the leak

In `RED`, import `65010:99` (the extra tag on `BLUE`’s shared subnet). In `BLUE`, import `65010:98` (the extra tag on `RED`’s shared subnet). BGP can take up to a minute to show the change, so repeat the check if you don’t see it yet.

On R4_BRANCH:

```
show ip route vrf RED
show ip route vrf BLUE
```

### Commands to enter

Each VRF now takes the routes with the other one’s extra tag, and nothing more.

On R4_BRANCH:

```
configure terminal
vrf definition RED
address-family ipv4
route-target import 65010:99
exit-address-family
vrf definition BLUE
address-family ipv4
route-target import 65010:98
exit-address-family
end
<!-- wait 60 -->
```

### What you should see

Each VRF gains exactly one BGP (`B`) route: `RED` learns `10.140.202.0/24` from `BLUE`, and `BLUE` learns `10.140.200.0/24` from `RED`. Neither private subnet crosses over.

## Check the isolation

Look for the private prefixes in the other VRF, then try the approved path from RED. `source Ethernet0/1` uses `10.140.200.1`, which is the prefix leaked into BLUE; if you pinged from `Loopback10` (`10.140.201.1`), BLUE would have no route back.

On R4_BRANCH:

```
show ip route vrf RED 10.140.203.0
show ip route vrf BLUE 10.140.201.0
ping vrf RED 10.140.202.1 source Ethernet0/1
```

### What you should see

Neither private prefix is in the other VRF’s table, and the ping from `Ethernet0/1` to `10.140.202.1` succeeds.

### Why this matters

You verified both goals of selective route leaking: the approved prefixes reach each other in both directions, while private subnets stay isolated.
