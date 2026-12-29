# RHEL9 Guided Build: VLAN Subinterfaces with nmcli

## Find the parent interface

Look up the Ethernet interface behind LAB-RHEL9_SRV. The switch port already carries VLANs 60 and 70 as tagged VLANs.

On RHEL9_SRV:

```
nmcli device status
ip route
```

### What you should see

You can see the parent interface name and the current default route.

## Create the VLAN 60 profile

Use nmcli connection add with type vlan. Give the profile name, interface name, parent, VLAN ID and static address, and set ipv4.never-default to yes.

On RHEL9_SRV:

```
nmcli connection show VLAN60
ip -d link show type vlan
```

### Commands to enter

The first line stores the name of the parent interface, so that you don’t have to type it.

On RHEL9_SRV:

```
PARENT=$(nmcli -g connection.interface-name connection show LAB-RHEL9_SRV)
sudo nmcli connection add type vlan con-name VLAN60 ifname "$PARENT.60" dev "$PARENT" id 60 ipv4.method manual ipv4.addresses 10.150.60.20/24 ipv4.never-default yes
```

### What you should see

The interface exists with VLAN ID 60.

## Test VLAN 60

Bring the profile up and ping the gateway in that VLAN.

On RHEL9_SRV:

```
ping -c 3 10.150.60.1
```

### Commands to enter

Saved settings reach the interface when the profile is brought up.

On RHEL9_SRV:

```
sudo nmcli connection up VLAN60
```

### What you should see

The gateway answers.

## Create the VLAN 70 profile

Repeat the steps for VLAN 70 and add the route to 10.150.170.0/24 through 10.150.70.1.

On RHEL9_SRV:

```
nmcli connection show VLAN70
ip route
```

### Commands to enter

The route is saved in the profile, so it comes back with the connection.

On RHEL9_SRV:

```
PARENT=$(nmcli -g connection.interface-name connection show LAB-RHEL9_SRV)
sudo nmcli connection add type vlan con-name VLAN70 ifname "$PARENT.70" dev "$PARENT" id 70 ipv4.method manual ipv4.addresses 10.150.70.20/24 ipv4.never-default yes ipv4.routes "10.150.170.0/24 10.150.70.1"
sudo nmcli connection up VLAN70
```

### What you should see

The VLAN 70 address and the route are listed.

## Check the paths

Ping the gateway and the remote network, and check which interface the kernel picks.

On RHEL9_SRV:

```
ping -c 3 10.150.70.1
ping -c 3 10.150.170.1
ip route get 10.150.170.1
```

### What you should see

The remote network is reached through the VLAN 70 interface.

## Prove that it persists

Restart NetworkManager and check all three connections again.

On RHEL9_SRV:

```
sudo systemctl restart NetworkManager
nmcli connection show --active
ip route
```

### What you should see

All profiles are active and there is one default route.
