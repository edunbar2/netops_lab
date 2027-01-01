# What a VLAN does

Reading time: 5 minutes

Everyone in an office can plug into the same switch without being on the same network. A VLAN (short for Virtual LAN) splits one switch into separate networks, as if each group had a switch of its own. Splitting VLANs keeps broadcasts smaller and separates groups like users and management.

```networks
title: One switch, two separate networks
VLAN 10, users | 192.168.10.0/24 | Gateway .1 | USER_PC .100
VLAN 99, management | 192.168.99.0/24 | Gateway .1 | MGMT_PC .100
caption: Devices reach each other directly only inside the same VLAN.
```

Each port a PC plugs into belongs to one of these VLANs. The PC doesn’t choose its VLAN and can’t even see it. On a plain access port, the switch decides, one port at a time.

That’s why a PC with all the right settings can still be cut off. If its port is in a different VLAN from its gateway, its traffic never gets there.

## Words to know

- **Port:** a socket on the switch where a cable plugs in.
- **Gateway:** the router address a device uses to reach other networks.
- **VLAN ID:** the number that identifies a VLAN, such as 10 or 99.

## Check yourself

### Two PCs are plugged into the same switch, one in VLAN 10 and the other in VLAN 99. Can they reach each other directly?

- [ ] Yes, they share a switch
- [x] No, they’re in separate networks

Being plugged into the same switch isn’t enough. Each VLAN acts as its own separate network.

### On a plain access port, what decides which VLAN a PC is in?

- [ ] The PC’s own settings
- [x] The switch port it’s plugged into
- [ ] The user who logs in

The VLAN is set on the switch port itself, so the PC never even sees it.

### A user moves their PC to another desk and plugs it in. What is most likely to change?

- [x] The VLAN their PC is in
- [ ] The cable type
- [ ] Nothing at all

A different desk usually connects to a different switch port, and that port can belong to a different VLAN.
