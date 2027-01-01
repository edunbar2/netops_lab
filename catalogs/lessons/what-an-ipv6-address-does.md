# What an IPv6 address does

Reading time: 3 minutes

Every device on a network needs an address of its own. IPv4 has run short of addresses: there are now more devices than IPv4 can give unique addresses. To give every device room to connect, network engineers created IPv6.

Think of an IPv6 address like a street address. It combines a network part (the neighborhood or street) and a device part (the house number). Instead of four numbers separated by dots, an IPv6 address has eight groups separated by colons, written with hexadecimal digits (0–9, a–f):

`2001:0db8:0050:0000:0000:0000:0000:0010`

Writing all eight groups is clumsy, so two shortening rules help:

- **Drop leading zeros:** Within any group, front zeros can be dropped. `0db8` becomes `db8`, `0050` becomes `50`, and `0010` becomes `10`.
- **Collapse zero groups:** One run of all-zero groups can become `::`. This is allowed only once per address so you can still count how many groups were removed.

With both rules, the address shrinks to `2001:db8:50::10`.

The prefix length marks the split between the street and the house number. On a local network, that prefix is almost always `/64`. Because an address has eight groups, `/64` cuts it in half: the first four groups name the network, and the last four name the device. In `2001:db8:50::10/64`, the network is `2001:db8:50::/64`, and `::10` identifies that device. Devices on the same network need the same prefix so they agree on where their neighborhood ends.

```networks
title: Two local networks connected by a router
Office LAN | 2001:db8:50::/64 | Gateway ::1 | PC1 ::10 | PRINTER ::20
Warehouse LAN | 2001:db8:60::/64 | Gateway ::1 | PC2 ::10 | SCANNER ::20
caption: Devices reach each other directly only inside the same prefix (`::1` in the table means the address ending in `1` within that network).
```

To send data, a device checks the destination prefix:

- Inside the same network (like `PC1` printing to `PRINTER`), it sends traffic straight across the switch, like walking to a neighbor on the same street.
- Outside its network (like `PC1` reaching `PC2`), it sends traffic to its default gateway, the router leading out of the neighborhood.

IPv6 devices also have a link-local address, starting with `fe80`. Every IPv6 interface creates one automatically. It works only on the local link, and routers never forward it. The local link is the stretch of network a device can reach without going through a router: its cable or Wi-Fi, plus any switches in between. In the street picture, it is your own street. Because every neighbor has one, the default gateway on an IPv6 computer is often the router’s link-local address (like `fe80::1`).

With IPv6, it is normal to have several addresses at once, such as a link-local address for local neighbors and a global address, which is an address that works across the internet. A device can keep its IPv4 address on the same wire as well.

## Words to know

- **Prefix length:** the number after the slash, like `/64`, that tells how much of the address is the network part.
- **Local link:** the part of the network a device can reach without going through a router.
- **Link-local address:** an automatic address starting with `fe80` that works only on the local link.
- **Global address:** an address that works across the internet.
- **Default gateway:** the local router address a device uses to reach other networks.

## Check yourself

### Why can the double colon :: appear only once in an IPv6 address?

- [ ] It can only sit at the end of an address
- [x] Using it twice makes it impossible to know how many zero groups were removed
- [ ] It is reserved for the default gateway

An address has eight groups, so one double colon lets a device count the missing groups. With two, you cannot tell how many zeros belong to each gap.

### On a local network using /64, which part names the network?

- [x] The first four groups
- [ ] The last four groups
- [ ] Only the first group

A /64 prefix length cuts the address in half. The first four groups name the network and the last four name the device.

### What is true about a link-local address starting with fe80?

- [ ] It reaches servers across the internet
- [ ] A device only creates one if IPv4 is off
- [x] It works only on the local link and routers never forward it

Every interface creates one automatically, but routers never forward it outside the local wire.

### A PC has the address 2001:db8:50::10/64. Which address is in its local network?

- [ ] 2001:db8:60::10
- [x] 2001:db8:50::20
- [ ] 2001:db8:5::20

Devices on the same network must share the same /64 prefix. Both addresses start with 2001:db8:50.
