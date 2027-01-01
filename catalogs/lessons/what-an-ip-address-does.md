# What an IP address does

Reading time: 3 minutes

Every device on a network needs an address of its own. In IPv4 (the most common kind of IP address), that address is four numbers separated by dots, like `192.168.50.10`. If two devices share the same address, both may be unreachable or disrupt each other.

Think of an IP address like a street address. To find a home, you need both the street name and the house number. An IP address works the same way: it combines a network part (like the neighborhood) and a host part (like the house number).

The subnet mask (the rule setting where the network part ends) decides where that split is. You often see it written as `255.255.255.0` or as `/24` (spoken as “slash twenty-four”). Both mean the same thing: the first three numbers name the network, and the last number names the host. In `192.168.50.10/24`, the network is `192.168.50.0`, and `.10` identifies that one device.

The split does not always fall neatly between the third and fourth numbers, though. That is why the mask matters. A bigger number after the slash means a smaller network. For example, in `192.168.50.0`, a `/24` covers last numbers 0 to 255. Changing the mask to `/25` divides that single block into two smaller, separate networks: 0 to 127 and 128 to 255. Even though the first three numbers look the same, they are now two distinct neighborhoods. Devices on the same network need the same mask so they agree on where their neighborhood ends.

```networks
title: Two local networks connected by a router
Office LAN | 192.168.50.0/24 | Gateway .1 | PC1 .10 | PRINTER .20
Warehouse LAN | 192.168.60.0/24 | Gateway .1 | PC2 .10 | SCANNER .20
caption: Devices reach each other directly only inside the same network.
```

To send data, a device applies its mask to both addresses and compares the network parts (with `/24`, `192.168.50.10` and `192.168.50.20` match on `192.168.50`, while `192.168.60.10` does not):

- Inside the same network (like `PC1` printing to `PRINTER`), it sends the traffic straight across the local switch, like walking to a neighbor on the same street.
- Outside its network (like `PC1` reaching `PC2` or a website), it sends the traffic to its default gateway.

The default gateway, which is your local router, is the way out of the neighborhood. In the office network above, that gateway is `192.168.50.1`. Because a device must reach the router directly, the gateway’s address has to be inside the device’s own network. With the wrong gateway, a PC can still talk to local neighbors, but cannot leave its neighborhood to reach the internet or other offices.

## Words to know

- **IP address:** the unique address every device needs on a network.
- **Subnet mask:** the rule, like `/24` or `255.255.255.0`, that splits an address into network and host parts.
- **Default gateway:** the local router address a device uses to reach other networks.

## Check yourself

### A PC with the address 192.168.50.10/24 wants to open a website. Where does it send that traffic?

- [ ] Straight to the website’s server
- [x] To its default gateway
- [ ] To every PC on the switch

Devices talk directly only to neighbors on their own network. To reach anything outside, the PC hands the traffic to its gateway router as the way out of the neighborhood.

### What is the relationship between /24 and 255.255.255.0?

- [x] They mean the exact same mask
- [ ] /24 allows more devices
- [ ] /24 is used only on routers

Both say that the first three numbers name the network and the last one names the device.

### How does a /25 network compare to a /24 network?

- [ ] It has more addresses for devices
- [x] It has fewer addresses for devices
- [ ] It requires two gateways

A bigger number after the slash means a smaller network, so there are fewer addresses for devices.

### A PC has the address 192.168.50.25/24. Which address could be its default gateway?

- [ ] 192.168.60.1
- [x] 192.168.50.1
- [ ] 192.168.50.25

The default gateway has to be inside the PC’s own network so the PC can reach it directly, and it is the router’s address, not the PC’s own.
