# YANG interface payload interpretation

This lab has nothing to configure. On `AUTOMATION_WS`, read the RESTCONF-style response in `/root/lab/restconf_response.json`, and answer the questions from what it says.

### Under which key does the response list the interfaces?

- [ ] `ip` inside each interface
- [x] `GigabitEthernet`, inside `Cisco-IOS-XE-native:interface`
- [ ] `description`, at the top of the file
- [ ] `primary`, inside `address`

The interfaces sit in a list under `GigabitEthernet`. The key `Cisco-IOS-XE-native:interface` is the container around that list.

### Which entry is the management interface?

- [ ] GigabitEthernet `1`, with address `10.90.12.1`
- [x] GigabitEthernet `2`, with address `10.90.100.1`
- [ ] GigabitEthernet `2`, with address `10.90.100.50`
- [ ] GigabitEthernet `1`, with mask `255.255.255.252`

The entry whose `description` is `management` is named `2`. Its primary address is `10.90.100.1`. The address `10.90.100.50` is the workstation's own address, not the router's.

### Which mask goes with the management address?

- [ ] `255.255.255.252`, a /30
- [x] `255.255.255.0`, a /24
- [ ] `255.255.0.0`, a /16
- [ ] There is no mask in the file

The address sits in `address` → `primary`, where `"mask": "255.255.255.0"` is written next to `"address": "10.90.100.1"`. A /24 mask means the management network is 10.90.100.0/24.
