# Protecting the first hop on IPv6

Reading time: 3 minutes

On an IPv6 local area network, hosts rely heavily on unauthenticated local-link messages. Instead of IPv4’s ARP, IPv6 uses **Neighbor Discovery Protocol (NDP)** over **ICMPv6** (control messages for IPv6) to learn default gateways, discover prefixes, and map IPv6 addresses to MAC addresses, often alongside **DHCPv6** for addresses and DNS. Because any host on an access port can forge those messages, the **first hop** (the Layer 2 switch closest to users) is a prime target for spoofing and man-in-the-middle attacks.

Picture the access switch as the reception desk on the ground floor of an office tower. Without a guard checking credentials, any visitor could shout fake directions pretending to be the building manager, hand out bogus badges, or claim another employee’s desk. **IPv6 First Hop Security (FHS)** puts layered controls at that reception desk so only legitimate infrastructure and verified hosts can speak on the LAN.

Two control-plane guards block rogue infrastructure on untrusted host ports:

- **RA Guard** (RFC 6105) inspects incoming **Router Advertisements (RAs)** and Router Redirects, dropping rogue RAs on untrusted access ports so a laptop cannot pose as the default gateway. Only trusted ports facing legitimate routers may send RAs (and policies can also check allowed prefixes).
- **DHCPv6 Guard** (the protection RFC 7610 calls DHCPv6-Shield) blocks rogue DHCPv6 server Advertise and Reply messages on untrusted ports so clients accept addressing and DNS settings only from authorized servers.

```networks
title: IPv6 First Hop Security layers on an access switch
Trusted Uplink (Router / DHCPv6) | Legitimate RAs and DHCPv6 replies | Allowed by RA Guard & DHCPv6 Guard
Switch Control Plane | IPv6 Snooping builds binding table (address-to-port log) | ND Inspection validates NS and NA
Switch Data Plane | IPv6 Source Guard checks packets | Drops spoofed source IPv6 addresses
caption: Control-plane guards block rogue servers, Snooping tracks bindings, and Source Guard filters data packets.
```

Three binding-based controls work together like a lobby sign-in log to stop host spoofing:

- **IPv6 Snooping** monitors NDP and DHCPv6 traffic to build a **binding table** mapping each host’s IPv6 address, MAC address, VLAN, and switch port.
- **ND Inspection** checks incoming **Neighbor Solicitation (NS)** and **Neighbor Advertisement (NA)** messages against that table, blocking neighbor cache poisoning and address hijacking.
- **IPv6 Source Guard** enforces the same binding table on **data-plane** packets. If an untrusted host spoofs another device’s IPv6 address (such as `2001:db8:50::99`), the switch drops the traffic immediately.

## Words to know

- **Neighbor Discovery Protocol (NDP):** the ICMPv6 protocol IPv6 uses for router discovery, prefix learning, and address resolution.
- **RA Guard:** an FHS control (RFC 6105) dropping unauthorized Router Advertisements on untrusted switch ports.
- **DHCPv6 Guard:** an FHS control (RFC 7610) blocking rogue DHCPv6 server replies on untrusted ports.
- **IPv6 Snooping:** monitors NDP and DHCPv6 traffic to build the switch’s IPv6 binding table.
- **ND Inspection:** verifies NS and NA messages against the binding table to stop spoofing and cache poisoning.
- **IPv6 Source Guard:** drops data-plane IPv6 packets whose source address does not match the port’s binding.

## Check yourself

### What attack does IPv6 RA Guard (RFC 6105) directly prevent on an access switch?

- [x] A host on an untrusted port sending rogue Router Advertisements to hijack default gateway traffic
- [ ] A core router advertising an OSPF Type 2 external route into area 0
- [ ] Two VRFs sharing the same Route Distinguisher in MP-BGP

RA Guard drops Router Advertisement messages arriving on untrusted user ports so rogue devices cannot impersonate the local IPv6 default gateway.

### How does DHCPv6 Guard protect clients on an access VLAN?

- [ ] It encrypts all DHCPv6 packets with a shared password on every host
- [x] It blocks DHCPv6 server Advertise and Reply messages arriving on untrusted ports so only trusted server ports can respond
- [ ] It forces every client to switch back to IPv4 DHCP

DHCPv6 Guard (RFC 7610) filters server-side DHCPv6 messages on untrusted ports, stopping rogue servers from handing out malicious DNS or addressing settings.

### What role does the binding table built by IPv6 Snooping play in First Hop Security?

- [ ] It replaces the router’s BGP table with link-local addresses
- [ ] It stores pre-shared keys for every TCP port 179 session
- [x] It records valid IPv6-to-MAC-and-port mappings so ND Inspection and IPv6 Source Guard can verify control and data traffic

IPv6 Snooping learns which IPv6 address belongs to which MAC address and switch port, giving ND Inspection and IPv6 Source Guard a trusted reference.

### How does IPv6 Source Guard differ from ND Inspection?

- [ ] IPv6 Source Guard blocks rogue Router Advertisements, while ND Inspection blocks DHCPv6 servers
- [x] ND Inspection validates Neighbor Discovery control messages, while IPv6 Source Guard filters regular data-plane packets with spoofed source addresses
- [ ] IPv6 Source Guard runs only on internet edge routers, while ND Inspection runs only on end-user PCs

ND Inspection secures NDP control messages (NS and NA), whereas IPv6 Source Guard checks the source IPv6 address of actual data packets against the binding table.
