# How multicast reaches many screens

Reading time: 3 minutes

Suppose five hundred employees watch the same live town hall video. With **unicast**, the server sends five hundred separate copies, flooding links with identical data. With **broadcast**, the server blasts every device on the subnet, disturbing non-viewers, and routers stop broadcasts at subnet borders. **Multicast** works like a live cable TV channel: the source sends one stream, and routers copy it only down branches where viewers have tuned in.

IPv4 reserves `224.0.0.0/4` (`224.0.0.0` to `239.255.255.255`) for multicast groups. The slash number fixes that many leading bits, so `/4` is a huge block and `/8` is a smaller one. Each address names a channel rather than a single host. The `239.0.0.0/8` block works like private IP space for internal company streams, such as `239.10.10.10`.

Multicast needs three pieces working together:

- **Viewer sign-up (IGMP):** hosts use the **Internet Group Management Protocol (IGMP)** to tell their local router which group they want. If a host joins the wrong group, the router never forwards the channel.
- **Router signaling (PIM):** routers do not forward multicast by default. Multicast routing must be enabled globally, and **Protocol Independent Multicast (PIM)** must run on every router interface along the path. If one transit link (a link the stream passes through) lacks PIM, the stream stops.
- **PIM Sparse Mode and the Rendezvous Point (RP):** in **PIM Sparse Mode**, routers forward a stream only when downstream neighbors explicitly request it. The **Rendezvous Point (RP)** acts like a central broadcast desk where sources register and receiver routers send joins. Every router must agree on the same RP address, or joins miss the source.

```networks
title: Multicast stream from source to viewers via an RP
Source LAN | Video Server 192.0.2.10 | Sends stream to 239.10.10.10
Core routers | PIM Sparse Mode enabled | RP at 198.51.100.1 connects source and viewers
Receiver LAN | Access Router | Viewers join 239.10.10.10 with IGMP
caption: One stream crosses the core, and routers duplicate packets only where viewer branches split.
```

At first, traffic flows from the source to the RP and down to receivers along a **shared tree** (`(*,G)`). Once a receiver’s router learns the source’s real IP address, it can switch to a **shortest-path tree** (`(S,G)`), pulling the stream directly from the source for a faster route.

Before forwarding any multicast packet, every router runs a **Reverse Path Forwarding (RPF) check**. It looks up the source (or RP) in its regular unicast routing table and verifies that the packet arrived on the exact interface leading back toward that sender. If the packet arrived on a different interface, the router drops it immediately to prevent multicast loops.

Finally, administrators can place a **multicast boundary** on edge interfaces to block private groups like `239.0.0.0/8` from leaking into other networks, just like a cable company keeping an internal building channel off the public line.

## Words to know

- **Multicast (`224.0.0.0/4`):** one-to-many delivery copying a stream only for interested receivers.
- **IGMP:** the protocol hosts use to join or leave a multicast group locally.
- **PIM Sparse Mode:** multicast routing that forwards traffic only when downstream routers ask.
- **Rendezvous Point (RP):** the shared meeting router connecting sources and receivers in PIM Sparse Mode.
- **Shared vs shortest-path tree:** initial delivery via the RP versus direct delivery from the source.
- **RPF check:** loop prevention verifying multicast arrived on the unicast interface toward the source.

## Check yourself

### Why does multicast save bandwidth compared with unicast when hundreds of users watch the same live video?

- [ ] Multicast compresses video files to a smaller size than unicast
- [x] The source sends one stream and routers duplicate packets only where paths split toward interested viewers
- [ ] Multicast bypasses switches and travels directly from server to monitor

Unicast sends a separate full copy for every viewer from the server outward. Multicast sends a single stream across shared links and copies it only when branches separate.

### What role does IGMP play in an IPv4 multicast network?

- [x] It lets hosts tell their local router which multicast group they want to receive
- [ ] It advertises unicast routes between core routers
- [ ] It encrypts video streams before they leave the source

IGMP operates between hosts and their local router so the router knows which multicast channels have active listeners on that subnet.

### In PIM Sparse Mode, why must routers in the network agree on the Rendezvous Point address?

- [ ] Because the RP assigns IPv4 addresses to every host using DHCP
- [ ] Because the RP replaces the unicast routing table on all switches
- [x] Because sources register with the RP and receiver routers send joins toward that same RP to meet

If receiver routers send PIM joins to a different IP address than the one sources register with, the shared tree never connects the source to the listeners.

### What happens when a multicast packet fails a router’s Reverse Path Forwarding check?

- [ ] The router floods the packet out every interface to find a better path
- [x] The router drops the packet to prevent multicast routing loops
- [ ] The router converts the packet into unicast and sends it to the RP

An RPF failure means the packet did not arrive on the interface the unicast routing table uses to reach the source. Dropping it stops loops before they can multiply.
