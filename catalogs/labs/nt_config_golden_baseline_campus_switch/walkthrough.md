# NT Guided Build: Campus Switch Golden Baseline Configuration

## Compare the switch with the baseline

Compare `ACCESS1` against the baseline requirements for this lab and note which ones it already meets and which are missing.

On ACCESS1:

```
show running-config
show ip interface brief
show ip ssh
```

### What you should see

Look for what is missing: no `Vlan99` management address in `show ip interface brief`, SSH disabled in `show ip ssh`, and no `netops` user, `ip default-gateway`, `logging`, `ntp`, or PortFast/BPDU Guard settings in `show running-config`. Notice that `ip domain name lab.local` is already configured, which SSH will need in a later step.

## Add the local administrator

Create the local `netops` user with privilege `15` and a `secret` (not `password`), and turn on password encryption. Always create the admin account *before* you lock down remote access, so you cannot lock yourself out.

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

Configure the `Vlan99` management interface (`10.130.99.2/24`, description `management`) and bring it up with `no shutdown`. A Layer 2 switch does not route between VLANs, so set `ip default-gateway 10.130.99.1` so `ACCESS1` can be managed from other subnets. Then ping `DHCP_SERVER` (`10.130.99.50`). The first ping can lose a packet or two while ARP finishes.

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

Generate a 2048-bit RSA key, turn on SSH version 2, turn off the HTTP server (`no ip http server`), and limit VTY lines `0 4` to local login and SSH with a 10-minute idle timeout (`exec-timeout 10 0`). `ACCESS1` already has `ip domain name lab.local` set, so key generation works straight away.

On ACCESS1:

```
show ip ssh
show running-config | section line vty
```

### Commands to enter

Telnet and HTTP send passwords as plain text. Wait until key generation finishes and the prompt returns to `ACCESS1#` before you send the second box.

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

Add PortFast and BPDU Guard to the three host ports: `Gi0/2` goes to `USER_PC`, `Gi0/3` to `DHCP_SERVER`, and `Gi1/0` to `PHONE`. Because `Gi1/0` is a trunk carrying data and voice VLANs to `PHONE`, plain `spanning-tree portfast` does not apply there; use `spanning-tree portfast trunk`.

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

`show running-config | section interface` confirms both settings on all three ports (`spanning-tree portfast edge` on `Gi0/2` and `Gi0/3`, `spanning-tree portfast edge trunk` on `Gi1/0`, and `spanning-tree bpduguard enable` on all three). In `show spanning-tree summary`, the PortFast Default and BPDU Guard lines still read as disabled — that is expected, because that command shows switch-wide defaults, not per-port settings.

## Configure logging and NTP

Set the log buffer (`64000` bytes at severity `informational` — level 6 — and more severe, rather than the default `debugging`), point syslog to `10.130.99.50`, and point NTP to `10.130.99.50`. Use `Vlan99` as the source interface for both so log and NTP packets always use `10.130.99.2`. In this lab `DHCP_SERVER` (`10.130.99.50`) also acts as the NTP server, and does not run a syslog receiver, so you verify the logging settings on `ACCESS1`.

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

The log host (`10.130.99.50`) and NTP server (`10.130.99.50`) are listed. NTP can take up to 15 minutes to sync; once it does, an asterisk (`*`) appears in front of `10.130.99.50` in `show ntp associations`, so don’t worry if it is not synced yet.

## Test SSH from the network

From `DHCP_SERVER` (which is a Cisco IOS router in this lab, not a Linux server), open TCP port `22` on `10.130.99.2`. Using `telnet` with a port number tests whether SSH is listening without logging in.

On DHCP_SERVER:

```
telnet 10.130.99.2 22
```

### What you should see

Port `22` opens and answers with a line that starts with “SSH-2.0”. The connection stays open until you escape back to `DHCP_SERVER`: click in `DHCP_SERVER`’s console, press `Ctrl+Shift+6`, release those keys, then press `x`. When `DHCP_SERVER#` returns, type `disconnect` and press Enter, then press Enter again to confirm.

## Test Telnet and save evidence

Check that your first connection is closed, or the next command goes into it. From `DHCP_SERVER`, try port `23` to confirm Telnet is refused. Then run the commands on `ACCESS1` and save their output in a text file as your evidence.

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

Port `23` is refused. Save the `ACCESS1` outputs to a text file on your computer to confirm the completed baseline (`Vlan99` up/up, SSH version 2 enabled, PortFast/BPDU Guard on all three host ports in `show running-config`, and logging pointed at `10.130.99.50`). Remember that `show spanning-tree summary` still shows the switch-wide defaults as disabled, since you configured PortFast and BPDU Guard per port.

### Why this matters

Saving a verified baseline gives you a clean reference to compare against after future changes, matching the workflow from “Planning a change you can undo”.
