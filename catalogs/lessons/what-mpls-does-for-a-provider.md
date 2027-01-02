# What MPLS does for a provider

Reading time: 3 minutes

When a service provider carries traffic for thousands of businesses, its backbone routers face two big challenges: scaling to millions of routes and keeping customer traffic completely separate. Multiprotocol Label Switching, or MPLS, solves both by steering packets using short numbers called labels, which are small tags placed in front of each IP packet.

Think of an MPLS network like an express parcel courier. When a customer drops off a package at a local branch, the intake clerk does not ask drivers to read the full handwritten street address inside. Instead, the clerk slaps a small color-coded routing sticker onto the outside of the box. Transfer sorters along the transit route only read that exterior sticker. When the package reaches the destination town, the local agent peels off the sticker and delivers the original package to the customer’s door.

In a provider network, routers divide into three roles:

- **Customer Edge (CE) router:** Located at the customer’s site. It sends and receives regular IP packets and knows nothing about labels.
- **Provider Edge (PE) router:** Sits at the provider’s boundary. Inbound from the customer (as the ingress router), the PE pushes MPLS labels onto the packet. Outbound toward the destination customer (as the egress router), the PE removes any label still present before delivering the IP packet to the receiving CE router.
- **Provider (P) router:** Sits inside the provider core. P routers never inspect customer IP addresses. They read the outer label, swap it for a new outgoing label, and forward the packet to the next router.

Labels are only meaningful locally between neighboring routers. Routers exchange these label assignments automatically using Label Distribution Protocol (LDP). In many networks, the last P router removes the outer label one hop early (penultimate hop popping—the second-to-last router removes the outer label), so the destination PE router does not need to strip that outer label itself.

```networks
title: A provider MPLS network connecting two customer offices
Customer Site 1 | 192.168.10.0/24 | Router CE1 .1 | PC1 .10
Site 1 Provider Link | 10.0.12.0/30 | Router CE1 .1 | Router PE1 .2
Provider Core Link 1 | 10.0.23.0/30 | Router PE1 .1 | Router P1 .2
Provider Core Link 2 | 10.0.34.0/30 | Router P1 .1 | Router PE2 .2
Site 2 Provider Link | 10.0.45.0/30 | Router PE2 .1 | Router CE2 .2
Customer Site 2 | 192.168.20.0/24 | Router CE2 .1 | SERVER .10
caption: PE1 adds labels, P1 forwards on the outer label, and PE2 delivers a plain IP packet.
```

An old myth suggests providers use MPLS simply because label switching is faster. Decades ago, matching fixed tags was simpler for early hardware, but modern router chips process IP packets at full wire speed (known as line rate). Providers use MPLS because labels separate (decouple) core forwarding from customer routing so the core stays simple and independent. Core P routers never need to learn customer routes or carry full internet routing tables.

MPLS also enables Layer 3 (IP-level) Virtual Private Networks (L3VPN). To carry customer traffic securely across the core, the inbound PE router pushes two labels: the outer label gets the packet across the provider core, and the inner label tells the far PE router which customer the packet belongs to. On each PE router, customers are isolated into their own Virtual Routing and Forwarding (VRF) tables. Just like two companies can ship packages to a “Suite 100” in different cities, separate customers can use the same private IP subnet (such as `10.0.0.0/24`) without colliding.

## Words to know

- **MPLS label:** a short number (a 20-bit tag) added in front of an IP packet to guide forwarding across the core.
- **Customer Edge (CE):** a router on customer premises sending standard IP packets.
- **Provider Edge (PE):** a border router that adds (inbound / ingress) or removes (outbound / egress) MPLS labels.
- **Provider (P) router:** a core router that swaps labels without reading IP headers.
- **VRF (Virtual Routing and Forwarding):** an isolated routing table giving each customer separate address space.
- **LDP (Label Distribution Protocol):** the protocol routers use to share label values with neighbors.

## Check yourself

### Why does a core provider router forward packets using labels instead of destination IP addresses?

- [ ] Labels allow packets to bypass firewall inspection
- [x] Labels let core routers forward traffic without needing to learn customer routes
- [ ] IP lookups are too slow for modern router hardware

Modern routers process IP packets at full wire speed (known as line rate). Labels allow core routers to forward traffic without loading customer routes or full internet tables into memory.

### What is the role of a Customer Edge router in an MPLS network?

- [ ] It swaps labels on packets passing through the provider core
- [ ] It negotiates label assignments using LDP
- [x] It forwards regular IP packets and does not participate in MPLS label switching

A Customer Edge router sits on customer premises and forwards normal IP packets. It does not inspect, assign, or swap MPLS labels.

### What happens when an inbound Provider Edge router receives a packet from a customer?

- [x] It checks the customer routing table and pushes MPLS labels onto the packet
- [ ] It removes the destination IP address from the packet header
- [ ] It drops the packet if another customer uses the same private subnet

The inbound Provider Edge router (the ingress router) matches the traffic to the customer’s private VRF table, adds (pushes) labels (two for an L3VPN), and forwards it into the core.

### How does MPLS Layer 3 VPN allow different customers to use the same private IP addresses?

- [ ] The provider translates every customer address into a unique public IPv6 address
- [x] The provider assigns each customer a separate Virtual Routing and Forwarding table
- [ ] Core routers rewrite packet payload addresses at each transit hop

Virtual Routing and Forwarding (VRF) isolates each customer into an independent routing table on the provider edge, preventing overlapping subnets from conflicting.
