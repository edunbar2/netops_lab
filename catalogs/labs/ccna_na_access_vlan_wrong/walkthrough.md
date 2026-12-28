# “My PC is plugged in, but nothing loads”

## See the problem for yourself

Before you change anything, make the failure happen yourself. Ask the PC to ping its gateway, the router address it uses to leave its own network. A ping without answers takes a few seconds to give up, so wait until the prompt comes back.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### How it works

`ping` sends a tiny “are you there?” message to another device and waits for a reply. These messages belong to a protocol called ICMP. A reply proves that the path works in both directions.

- `ping` is the tool.
- `-c 4` means “count: send four, then stop”. Without it, a Linux ping runs until you press Ctrl+C.
- `192.168.10.1` is the address you are asking about.

### What you should see

```text
4 packets transmitted, 0 packets received, 100% packet loss
```

Read the last line first. Four messages went out and none came back.

### Why this matters

You now have a test that fails. After your fix, the same test should pass. That is how you know you fixed the problem the user had, and not something else.

### Try it too

- `ping -c 1 192.168.10.100` pings the PC’s own address. It answers even now, because the message never leaves the PC.

## Check the PC’s own settings

A PC needs an address of its own and, to reach other networks, the address of a gateway. Look at both.

On USER_PC:

```
ip addr show eth0
ip route
```

### How it works

`ip` is the Linux tool for network settings. These two commands only read them.

- `addr show eth0` shows the addresses on `eth0`, the PC’s first network port.
- `route` shows the routing table: the list the PC checks to decide where to send each message.

### What you should see

In the output of the first command, find the line that starts with `inet`:

```text
inet 192.168.10.100/24 scope global eth0
```

`192.168.10.100` is the PC’s address. `/24` says that the first three numbers name the network, so every address that starts with `192.168.10.` is a neighbor. The line with `link/ether` above it is the port’s hardware address, called the MAC address.

The second command shows two routes:

```text
default via 192.168.10.1 dev eth0
192.168.10.0/24 dev eth0 scope link  src 192.168.10.100
```

The first one says: for anywhere else, send it to the gateway `192.168.10.1`. The second says: for neighbors in your own network, send it straight out of `eth0`.

Both the address and the gateway are right, so the PC’s settings are not the problem.

### Why this matters

Start at the device with the symptom and work outwards. You have ruled out the PC, so the next suspect is the next device on the path: the switch.

### Try it too

- `ip neigh` lists the neighbors whose hardware addresses the PC has learned. Run it right after the failed ping and look for `192.168.10.1`. If no hardware address is shown beside it, the PC asked for the gateway and nothing answered.

## Find the PC’s port on the switch

Every cable from a device ends in one port on the switch. Find out which one belongs to USER_PC.

On SW1:

```
show interfaces status | include Port|Et0/
```

### How it works

- `show` displays information and changes nothing. You can run `show` commands as often as you like.
- `interfaces status` asks for one line per port.
- `|` (the pipe) passes that output through a filter.
- `include Port|Et0/` keeps only the lines that contain `Port` (the heading) or `Et0/` (the first four ports). Inside the filter, `|` means “or”, so don’t put spaces around it.

This switch has 32 ports, so the filter saves you a lot of reading.

### What you should see

```text
Port   Name     Status     Vlan  Duplex  Speed
Et0/1  USER_PC  connected  99    full    auto
```

- `Port` is the port’s name. `Et0/1` is short for Ethernet0/1.
- `Name` is a label that someone typed in to say what is connected. It is only as true as the last person kept it.
- `Status` says `connected` when the port is up, and `disabled` when someone has turned it off.
- `Vlan` is the VLAN the port belongs to. A port that says `trunk` carries several VLANs at once, like the link to the router.

USER_PC is on `Et0/1`, and its VLAN is 99. In the next step, you’ll check whether that is right.

This switch is virtual, so it says `connected` for every port that is turned on, even without a cable. On a real switch, `connected` also tells you that the cable and the device at the other end work.

### Why this matters

