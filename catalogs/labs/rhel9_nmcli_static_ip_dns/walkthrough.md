# RHEL9 Guided Build: nmcli Static IP and DNS Baseline

## Find the active profile

List the devices and profiles. The profile name and the interface name are different things, and nmcli edits profiles.

On RHEL9_SRV:

```
nmcli device status
nmcli connection show
```

### What you should see

You can see the interface `eth0`, which is running the profile `System eth0`. `LAB-RHEL9_SRV` is a saved profile that is not active on any device yet (its `DEVICE` is `--`). The steps below make it the profile for `eth0`.

## Look at the current settings

Check how the profile gets its address.

On RHEL9_SRV:

```
nmcli -f ipv4 connection show LAB-RHEL9_SRV
ip -4 addr
```

### What you should see

The method is auto and the interface has no IPv4 address in the lab network.

## Set the address and gateway

Change the profile with nmcli connection modify, which needs sudo. Set the address and the gateway in the same command as the manual method, because manual is refused without an address.

On RHEL9_SRV:

```
nmcli -f ipv4 connection show LAB-RHEL9_SRV
```

### Commands to enter

The manual method stops the profile from asking DHCP for an address.

On RHEL9_SRV:

```
sudo nmcli connection modify LAB-RHEL9_SRV ipv4.method manual ipv4.addresses 10.150.50.20/24 ipv4.gateway 10.150.50.1
```

### What you should see

The profile shows the manual method, the address and the gateway.

## Set DNS

Add the DNS server and the search domain, and ignore automatic DNS. This needs sudo too.

On RHEL9_SRV:

```
nmcli -f ipv4.dns,ipv4.dns-search,ipv4.ignore-auto-dns connection show LAB-RHEL9_SRV
```

### Commands to enter

Without the last setting, a DHCP server could add its own DNS servers again.

On RHEL9_SRV:

```
sudo nmcli connection modify LAB-RHEL9_SRV ipv4.dns 10.150.50.1 ipv4.dns-search lab.local ipv4.ignore-auto-dns yes
```

### What you should see

All three settings are in the profile.

## Activate the profile

Bring the profile up again. Saved changes do not reach the interface until you do.

On RHEL9_SRV:

```
sudo nmcli connection up LAB-RHEL9_SRV
ip -4 addr
ip route
```

### What you should see

The address and default route are active.

## Test the network and DNS

Ping the gateway, then look up a lab name.

On RHEL9_SRV:

```
ping -c 3 10.150.50.1
getent hosts collector.lab.local
cat /etc/resolv.conf
```

### What you should see

The gateway answers and the name resolves to 10.150.50.50.

## Prove that it persists

Restart NetworkManager, or reboot, and check again.

On RHEL9_SRV:

```
sudo systemctl restart NetworkManager
ip -4 addr
getent hosts client.lab.local
```

### What you should see

The settings are unchanged.
