# “My PC is plugged in, but nothing loads”

## See the problem for yourself

Before you change anything, make the failure happen yourself. Ask the PC to ping its gateway, the router address it uses to leave its own network. A ping without answers takes a few seconds to give up, so wait until the prompt comes back.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

```text
4 packets transmitted, 0 packets received, 100% packet loss
```

Nothing answers. (How to read `ping` is explained in “I can print, but no websites open”.)

### Why this matters

You now have a test that fails. After your fix, the same test should pass. That is how you know you fixed the problem the user had, and not something else.

## Check the PC’s own settings

A PC needs an address of its own and, to reach other networks, the address of a gateway. Look at both.

On USER_PC:

```
ip addr show eth0
ip route
```

### What you should see

```text
inet 192.168.10.100/24 scope global eth0
default via 192.168.10.1 dev eth0
192.168.10.0/24 dev eth0 scope link  src 192.168.10.100
```

The address is `192.168.10.100/24` and the default route points to `192.168.10.1`. Both are right, so the PC’s settings are not the problem. (These two commands are explained in “I can print, but no websites open”.)

### Why this matters

Start at the device with the symptom and work outwards. You have ruled out the PC, so the next suspect is the next device on the path: the switch.

## Find the PC’s port on the switch

Every cable from a device ends in one port on the switch. Find out which one belongs to USER_PC.

On SW1:

```
show interfaces status | include Port|Et0/
```

### How it works

- `interfaces status` asks a switch for one line per port.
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

A switch is configured the same way as the router in “I can’t reach the shared folder on the other side”, where the levels and saving are explained. The new part is the last setting:

- `switchport access vlan 10` says: this port carries one VLAN to one device, and that VLAN is 10.

### What you should see

The prompt returns to `SW1#`. The `%SYS-5-CONFIG_I` message may appear. It only notes that the configuration changed.

### Why this matters

You changed one setting on one port. Small changes are easy to check and easy to undo: the same commands with `99` would put it back.

## Prove that it’s fixed

Run the same test you started with.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

```text
64 bytes from 192.168.10.1: seq=0 ttl=255 time=3.829 ms
4 packets transmitted, 4 packets received, 0% packet loss
```

The gateway answers every message. The only thing you changed is the port’s VLAN, so that was the fault.

### Why this matters

The user cares that their PC works, not that the switch looks right. Test what they would notice.
