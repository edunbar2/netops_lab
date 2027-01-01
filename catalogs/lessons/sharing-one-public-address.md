# Sharing one public address

Reading time: 3 minutes

Inside an office, devices normally use **private addresses** from three reserved ranges: `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16`. Thousands of companies reuse those exact same numbers. On the public internet, routers will not forward private addresses, and **public addresses** (globally unique addresses routed across the internet) are scarce in IPv4.

Think of an office building’s mailroom. Every desk has an indoor room number, like Room 10, that makes sense inside the building. You cannot put “Room 10” on an envelope for the postal service, so the mailroom rewrites the return address to the building’s public street address when mail leaves, and changes it back when replies come home. **NAT** (Network Address Translation) does that job on the edge router.

To know which way to translate, an engineer marks each router interface as **inside** (facing the private network) or **outside** (facing the public internet). You set those roles; the router uses them to pick which way to translate.

```networks
title: Two private devices sharing one public address
Inside (office LAN) | 192.168.10.0/24 | Gateway R1 .1 | PC1 .10 | PC2 .20
Outside (internet) | 203.0.113.0/24 | R1 outside .10 | Reaches a web server at 198.51.100.25
caption: With PAT, R1 sends both PCs out as 203.0.113.10 and uses port numbers to keep their replies apart.
```

Three common forms of NAT cover different needs:

- **Static NAT:** One private address is permanently paired with one public address, like a director’s own direct mailbox. Offices use it when an internal server must always be reachable from outside.
- **Dynamic NAT:** A small **pool** of public addresses is lent out temporarily, one per active internal device. If the pool runs dry, the next device cannot get out until an address frees up.
- **PAT** (Port Address Translation, also called **NAT overload**): Many internal devices share a single public address, like `203.0.113.10`. The mailroom stamps each outgoing letter with a unique **port number** (a label identifying one conversation, such as TCP port `50124`). If two PCs pick the same source port, the router swaps one to an unused port and saves the match in its translation table (NAT’s memory of each address mapping) so each reply reaches the right desk.

With dynamic NAT and PAT, an **access list** (a list of matching rules) often picks *which* internal addresses get translated. It acts like the mailroom’s list of eligible rooms, not a security guard dropping unwanted packets on its own.

Finally, **NAT is not a firewall**. Packets nobody asked for from outside usually have no matching entry in the translation table, so the mailroom has nowhere to deliver them and drops them. That side effect can look like protection, but NAT does not judge whether traffic is safe or enforce security policy, stop risky outbound traffic, or restrict local devices from talking to each other. Static NAT also exposes its mapped server directly. You still need a real firewall to enforce security rules.

## Words to know

- **Private address:** an internal IPv4 address (`10.0.0.0/8`, `172.16.0.0/12`, or `192.168.0.0/16`) not routed on the public internet.
- **Public address:** a globally unique IPv4 address routed across the internet.
- **NAT:** rewriting addresses as traffic crosses between inside and outside interfaces.
- **Inside and outside:** router interface labels showing which side is the private network and which is the public side.
- **Port number:** a number identifying one conversation so PAT can share a single public address.
- **PAT (NAT overload):** mapping many private addresses to one public address using port numbers.

## Check yourself

### Why do office networks use NAT when reaching the public internet?

- [ ] Private addresses travel faster inside an office than on fiber cables
- [x] Private addresses are not routed on the public internet, and public IPv4 addresses are scarce
- [ ] Internet routers drop every address that ends in an even number

Thousands of networks reuse the same private IPv4 blocks, so edge routers translate them to unique public addresses for internet traffic.

### How does PAT allow many internal devices to share one public IPv4 address?

- [ ] It puts every device on the same MAC address before sending traffic out
- [ ] It places each device into a separate VLAN on the internet link
- [x] It uses port numbers in a translation table so replies return to the right device

PAT tracks each session by its address and port number, changing a duplicate source port if needed so returning packets find the correct internal host.

### Which form of NAT fits best when an internal web server must always be reached from outside at one fixed public address?

- [x] Static NAT
- [ ] Dynamic NAT with a pool
- [ ] PAT

Static NAT creates a permanent one-to-one pairing between the server’s private address and a dedicated public address.

### Why is NAT not a substitute for a firewall?

- [ ] NAT blocks all outbound web requests unless a static entry exists
- [x] NAT only translates addresses and ports; it does not judge whether traffic is safe or enforce security policy
- [ ] NAT encrypts packets so routers cannot read their destinations

Dropping unsolicited outside packets without a table entry is only a side effect. NAT does not judge whether traffic is safe or control which connections are allowed.
