# NT Guided Build: Campus Switch Golden Baseline Configuration

## Compare the switch with the baseline

Go through the requirements and mark which ones ACCESS1 already meets.

On ACCESS1:

```
show running-config
show ip interface brief
show ip ssh
```

### What you should see

Look for what is missing: no `Vlan99` management address in `show ip interface brief`, SSH disabled in `show ip ssh`, and no `netops` user, `ip default-gateway`, `logging`, `ntp`, or PortFast/BPDU Guard settings in `show running-config`. Notice that `ip domain name lab.local` is already configured, which SSH will need in a later step.

## Add the local administrator

Create the netops user with privilege 15 and a secret, not a password, and turn on password encryption. Do this before you change remote access.

On ACCESS1:

```
show running-config | include username
```

### Commands to enter

A secret is stored as a hash. `service password-encryption` obscures any plain-text passwords elsewhere in the configuration using weak reversible encryption, without changing `secret`. The password here is for this lab only.

On ACCESS1:

```
configure terminal
username netops privilege 15 secret LAB-ONLY-netops1
service password-encryption
end
```

### What you should see

The user is listed with a hashed secret.

## Set the management address

Configure Vlan99 and the default gateway, then ping DHCP_SERVER. The first ping can lose a packet or two.

On ACCESS1:

```
show ip interface brief
ping 10.130.99.50
```

### Commands to enter

A switch needs an address of its own and a gateway to be managed from the network.

On ACCESS1:

```
configure terminal
interface Vlan99
description management
ip address 10.130.99.2 255.255.255.0
no shutdown
exit
ip default-gateway 10.130.99.1
end
```

### What you should see

Vlan99 is up/up and the ping works.

## Allow only SSH

Generate the key, set SSH version 2, limit the VTY lines to SSH with a 10 minute idle timeout (`exec-timeout 10 0`), and turn off the HTTP server. `ACCESS1` already has `ip domain name lab.local` set, so key generation works straight away.

On ACCESS1:

```
show ip ssh
show running-config | section line vty
```

### Commands to enter

Telnet and HTTP send passwords as plain text. Wait until the key is made before you send the second box.

On ACCESS1:

```
configure terminal
crypto key generate rsa modulus 2048
end
```

On ACCESS1:

```
configure terminal
ip ssh version 2
no ip http server
line vty 0 4
login local
transport input ssh
exec-timeout 10 0
end
```

### What you should see

SSH version 2 is enabled and the VTY lines accept only SSH.

## Protect the host ports

Add PortFast and BPDU Guard to the three host ports: `Gi0/2` goes to `USER_PC`, `Gi0/3` to `DHCP_SERVER`, and `Gi1/0` to `PHONE`. Because the port to `PHONE` is a trunk, it needs `spanning-tree portfast trunk` instead of `spanning-tree portfast`.

On ACCESS1:

```
show running-config | section interface
show spanning-tree summary
```

### Commands to enter

PortFast opens these ports at once, and BPDU Guard shuts a port where a switch appears.

On ACCESS1:

```
configure terminal
interface GigabitEthernet0/2
spanning-tree portfast
spanning-tree bpduguard enable
interface GigabitEthernet0/3
spanning-tree portfast
spanning-tree bpduguard enable
interface GigabitEthernet1/0
spanning-tree portfast trunk
spanning-tree bpduguard enable
end
```

### What you should see

`show running-config | section interface` shows both settings on all three ports (`portfast trunk` on `Gi1/0`). `show spanning-tree summary` summarizes PortFast/BPDU Guard on the switch.

## Configure logging and NTP

Set the log host, the buffer (`64000` bytes at severity `informational` and higher, rather than the default `debugging`), and the NTP server, with `Vlan99` as the source so logs and NTP packets always use `10.130.99.2`. In this lab `DHCP_SERVER` (`10.130.99.50`) also acts as the NTP server, and does not run a syslog receiver, so you verify the logging settings on `ACCESS1`.

On ACCESS1:

```
show logging
show ntp associations
```

### Commands to enter

Logs that are kept elsewhere survive a reboot, and correct time lets you compare them.

On ACCESS1:

```
configure terminal
logging buffered 64000 informational
logging host 10.130.99.50
logging source-interface Vlan99
ntp server 10.130.99.50 source Vlan99
end
```

### What you should see

The log host and NTP server are listed. After about 15 minutes, an asterisk in front of the NTP server shows that ACCESS1 uses its time.

## Test SSH from the network

From `DHCP_SERVER` (which is a Cisco IOS router in this lab), open TCP port 22 on `10.130.99.2`. Using `telnet` with a port number tests whether SSH is listening without logging in.

On DHCP_SERVER:

```
telnet 10.130.99.2 22
```

### What you should see

Port 22 opens and answers with a line that starts with "SSH-2.0". The connection stays open. Leave it before the next step: click in the console of DHCP_SERVER, press Ctrl+Shift+6, then x. Type `disconnect` and press Enter, and press Enter again to confirm.

## Test Telnet and save evidence

Check that your first connection is closed, or the next command goes into it. From DHCP_SERVER, try port 23. Then run the commands on ACCESS1 and save their output in a text file as your evidence.

On DHCP_SERVER:

```
telnet 10.130.99.2 23
```

On ACCESS1:

```
show running-config
show ip interface brief
show ip ssh
show spanning-tree summary
show logging
```

### What you should see

Port 23 is refused. Save the `ACCESS1` outputs to a text file on your computer to confirm the completed baseline (`Vlan99` up/up, SSH version 2 enabled, PortFast/BPDU Guard on all three host ports, and logging pointed at `10.130.99.50`).
