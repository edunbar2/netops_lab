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

You have a list of the missing items.

## Add the local administrator

Create the netops user with a secret, not a password, and turn on password encryption. Do this before you change remote access.

On ACCESS1:

```
show running-config | include username
```

### What you should see

The user is listed with a hashed secret.

## Set the management address

Configure Vlan99 and the default gateway, then ping DHCP_SERVER.

On ACCESS1:

```
show ip interface brief
ping 10.130.99.50
```

### What you should see

Vlan99 is up/up and the ping works.

## Allow only SSH

Generate the key, set SSH version 2, limit the VTY lines to SSH, and turn off the HTTP server.

On ACCESS1:

```
show ip ssh
show running-config | section line vty
```

### What you should see

SSH version 2 is enabled and the VTY lines accept only SSH.

## Protect the host ports

Use an interface range to add PortFast and BPDU Guard to the three host ports.

On ACCESS1:

```
show running-config | section interface
show spanning-tree summary
```

### What you should see

All three ports have both settings.

## Configure logging and NTP

Set the log host, the buffer and the NTP server, with Vlan99 as the source.

On ACCESS1:

```
show logging
show ntp associations
```

### What you should see

The log host and NTP server are listed.

## Test from the network and save evidence

From DHCP_SERVER, test ports 22 and 23 on 10.130.99.2. Then run the commands on ACCESS1 and save their output in a text file as your evidence.

On DHCP_SERVER:

```
nc -vz 10.130.99.2 22
nc -vz 10.130.99.2 23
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

Port 22 is open and port 23 is refused.
