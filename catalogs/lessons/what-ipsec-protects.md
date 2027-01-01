# What IPsec protects

Reading time: 3 minutes

Sending company traffic across the public internet without protection is like mailing cash on a postcard: anyone along the road can read it, change it, or forge a copy. **IPsec** turns that open road into an armored cash truck. Before a single bag leaves the dock, the two offices check each other’s IDs and agree on a lock combination. Then every parcel rides inside a sealed, tamper-evident, numbered box.

IPsec delivers four security guarantees:

- **Confidentiality:** encryption scrambles the payload so eavesdroppers see only unreadable bytes.
- **Integrity:** cryptographic hashing lets the receiver prove nobody altered a single bit in transit.
- **Authentication:** peers verify each other’s identity (using pre-shared keys—a shared secret passphrase—or digital certificates) so an imposter cannot join the tunnel.
- **Anti-replay:** sequence numbers let the receiver reject captured packets that an attacker tries to re-send later.

To build and run that armored route, IPsec uses two distinct protocols in order. First, **IKEv2 (Internet Key Exchange version 2)** handles the setup over **UDP port 500** (switching to **UDP port 4500** if NAT sits between the peers). IKEv2 authenticates both routers, agrees on encryption and hashing algorithms, and generates shared keys, storing the agreed rules in **Security Associations (SAs)**. Once those SAs exist, **ESP (Encapsulating Security Payload, IP protocol 50)** takes over the data plane, encrypting and authenticating every packet (or wrapping ESP inside UDP 4500 when NAT traversal is active).

```networks
title: Site-to-site IPsec VPN using IKEv2 and a VTI
Site A LAN 10.10.0.0/24 | Router A VTI Tunnel0 | Underlay (outer IP) 198.51.100.1
Public Internet | IKEv2 UDP 500 or 4500 builds SAs | ESP IP protocol 50 protects data
Site B LAN 10.20.0.0/24 | Router B VTI Tunnel0 | Underlay 203.0.113.1
caption: IKEv2 negotiates keys first, then ESP encrypts packets routed into the virtual tunnel interface.
```

ESP operates in two modes. **Tunnel mode** encrypts the entire original IP packet and adds a brand-new outer IP header, hiding internal addresses; it is the standard choice for site-to-site VPN gateways. **Transport mode** encrypts only the payload and leaves the original IP header untouched, which works for host-to-host protection or encrypting a GRE packet that already has an outer header.

Finally, routers decide *which* traffic enters IPsec in two main ways. Older **crypto maps** are policy-based: you maintain matching access lists of “interesting traffic” (the specific flows selected for encryption) on both routers, and they cannot natively carry multicast or dynamic routing protocols without adding GRE. A **Virtual Tunnel Interface (VTI)** is route-based: you attach an IPsec profile directly to a logical tunnel interface, and *any* packet the routing table sends out that interface gets encrypted automatically. Because a VTI acts like a regular routed link, OSPF, EIGRP, or BGP runs right across it cleanly without complex access lists.

## Words to know

- **IPsec:** protocols providing confidentiality, integrity, authentication, and anti-replay for IP packets.
- **IKEv2 (UDP 500 / 4500):** the control plane that authenticates peers and negotiates Security Associations.
- **Security Association (SA):** the agreed algorithms, keys, and rules two IPsec peers use.
- **ESP (IP protocol 50):** the data plane that encrypts payloads, checks integrity, and tracks sequence numbers.
- **Tunnel vs transport mode:** encrypting the full IP packet with a new outer header versus only the payload.
- **VTI vs crypto map:** a route-based virtual tunnel interface versus a policy-based access list approach.

## Check yourself

### Which four security services does IPsec provide?

- [x] Confidentiality, integrity, authentication, and anti-replay
- [ ] Bandwidth compression, DNS resolution, VLAN tagging, and NAT
- [ ] Dynamic routing, MAC learning, spanning-tree election, and QoS queuing

ESP with IKEv2 encrypts data for confidentiality, verifies it was not altered for integrity, confirms peer identity for authentication, and uses sequence numbers for anti-replay.

### What is the job of IKEv2 before ESP starts sending encrypted user data?

- [ ] It forwards multicast video streams directly across the internet
- [x] It authenticates the peers and negotiates Security Associations and keys over UDP 500 or 4500
- [ ] It replaces the outer IP header with a Layer 2 Ethernet frame

IKEv2 is the control plane that verifies peer identities and establishes the Security Associations and shared keys that ESP then uses to protect traffic.

### How does IPsec tunnel mode differ from transport mode?

- [ ] Tunnel mode works only on wireless links, while transport mode works only on fiber
- [ ] Tunnel mode skips encryption, while transport mode skips authentication
- [x] Tunnel mode encrypts the entire original IP packet inside a new outer IP header, while transport mode keeps the original IP header

Site-to-site VPN gateways use tunnel mode to hide internal IP headers behind a new outer IP header. Transport mode encrypts only the payload and leaves the original IP header visible.

### Why do modern site-to-site VPNs prefer a Virtual Tunnel Interface (VTI) over a legacy crypto map?

- [ ] A VTI skips IKEv2 authentication to save CPU cycles
- [x] A VTI encrypts any packet routed into the interface and natively supports dynamic routing protocols without interesting-traffic ACLs
- [ ] A VTI eliminates the need for underlay reachability between the two routers

Route-based VTIs treat the VPN like a normal routed interface, avoiding mirrored crypto ACLs and letting dynamic routing protocols run directly over the encrypted link.
