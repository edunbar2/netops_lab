# Underlay and overlay mapping

This lab has nothing to configure. On `WAN1`, a design note is written into the configuration. Read it, and answer the questions about how to test the network it describes.

### Which command shows the design note on WAN1?

- [ ] `show ip ospf neighbor`
- [ ] `show cdp neighbors`
- [x] `show running-config | include DESIGN FAULT`
- [ ] `show interfaces description`

The note is written into the description of WAN1's interface that faces DIST1, after the words `DESIGN FAULT:`. The `include` filter finds that line without showing the whole configuration.

### What does a healthy OSPF neighbor on WAN1 prove?

- [x] The underlay transport between the routers is working
- [ ] The application at 10.100.30.100 is reachable
- [ ] The overlay service is mapped correctly
- [ ] The users on the LAN can reach every server

A neighbor only shows that the links between the routers are working. The service that runs across those links is a separate thing, and it needs its own test.

### Which test checks whether REMOTE_APP is reachable as a service?

- [ ] `show ip ospf neighbor` on WAN1
- [ ] `show interfaces description` on WAN1
- [x] A ping from DIST1 to 10.100.30.100, which is REMOTE_APP's address
- [ ] `show cdp neighbors` on WAN1

REMOTE_APP is the service endpoint, at 10.100.30.100. The overlay test starts at the place where users reach it, and checks that address directly.
