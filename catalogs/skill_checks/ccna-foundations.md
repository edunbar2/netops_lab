# Where should you start?

These questions cover a little of every module in the track. If you don’t know an answer, choose “I’m not sure”. That’s useful too, because it shows which module will help you most.

## Network Fundamentals

### A PC has the address 192.168.10.70/26. Which of these addresses is in the same network?

- [ ] 192.168.10.60
- [x] 192.168.10.120
- [ ] 192.168.10.130
- [ ] 192.168.10.200

A /26 network holds 64 addresses. This one runs from 192.168.10.64 to 192.168.10.127, so only .120 is inside it.

### A PC can print to a printer on its own network, but it can’t reach anything outside that network. What would you check first?

- [ ] The printer’s subnet mask
- [ ] The speed of the PC’s network port
- [ ] The PC’s MAC address
- [x] The PC’s default gateway

A PC reaches its own network directly and hands everything else to its default gateway. If only the outside is out of reach, the gateway setting is a good first place to look.

### A router lists one of its interfaces as “administratively down”. What does that mean?

- [ ] The cable is unplugged
- [ ] The interface has no IP address
- [x] The interface is turned off in the router’s configuration
- [ ] The device at the other end is turned off

“Administratively down” means the `shutdown` command is set on the interface. An unplugged cable shows up as just “down”.

## Network Access

### A PC is in VLAN 10 and a server is in VLAN 20, both on the same switch. What do they need to reach each other?

- [x] A device that routes between the two VLANs
- [ ] A trunk port for the PC and another for the server
- [ ] A cable between a port in VLAN 10 and a port in VLAN 20
- [ ] The same IP address on both

Each VLAN is a network of its own. Traffic between them has to pass through a router, or a switch that can route.

### One cable between two switches has to carry VLANs 10, 20 and 30. How should the ports at both ends be set?

- [ ] As access ports in VLAN 1
- [ ] As access ports in VLAN 10
- [x] As trunk ports
- [ ] As ports with PortFast turned on

An access port carries one VLAN for the devices plugged into it. A trunk carries many, and tags the traffic so the other switch knows which VLAN it belongs to.

### What does BPDU Guard do on a port where a user plugs in a PC?

- [ ] It blocks PCs with an unknown MAC address
- [x] It shuts the port down if a switch is plugged in and sends spanning tree messages
- [ ] It limits how much broadcast traffic the PC can send
- [ ] It keeps phone calls apart from other traffic

Switches send spanning tree messages called BPDUs, and PCs don’t. When one arrives on a user port, BPDU Guard shuts the port down before the new switch can disturb the network.

## IP Connectivity

### A router has a default route and routes to 10.0.0.0/8 and 10.1.0.0/16. Which one does it use for traffic to 10.1.5.9?

- [ ] The default route
- [ ] The route to 10.0.0.0/8
- [ ] It spreads the traffic over all three
- [x] The route to 10.1.0.0/16

All three match, and the most specific one wins. That’s the route with the longest prefix, /16.

### A router learns a route through OSPF. You add a static route to the same network that should only be used as a backup. What does the static route need?

- [ ] A lower administrative distance than OSPF
- [x] A higher administrative distance than OSPF
- [ ] The same administrative distance as OSPF
- [ ] A longer prefix than the OSPF route

The route with the lowest administrative distance is used. A static route normally has 1 and OSPF has 110, so a backup needs a number above 110 to stay out of the way.

### Two routers share a link but don’t become OSPF neighbors. Which of these could be the reason?

- [x] Their interfaces on the link are in different areas
- [ ] They use different OSPF process IDs
- [ ] They have different router IDs
- [ ] They have different hostnames

Both ends of a link must be in the same area. Process IDs only matter inside each router, and router IDs are supposed to be different.

## IP Services

### A PC is set to get its address automatically, and it ends up with 169.254.20.5. What most likely happened?

- [ ] Its DNS server is down
- [ ] It has the wrong default gateway
- [x] It got no answer from a DHCP server
- [ ] Its lease is for a different VLAN

When no DHCP server answers, the PC picks an address that starts with 169.254 for itself. That address doesn’t work beyond its own network.

### Fifty PCs have private addresses, and the office has one public address. What lets all of them use the internet at the same time?

- [ ] Static NAT
- [x] PAT, also called NAT overload
- [ ] A DHCP relay
- [ ] A second default gateway

PAT gives each connection its own port number, so many PCs can share one public address. Static NAT ties one public address to one device.

### A router sends its log server only messages of level 3 (errors) and more serious ones. Which of these messages still arrives?

- [ ] A warning, level 4
- [ ] A notification, level 5
- [ ] An informational message, level 6
- [x] A critical message, level 2

With log messages, a lower number is more serious. A router set to level 3 sends levels 0 to 3.

## Security Fundamentals

### An access list has a single line that denies one PC. What happens to traffic from every other PC?

- [x] It’s blocked too
- [ ] It’s let through, because no line matches it
- [ ] Only web traffic is let through
- [ ] It’s let through, but the router logs it

Every access list ends with a deny that you can’t see. Without a line that permits the others, their traffic is dropped as well.

### You want to manage a router over the network so that nobody on the way can read your password. What do you set up?

- [ ] Telnet with a long password
- [ ] Telnet with a separate account for each person
- [ ] A web page over HTTP
- [x] SSH, with Telnet turned off

SSH encrypts everything, including the login. Telnet and HTTP send it as readable text, however long the password is.

### You turn on DHCP snooping on a switch. Which port should be trusted?

- [ ] Every port with a PC on it
- [x] The port that leads to the real DHCP server
- [ ] Every port that isn’t in use
- [ ] The port with the most traffic

DHCP snooping drops DHCP server replies on ports that aren’t trusted. That stops a rogue server, but the real server has to be behind a trusted port.

## Automation and Programmability

### Which HTTP method reads data from an API without changing anything?

- [ ] POST
- [ ] PUT
- [x] GET
- [ ] DELETE

GET only reads. POST usually creates something, PUT replaces it, and DELETE removes it.

### A script can’t read this JSON: `{"name": "R1", "vlan": 10,}`. What’s wrong with it?

- [x] There’s a comma after the last value
- [ ] The number 10 needs quotes
- [ ] The names shouldn’t have quotes
- [ ] The curly braces should be square brackets

JSON doesn’t allow a comma after the last item. Numbers don’t need quotes, but names always do.

### A controller manages the network. What is its northbound API for?

- [ ] Sending settings from the controller to the switches
- [ ] Carrying user traffic between buildings
- [x] Letting apps and scripts talk to the controller
- [ ] Linking the switches to each other

Apps and scripts talk to the controller through the northbound API. The controller talks to the network devices through the southbound one.