A switch knows its ports by name, not by who uses them. Once you have the port name, you can look at that port’s settings, and later change the right one.

### Try it too

- `show running-config interface Ethernet0/1` shows only the settings of this port. The running config is what the switch is doing right now. Look for the line that sets the VLAN.

## Check which VLAN the port is in

A VLAN (virtual LAN) splits one switch into separate networks. Devices in one VLAN can’t talk to devices in another unless a router passes the messages between them. List the VLANs and find `Et0/1`.

On SW1:

```
show vlan brief
```

### How it works

- `show vlan` asks about the VLANs the switch knows.
- `brief` asks for the short version: one row for each VLAN, with the ports that belong to it.

### What you should see

```text
VLAN Name        Status    Ports
10   USERS       active
20   VOICE       active
99   MGMT        active    Et0/1, Et0/2
```

- `VLAN` is the number. The switch uses the number; the name is for people.
- `Status` says `active` when the VLAN is in use on this switch.
- `Ports` lists the ports that carry only this VLAN. Trunk ports are not listed here.

You will also see VLAN 1, the one every port starts in, and VLANs 1002 to 1005, which are kept for old kinds of network. You can ignore them.

`Et0/1` is in VLAN 99, MGMT. The user’s PC belongs in VLAN 10, USERS, and that row has no ports at all.

### Why this matters

The gateway `192.168.10.1` lives in VLAN 10. A PC in VLAN 99 can’t reach it, even though its own settings are perfect. You have found the cause.

### Try it too

- `show interfaces Ethernet0/1 switchport` shows how this one port handles VLANs. Find the line `Access Mode VLAN`.
- `show interfaces trunk` shows which VLANs travel on the link to the router. VLAN 10 has to be on that list for the PC to reach its gateway.

## Move the port to the right VLAN

You know the cause, so make the smallest change that fixes it: put this one port in VLAN 10.

On SW1:

```
configure terminal
interface Ethernet0/1
switchport access vlan 10
end
```

### How it works

Cisco switches have levels, and the prompt tells you which one you are on.

- `SW1#` is where you look at things.
- `configure terminal` takes you to `SW1(config)#`, where you change settings for the whole switch.
- `interface Ethernet0/1` takes you to `SW1(config-if)#`, where changes apply to that port only.
- `switchport access vlan 10` says: this port carries one VLAN to one device, and that VLAN is 10.
- `end` takes you straight back to `SW1#`.

A change works as soon as you press Enter. It is not saved yet: after a restart, the switch loads its saved settings again. On a real network, you save with `copy running-config startup-config` once you have tested the change.

### What you should see

The prompt changes as you go down the levels and returns to `SW1#`. A message like this may appear:

```text
%SYS-5-CONFIG_I: Configured from console by console
```

It only notes that someone changed the configuration. It is not an error. Real errors from a typing mistake start with `%` and point at the mistake with a `^` mark.

### Why this matters

You changed one setting on one port. Small changes are easy to check and easy to undo: the same commands with `99` would put it back.

## Prove that it’s fixed

Run the same test you started with.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### How it works

This is the ping from the first step, sent the same way. Only the switch has changed, so any difference in the result comes from your fix.

### What you should see

```text
64 bytes from 192.168.10.1: seq=0 ttl=255 time=3.829 ms
4 packets transmitted, 4 packets received, 0% packet loss
```

- `seq` numbers the messages, starting at 0. A missing number means a lost message.
- `time` is how long the trip there and back took, in milliseconds. Your numbers will differ.
- `ttl` (time to live) goes down by one at every router a reply passes. The router sends it as 255 and it arrives as 255, so no other router is in between.
- `0% packet loss` means every message got an answer.

### Why this matters

The user cares that their PC works, not that the switch looks right. Test what they would notice.

### Try it too

- On SW1, `show mac address-table` shows which hardware address the switch has learned on which port and VLAN. The PC’s address should now be listed on `Et0/1` in VLAN 10.
- On MGMT_PC, `ping -c 4 192.168.99.1` checks that the PC next door still works. It is in VLAN 99, and you did not touch its port.
