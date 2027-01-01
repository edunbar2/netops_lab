# What a VRF does

Reading time: 3 minutes

Imagine two departments, Finance and Guest, moving into one office building. Buying a second building just to separate their files wastes money, so the manager gives each group its own locked filing cabinet under one roof. A **Virtual Routing and Forwarding (VRF)** instance does the exact same thing at Layer 3 inside one router.

Normally, a router keeps one **global routing table** shared by every interface. When you create VRFs (often called **VRF-Lite** without MPLS (a provider backbone technology)), the router builds separate, independent routing tables. Each interface belongs to only one table: either the global table or a specific VRF. Assigning an interface to a VRF moves it into that VRF’s cabinet and out of the global table. On Cisco routers, that command also removes the interface’s IP address, so you enter the address again afterwards.

Because each VRF keeps its own routing table, two VRFs can use **overlapping IP addresses** on the very same physical router without colliding. Finance can use `10.10.0.0/24` on one interface while Guest uses `10.10.0.0/24` on another. A router with a single global table would reject that overlap immediately, because it would not know where to send packets for `10.10.0.5`. With VRFs, each lookup stays inside the arriving interface’s own table.

```networks
title: One physical router hosting separate VRF tables
Global table | Management uplink 192.0.2.1/24 | Shared DNS 192.0.2.53
VRF Finance | Gi0/1 10.10.0.1/24 | Isolated routing table for Finance
VRF Guest | Gi0/2 10.10.0.1/24 | Isolated routing table for Guest
caption: Interfaces in different VRFs never share routes by default, even when IP subnets overlap.
```

That isolation changes how you operate and troubleshoot the router. Every routing and testing tool must be **VRF-aware**:

- **Interface assignment:** plugging a subnet into the wrong VRF puts its hosts in the wrong cabinet, cutting them off from the destinations they expect to reach.
- **Routing protocols and static routes:** a static route or OSPF process configured globally never populates a VRF; routes must be created inside that VRF’s context.
- **VRF-aware tools:** running a plain `ping 10.10.0.5` checks the global routing table and fails if that host lives in VRF Finance. You must tell the router which VRF to use for `ping`, `traceroute`, and route lookups.

Complete isolation is the default, yet real networks often need one controlled exception. Suppose both Finance and Guest need to reach a shared server (such as a DNS resolver at `192.0.2.53` in the global table or another VRF) without talking to each other. Engineers handle that with **route leaking**: selectively copying specific routes between two routing tables, plus a matching return path, so only that approved service crosses the wall while every other subnet stays locked apart.

## Words to know

- **VRF:** a virtual routing instance giving assigned interfaces their own isolated Layer 3 routing table.
- **Global routing table:** the default routing table used by interfaces not assigned to a VRF.
- **VRF-Lite:** running multiple VRFs on an enterprise router without an MPLS (provider label-switching) core.
- **Overlapping IP space:** identical subnets used safely in different VRFs on the same router.
- **VRF-aware command:** a routing or test command (like `ping`) aimed at a specific VRF table.
- **Route leaking:** selectively sharing specific routes between VRFs, or with the global table, for controlled access.

## Check yourself

### Why can two interfaces on the same router both use 10.10.0.0/24 when placed in different VRFs?

- [ ] VRFs automatically translate one subnet into IPv6 behind the scenes
- [x] Each VRF keeps its own independent routing table, so lookups stay separate and do not collide
- [ ] Routers ignore IP address conflicts whenever interfaces are on different VLANs

Because each VRF maintains a separate routing and forwarding table, the router looks up packets only in the table tied to the interface where they arrived.

### What happens when you assign an existing router interface to a VRF?

- [x] That interface and its connected subnet belong to the VRF table rather than the global routing table
- [ ] The interface stays in the global routing table and mirrors its traffic into the VRF
- [ ] Every interface on the router automatically joins the same VRF

An interface belongs to only one routing table at a time. Moving it into a VRF isolates its routing from the global table.

### A host at 10.10.0.20 lives inside VRF Finance, and you run a plain ping 10.10.0.20 on the router without specifying a VRF. Why does it fail?

- [ ] VRFs block ICMP echo requests by default
- [ ] The router always drops pings sent from its own CLI
- [x] A plain ping searches the global routing table instead of VRF Finance

Troubleshooting commands default to the global routing table. To reach a host inside a VRF, you must specify that VRF in the ping command.

### Why would a network engineer configure route leaking?

- [ ] To merge every VRF permanently back into the global routing table
- [x] To allow controlled access to specific shared services across VRFs while keeping all other routes isolated
- [ ] To fix an interface that was accidentally shut down

Route leaking selectively shares only the needed routes (and return routes) between routing tables so isolated users can reach a shared resource without opening full access between VRFs.
