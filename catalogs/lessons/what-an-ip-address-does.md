# What an IP address does

Reading time: 3 minutes

Every device on a network needs an address of its own. In IPv4 (the most common kind of IP address), that address is four numbers separated by dots, like `192.168.50.10`. If two devices share the same address, both run into trouble.

An IP address has two parts: the network part and the host part. The subnet mask decides where the split is. You often see it written as `255.255.255.0` or as `/24` (spoken as “slash twenty-four”). Both mean the same thing: the first three numbers name the network, and the last number names the host. In `192.168.50.10/24`, the network is `192.168.50.0`, and `.10` identifies that one device.

A bigger number after the slash means a smaller network. For example, in `192.168.50.0`, a `/24` covers last numbers 0 to 255, while a `/25` splits that into two smaller networks, 0 to 127 and 128 to 255. Devices on the same network need the same mask so they agree on where their network ends.

```networks
title: Two local networks connected by a router
Office LAN | 192.168.50.0/24 | Gateway .1 | PC1 .10 | PRINTER .20
Warehouse LAN | 192.168.60.0/24 | Gateway .1 | PC2 .10 | SCANNER .20
caption: Devices reach each other directly only inside the same network.
```

To send data, a device compares the destination address with its own:

- Inside the same network (like `PC1` printing to `PRINTER`), it sends the traffic straight across the local switch.
- Outside its network (like `PC1` reaching `PC2` or a website), it sends the traffic to its default gateway.

The default gateway is a router port on the device’s own network, such as `192.168.50.1`. Because the device must reach the router directly, the gateway’s address has to be inside the device’s own network. With the wrong gateway, a PC can still talk to local neighbors, but cannot reach the internet or other offices.

## Words to know

- **IP address:** the unique address every device needs on a network.
- **Subnet mask:** the rule, like `/24` or `255.255.255.0`, that splits an address into network and host parts.
- **Default gateway:** the local router address a device uses to reach other networks.

## Check yourself

### A PC with the address 192.168.50.10/24 wants to open a website. Where does it send that traffic?

- [ ] Straight to the website’s server
- [x] To its default gateway
- [ ] To every PC on the switch

Devices talk directly only to neighbors on their own network. To reach anything outside, the PC hands the traffic to its gateway router.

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
