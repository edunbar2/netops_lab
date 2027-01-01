# What a GRE tunnel does

Reading time: 3 minutes

Suppose two branch offices exchange internal folders through a public courier. The courier does not know your room numbers, so you slip each private folder inside a standard courier envelope addressed to the other office’s street door. **Generic Routing Encapsulation (GRE)** does the same for network traffic: it wraps one packet inside another to cross an intermediate network like a direct link.

That setup creates two layers:

- **Underlay:** the physical or transit IP network delivering the outer envelope between routers.
- **Overlay:** the virtual tunnel interface riding on top, carrying internal traffic between sites.

Every GRE tunnel needs two underlay settings on each router: a **tunnel source** (the local interface or IP sending outer packets) and a **tunnel destination** (the remote router’s reachable underlay IP). Like return and destination addresses on an envelope, one router’s source matches the other’s destination, and the underlay must route to that remote IP. If either address is wrong or unreachable, outer packets never arrive.

```networks
title: GRE overlay riding across an IP underlay
Branch A LAN 10.1.0.0/24 | Router A Tunnel0 10.255.1.1/30 | Underlay IP 198.51.100.1
Transit WAN | Forwards on the outer IP header only | Does not see inner 10.x routes
Branch B LAN 10.2.0.0/24 | Router B Tunnel0 10.255.1.2/30 | Underlay IP 203.0.113.1
caption: The underlay delivers outer GRE packets while the overlay carries private routes and multicast.
```

Why bother wrapping packets instead of routing them normally? Public and provider networks will not carry private subnets (RFC 1918, such as `10.x.x.x`), non-IP protocols, or multicast routing updates like OSPF and EIGRP hellos. Because GRE wraps the entire original packet inside an outer IP header (marked as **IP protocol 47**), the transit routers only inspect the outer envelope and never care what sits inside.

Two practical catches come with GRE:

- **Overhead and security:** standard GRE adds **24 bytes** to every packet (a 20-byte outer IPv4 header plus a 4-byte GRE header), leaving **1476 bytes** of usable maximum packet size (MTU) on a normal 1500-byte Ethernet link. Larger packets must either fragment or drop if they forbid fragmentation (Don’t Fragment set). Also, GRE provides **no encryption**, so teams often pair it with IPsec across public links.
- **Recursive routing:** imagine running OSPF inside the tunnel and accidentally advertising the remote router’s underlay address (`203.0.113.1`) across the tunnel itself. The local router now sees a “better” route to the courier destination *through* the tunnel. Trying to mail an envelope by stuffing it back inside itself breaks forwarding, so the tunnel collapses. Once it drops, the bad route vanishes, the tunnel recovers, OSPF re-advertises the underlay IP, and the tunnel flaps endlessly. Keeping underlay addresses out of the overlay routing protocol stops that loop.

## Words to know

- **GRE (IP protocol 47):** tunneling that wraps original packets inside a GRE and outer IP header.
- **Underlay and overlay:** the transit IP network carrying outer packets versus the virtual tunnel inside.
- **Tunnel source and destination:** the local and remote underlay addresses on the outer IP header.
- **GRE overhead:** 24 extra bytes (20-byte IPv4 header plus 4-byte GRE header) reducing usable MTU.
- **Recursive routing:** a loop where a router learns the tunnel destination through the tunnel itself, causing flapping.

## Check yourself

### Why do engineers run a GRE tunnel across a transit network to connect two offices?

- [ ] GRE automatically doubles the physical bandwidth of the WAN link
- [x] GRE wraps private subnets and multicast routing protocols inside outer IP packets the transit network can route
- [ ] GRE encrypts all payloads with AES by default without needing IPsec

GRE encapsulates internal packets, including multicast traffic like OSPF or EIGRP hellos, inside standard outer IP packets so intermediate routers can forward them without knowing the inner routes.

### When a router wraps a packet in GRE, which addresses appear in the outer IP header?

- [x] The configured tunnel source as sender and the configured tunnel destination as receiver
- [ ] The private LAN addresses of the two office PCs communicating inside the tunnel
- [ ] The Layer 2 MAC addresses of the branch switches connected to the routers

GRE builds an outer IP envelope using the tunnel source and destination underlay addresses so transit routers can deliver the packet without knowing the inner routes.

### Which part of a GRE-encapsulated packet do transit routers in the underlay inspect to forward it between branches?

- [ ] The inner private IP header carrying the branch LAN subnet
- [ ] The GRE payload carrying OSPF or EIGRP multicast hellos
- [x] Only the outer IP header, which carries the packet as IP protocol 47

Because GRE wraps the original packet inside a new outer IP header, intermediate underlay routers forward it strictly by the outer header and never need routes for the inner subnets.

### Which statement is true about plain GRE tunneling over IPv4?

- [ ] It adds 24 bytes of header overhead and encrypts the payload automatically
- [x] It adds 24 bytes of header overhead and provides no encryption on its own
- [ ] It adds zero bytes of overhead because it replaces the original IP header

Standard IPv4 GRE keeps the original packet intact and prepends a 20-byte outer IPv4 header plus a 4-byte GRE header, without encrypting the contents.
