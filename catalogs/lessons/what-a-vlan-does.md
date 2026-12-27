# What a VLAN does

Reading time: 5 minutes

Everyone in an office can plug into the same switch without sharing one network. A VLAN splits the switch into separate networks, as if each group had a switch of its own.

```networks
title: One switch, two separate networks
VLAN 10, users | 192.168.10.0/24 | Gateway .1 | USER_PC .100
VLAN 99, management | 192.168.99.0/24 | Gateway .1 | MGMT_PC .100
caption: Devices reach each other directly only inside the same color.
```

Every port that a PC plugs into belongs to one of these networks. The PC doesn’t choose it and can’t see it. The switch decides, one port at a time.

That’s why a PC with perfect settings can still be cut off. If its port is in a different VLAN from its gateway, its traffic never gets there.

## Words to know

- **Port:** a socket on the switch that a cable plugs into.
- **Gateway:** the router address a device uses to reach other networks.
- **VLAN ID:** the number that names a VLAN, such as 10 or 99.

## Check yourself

### Two PCs share a switch. One is in VLAN 10, the other in VLAN 99. Can they reach each other directly?

- [ ] Yes, they share a switch
- [x] No, they’re in separate networks

Sharing a switch isn’t enough. Each VLAN is its own network.

### Who decides which VLAN a PC is in?

- [ ] The PC’s own settings
- [x] The switch port it’s plugged into
- [ ] The user who logs in

The VLAN is set on the port, so the PC never sees it.

### A user moves to another desk and plugs in there. What might change?

- [x] The VLAN their PC is in
- [ ] The cable type
- [ ] Nothing at all

A different port can be in a different VLAN.
