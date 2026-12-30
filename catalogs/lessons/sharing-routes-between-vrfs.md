# Sharing routes between VRFs

Reading time: 3 minutes

A **VRF (Virtual Routing and Forwarding)** splits one physical router into separate, isolated routing tables, letting different departments or customers share hardware without seeing each other’s traffic. Yet full isolation is rarely the end of the story. Two isolated teams often still need access to a common DNS server, authentication service, or management subnet sitting in a third VRF. Selectively sharing prefixes across VRF boundaries is called **route leaking**.

Picture a multi-tenant office building where every company keeps its own locked filing cabinet (its VRF routing table). Even if Tenant A and Tenant B both number their internal rooms `10.10.1.0/24`, their cabinets never collide. Now suppose the building opens a common mailroom VRF that both tenants need to reach. To move select routes between cabinets without mixing up identical room numbers, the building uses **MP-BGP (Multiprotocol BGP)** with the **VPNv4** address family, guided by two very different tags: a **Route Distinguisher (RD)** and a **Route Target (RT)**.

People often confuse RDs and RTs because both look like `ASN:number` (such as `64496:10`), yet they do completely different jobs:

- **Route Distinguisher (RD) creates uniqueness:** an RD is a 64-bit tag prepended to a 32-bit IPv4 prefix inside MP-BGP to form a unique 96-bit **VPNv4 prefix**. Because Tenant A’s route becomes `64496:10:10.10.1.0/24` and Tenant B’s becomes `64496:20:10.10.1.0/24`, BGP keeps both safely apart. Every VRF on a router needs its own distinct RD; trying to reuse the same RD across two VRFs causes collisions or prevents the second VRF from operating in BGP.
- **Route Target (RT) controls sharing policy:** an RT is a BGP **extended community** attached to a route to decide **which VRFs receive it**. When a VRF exports routes into MP-BGP, it stamps them with its `route-target export` value. Any VRF configured with a matching `route-target import` value pulls those routes into its own routing table.

```networks
title: Selective VRF route leaking with RD and RT in MP-BGP
VRF TENANT-A | RD 64496:10 | Exports 64496:10, Imports 64496:30 (Common)
VRF COMMON | RD 64496:30 | Exports 64496:30, Imports 64496:10 and 64496:20
VRF TENANT-B | RD 64496:20 | Exports 64496:20, Imports 64496:30 (Common)
caption: Both tenants reach COMMON in both directions, while TENANT-A and TENANT-B stay isolated.
```

Remember that real communication needs a **two-way** path. If `TENANT-A` imports `COMMON`’s route target, `TENANT-A` learns how to send requests to the shared server, but replies fail unless `COMMON` also imports `TENANT-A`’s route target. When you want to leak only one specific subnet from a VRF while keeping its other subnets private, an **export map** or **import map** (using a route map and prefix list) tags or accepts only the approved prefixes.

## Words to know

- **VRF (Virtual Routing and Forwarding):** a virtual routing table instance on a router that isolates one tenant or segment from another.
- **MP-BGP (VPNv4):** Multiprotocol BGP extended to carry VRF prefixes alongside Route Distinguishers and Route Targets.
- **Route Distinguisher (RD):** a 64-bit tag prepended to an IPv4 prefix so overlapping addresses across VRFs remain unique inside BGP.
- **Route Target (RT):** a BGP extended community (`export` / `import`) that controls which VRFs receive which routes.
- **Route leaking:** selectively sharing routes between otherwise isolated VRFs, such as giving tenants access to a shared-services VRF.

## Check yourself

### What is the sole purpose of a Route Distinguisher (RD) in MP-BGP VPNv4?

- [ ] To decide which VRFs are allowed to import a shared service route
- [x] To prepend a unique 64-bit value to IPv4 prefixes so overlapping addresses from different VRFs stay distinct in BGP
- [ ] To encrypt packets traveling between two VRFs on the same router

An RD makes overlapping IPv4 prefixes unique by forming a 96-bit VPNv4 prefix. It does not control import or export policy; that is the Route Target’s job.

### Why must each VRF on a router have its own unique Route Distinguisher?

- [x] Reusing an RD across VRFs causes prefix collisions or stops the router from assigning the RD so BGP cannot handle that VRF cleanly
- [ ] Routers allow only one VRF to use MP-BGP unless all VRFs share the same RD
- [ ] The RD sets the OSPF area ID for every interface in the VRF

Every VRF on a router needs its own distinct RD so VPNv4 prefixes remain unambiguous and BGP can maintain separate VRF address families.

### VRF FINANCE imports RT 64496:30 from VRF COMMON, and VRF COMMON exports RT 64496:30, yet pings from FINANCE to COMMON still fail. What is a common missing piece?

- [ ] FINANCE and COMMON must be configured with the exact same Route Distinguisher
- [ ] Route Targets only work between routers in different autonomous systems
- [x] VRF COMMON is not importing FINANCE’s exported Route Target, so COMMON has no return route for reply packets

Traffic requires reachability in both directions. Importing COMMON into FINANCE gives FINANCE the forward path, while COMMON must import FINANCE (or the leaked subnet’s RT) to send replies back.

### How can you leak only one specific subnet from VRF SALES into VRF HR while keeping SALES’s other subnets private?

- [ ] Remove the Route Distinguisher from the private subnets
- [x] Use an export map or import map with a prefix list so only the approved prefix receives or matches the shared Route Target
- [ ] Disable MP-BGP and rely on default OSPF flooding across VRFs

An export map or import map pairs route targets with a route map and prefix list, letting you leak chosen prefixes while keeping other subnets isolated.
