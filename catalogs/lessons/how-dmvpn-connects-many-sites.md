# How DMVPN connects many sites

Reading time: 3 minutes

Connecting multiple branch offices across the internet can quickly become complicated. If an organization connects every site using traditional point-to-point tunnels (one fixed virtual link per pair of sites), each router needs a dedicated tunnel to every other location. Connecting ten sites requires 45 tunnels, and one hundred sites requires nearly 5,000 tunnels. Every time a new branch opens, engineers must configure new tunnels on every existing router. A full mesh (every site linked directly to every other site) of fixed tunnels quickly becomes impossible to maintain.

Think of connecting offices like giving employees telephone access. If every desk required a dedicated wire running directly to every other colleague’s desk, an office building would quickly choke on cables. Instead, everyone plugs into a shared phone system and uses a central company directory to find each other.

Dynamic Multipoint VPN (DMVPN) brings that same shared system to enterprise routing. It relies on Generic Routing Encapsulation (GRE), which wraps a packet inside another packet so it can travel through a tunnel. Instead of configuring dozens of separate tunnel interfaces, each router uses a single multipoint GRE (mGRE) interface. Multipoint GRE acts like a single telephone line that can reach anyone, allowing one virtual interface to communicate with many remote destinations over a shared tunnel network. The headquarters router acts as the central hub, and remote branch routers act as spokes.

```networks
title: A central hub router connecting branch office spokes
Hub LAN | 10.0.0.0/24 | Hub Router .1 | Corporate Server .10
Branch A LAN | 192.168.10.0/24 | Spoke Router A .1 | PC1 .10
Branch B LAN | 192.168.20.0/24 | Spoke Router B .1 | PC2 .10
caption: Spokes register with the hub and can form direct tunnels across the public network.
```

To call someone, you need their number. The hub needs a fixed public address, like a published main office number, and each spoke is configured with it so it knows how to reach headquarters. Only the spokes’ public outside addresses can change or be unknown in advance. DMVPN uses Next Hop Resolution Protocol (NHRP) as its address directory. When a spoke router powers on, it contacts the hub and registers its current public address.

How traffic travels between branches differs across DMVPN phases. In Phase 1, spokes can only talk directly to the hub, so all traffic between branches must travel through headquarters like calls routed through a central switchboard operator. Phase 2 and Phase 3 allow spokes to ask the hub’s NHRP directory for another spoke’s public outside address and build a direct tunnel on demand.

In Phase 2 and Phase 3, the first packets between Branch A and Branch B can still travel through the hub while Branch A looks up Branch B’s address. Once Branch A knows that address, it builds a temporary spoke-to-spoke tunnel directly across the internet. Traffic then flows straight to Branch B without wasting bandwidth at headquarters, and the dynamic tunnel tears down automatically when traffic stops.

Finally, an ordinary phone call across public wires can be overheard. Multipoint GRE sends data across the internet in plain text. To protect company data from eavesdroppers, network engineers add IPsec (Internet Protocol Security). IPsec wraps the tunnels in strong encryption, ensuring that private business traffic stays confidential as it travels across the public internet.

## Words to know

- **Multipoint GRE (mGRE):** a tunnel interface that connects to multiple endpoints over a single shared virtual network.
- **Next Hop Resolution Protocol (NHRP):** an address directory protocol used by spokes to register with the hub and discover other spokes.
- **Hub:** the central router in a DMVPN network that maintains the NHRP directory and coordinates connections.
- **Spoke:** a branch router that registers its outside address with the hub.
- **Spoke-to-spoke tunnel:** a dynamic, temporary tunnel built directly between two branch routers on demand.
- **IPsec:** a security framework added to DMVPN to encrypt tunnel packets across public networks.

## Check yourself

### Why does a full mesh of traditional point-to-point tunnels fail to scale for many sites?

- [ ] Point-to-point tunnels cannot carry dynamic routing protocols
- [x] Every added site requires configuring a new tunnel on every existing router
- [ ] Routers can only support one virtual tunnel interface in total

In a full mesh of point-to-point tunnels, every router needs a separate tunnel to every other router. Adding a single new site requires updating every existing router, creating an unmanageable number of tunnels as the network grows.

### What is the role of Next Hop Resolution Protocol (NHRP) in a DMVPN network?

- [x] It acts as an address directory where spokes register their public addresses and discover other spokes
- [ ] It encrypts packet payloads before they enter the public internet
- [ ] It prevents dynamic routing protocols from forming neighbor relationships

NHRP functions like a central directory. Spokes register their public outside addresses with the hub, allowing other spokes to look up where to reach them.

### How do later DMVPN phases improve on Phase 1 for traffic between two branch offices?

- [ ] They eliminate the need for a central hub router entirely
- [ ] They force all branch traffic to pass through the hub to reduce branch memory usage
- [x] They allow spokes to build direct on-demand tunnels to each other instead of relaying all traffic through the hub

In Phase 1, all traffic between branches must travel through the hub router. Later phases allow spokes to resolve each other’s addresses and build dynamic direct tunnels to each other when needed.

### Why is IPsec typically added to a DMVPN deployment?

- [ ] DMVPN cannot forward packets across the internet without IPsec
- [x] Multipoint GRE does not encrypt data on its own, so IPsec provides encryption and privacy
- [ ] IPsec replaces the need for NHRP address resolution

Multipoint GRE creates the tunnel framework but transmits packets in plain text. IPsec is added to encrypt the payload and keep data secure over public networks.
