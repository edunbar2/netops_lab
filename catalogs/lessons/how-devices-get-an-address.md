# How devices get an address

Reading time: 3 minutes

Typing an IP address into every laptop, phone, and printer might work with five devices. In a busy office where devices come and go, hand-typing falls apart fast: it takes too long, typos cut people off, and two devices given the same address break each other’s connection.

That is why networks use **DHCP** (Dynamic Host Configuration Protocol). Think of DHCP like a hotel front desk. Instead of assigning permanent room numbers on every door ahead of time, the desk lends out open rooms as guests arrive.

A new device gets its address through four messages (remember **DORA**):

- **Discover (`DHCPDISCOVER`):** With no address yet, the device sends a **broadcast** (a message to everyone on the local network) asking if a DHCP server is listening.
- **Offer (`DHCPOFFER`):** A DHCP server answers with an available address and its settings.
- **Request (`DHCPREQUEST`):** The device asks to accept that offer. It broadcasts this too, so any other offering server hears it and puts its room back.
- **Acknowledgment (`DHCPACK`):** The server confirms the check-in and records the loan.

Addresses come from a **pool**, the block of numbers open to clients. Gear that must never move, like the router, servers, or printers, belongs on **excluded addresses** (rooms reserved for staff) so the server never hands those numbers out. Unlike a locked hotel door, nothing physically stops a duplicate IP; it causes an address conflict and breaks both devices.

Each address comes with a **lease**, a timer for how long the device may keep it. Devices normally try to renew halfway through the lease, so active devices keep their address and ones that leave return theirs to the pool.

Along with the address, the server hands out three key settings: the **subnet mask** (where the local neighborhood ends), the **default gateway** (the router leading out), and the **DNS server** (the directory turning names into addresses). A wrong mask breaks local traffic, a wrong gateway traps the device on its own subnet, and a wrong DNS server breaks website names even when numeric addresses work.

```networks
title: One DHCP server serving two separate networks
Office LAN | 192.168.10.0/24 | Gateway .1 (excluded) | DHCP server .5 (excluded) | Pool .10 to .250
Branch LAN | 192.168.20.0/24 | Gateway .1 (relay) | PC1 (no address yet) | Pool .10 to .250
caption: The branch router relays local broadcasts to the DHCP server so Branch LAN gets addresses from its own pool.
```

Because broadcasts stay on their local subnet, routers do not forward them. When the server sits elsewhere, the local router acts as a **DHCP relay**, like a branch-lobby concierge calling the main desk. It forwards the request directly (**unicast**) to the server and stamps its receiving interface address (`giaddr`) so the server picks the right pool.

If no server answers, many devices pick a self-assigned **link-local address** starting with `169.254` (from `169.254.0.0/16`). Like a hallway-only pass, routers never forward it off the local link. Seeing `169.254` tells you the device could not reach a DHCP server.

## Words to know

- **DHCP:** lends IP addresses and network settings automatically.
- **Pool:** addresses a DHCP server may hand out.
- **Excluded address:** an address kept out of the pool for fixed devices.
- **Lease:** how long a device may keep an address before renewing it.
- **DHCP relay:** forwards local DHCP broadcasts to a server on another subnet.
- **Link-local address (`169.254`):** a local-only address picked when no DHCP server answers.

## Check yourself

### Why must a gateway router’s address and static servers be excluded from a DHCP pool?

- [ ] DHCP servers are not allowed to hand out numbers below 10
- [x] So the server does not assign those same addresses to clients and cause conflicts
- [ ] Routers stop forwarding traffic for any address listed in a pool

Excluded addresses stay reserved for gear with fixed addresses. If the server hands one of them to a client, two devices share the same address and disrupt each other’s traffic.

### What is the right order of the four DHCP messages when a device first gets an address?

- [ ] Offer, Discover, Request, Acknowledgment
- [x] Discover, Offer, Request, Acknowledgment
- [ ] Discover, Request, Offer, Acknowledgment

A new device first discovers a server, receives an offer, requests that offered address, and then waits for the server’s acknowledgment before using it.

### A PC on 192.168.20.0/24 needs an address from a DHCP server on 192.168.10.0/24. Why is a DHCP relay needed?

- [x] Initial DHCP messages are broadcasts, and routers do not forward broadcasts across subnets by default
- [ ] A DHCP server can hold only one address pool at a time
- [ ] Clients drop offers that arrive from a server with a lower subnet number

Because local broadcasts stop at the router, a relay forwards the request to the remote server and marks which subnet it came from so the server picks the right pool.

### You inspect a PC and see the address 169.254.14.22. What does that usually tell you?

- [ ] It received a normal lease from a backup DHCP pool
- [ ] Its DNS server is down, even though its DHCP lease worked
- [x] It could not reach a working DHCP server and assigned itself a link-local address

An address starting with 169.254 is a self-assigned link-local address that routers never forward. It points straight to a DHCP or relay problem.
