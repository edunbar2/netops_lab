# How routers pick a route

Reading time: 3 minutes

When a computer on a local network (LAN) sends traffic outside its neighborhood, it hands the packet to its default gateway. But once that packet arrives at the router, how does the router pick which way it goes?

Think of a router like a driver at a busy junction. To pick the right turn, the driver looks up at the road signs posted at the intersection. A router does the same thing with its routing table: a list of destination networks and where to send traffic for each one.

A router automatically knows the roads connected right to its own interfaces. These are its directly connected networks. For networks farther away, someone must provide directions. An engineer can type those in by hand as static routes, or routers can share directions with each other using a protocol such as OSPF.

```networks
title: Two routers connecting two separate networks
Branch LAN | 192.168.50.0/24 | Gateway R1 .1 | PC1 .10
Router Link | 10.50.50.0/30 | Router R1 .1 | Router R2 .2
Main Office LAN | 192.168.60.0/24 | Gateway R2 .1 | SERVER .10
caption: Routers forward traffic across the link between them.
```

A road sign at an intersection doesn’t guide a car to a distant driveway in one leap; it points to the next junction along the way. Routers do the same using a next hop: the neighbor router’s address, which must be on a link this router can reach directly. Above, `R1` and `R2` share the link `10.50.50.0/30`, a very small network with room for just the two routers. To reach `SERVER` in `192.168.60.0/24`, `R1` forwards traffic to next hop `10.50.50.2` on `R2`.

When more than one sign matches a destination, you follow the more specific one—turning toward a specific street rather than just following a sign for the whole county. A router does the same. The number after the slash is called the prefix length, so “longest prefix” means the biggest slash number. When several routes match an address, that most specific route wins.

If no sign names the destination network, the router turns to its default route, written as `0.0.0.0/0`. It acts like a catch-all sign pointing toward “all other directions.” The router uses the default route only when no other route in the table matches the destination.

When two routes are learned for the exact same network, the router prefers the one with the lower administrative distance. That number measures how much the router trusts where the route came from. A route typed by hand is normally trusted more than one learned with OSPF. To make a typed route a backup, an engineer gives it a higher distance than the main route, so it is used only when the main route disappears.

Finally, arriving is only half the trip: traffic needs a way there and a way back. If `R1` knows how to reach the main office, but `R2` has no route back to `192.168.50.0/24`, the packets arrive at `SERVER` but the replies get dropped on the way home.

## Words to know

- **Routing table:** the list of destination networks a router knows and where to send traffic for each.
- **Next hop:** the neighbor router’s address on a directly connected link.
- **Default route:** the catch-all route, `0.0.0.0/0`, used when no specific route matches.
- **Administrative distance:** how much a router trusts where a route came from, where lower numbers win.

## Check yourself

### A router has two matching routes for a destination: a /24 route and a /26 route. Which route does it choose?

- [ ] The /24 route, because it covers a larger network
- [x] The /26 route, because it is more specific
- [ ] Whichever route was learned first

When several routes match, the router always picks the most specific one, meaning the route with the longer prefix or larger slash number.

### Router R1 needs to forward traffic to 192.168.60.0/24 through neighbor router R2 across the 10.50.50.0/30 link. What must the next hop be?

- [ ] 192.168.60.1, the destination gateway
- [x] 10.50.50.2, the neighbor router’s address on the shared link
- [ ] 0.0.0.0, the default route

The next hop must be an address on a network the router is directly connected to, so R1 points to R2’s address on their shared link.

### What is the purpose of the default route, 0.0.0.0/0?

- [x] It catches traffic when no more specific route matches
- [ ] It replaces the need for directly connected routes
- [ ] It blocks unwanted packets from leaving the router

The default route is the catch-all path for any destination not listed anywhere else in the routing table.

### A PC in 192.168.50.0/24 can send packets to a server in 192.168.60.0/24, but receives no replies. What routing issue could cause this?

- [ ] The PC’s router has too many static routes
- [x] The server’s router lacks a route back to 192.168.50.0/24
- [ ] Traffic on the internet only travels in one direction

Traffic needs a way there and a way back. Even if packets reach the server, the reply cannot return unless the server’s router knows how to reach the sender’s network.
