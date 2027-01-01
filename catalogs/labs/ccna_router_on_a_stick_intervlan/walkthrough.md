# CCNA Guided Build: Router-on-a-Stick Inter-VLAN Routing

## Find the router uplink

Use the topology to find the SW1 port that faces R1, and check that neither side carries VLANs yet.

On SW1:

```
show interfaces trunk
```

On R1:

```
show ip interface brief
```

### What you should see

The topology shows SW1 Ethernet0/0 connected to R1 Ethernet0/0. The trunk list on SW1 is empty.

## Create the VLANs

Create VLANs 10, 20 and 99 on SW1 with the names in the requirements.

On SW1:

```
show vlan brief
```

### Commands to enter

A VLAN has to exist on the switch before a port can carry it.

On SW1:

```
configure terminal
vlan 10
name USERS
vlan 20
name VOICE
vlan 99
name MGMT
end
```

### What you should see

All three VLANs are active.

## Build the trunk

On SW1 Ethernet0/0, set dot1q encapsulation, set trunk mode, and allow only VLANs 10, 20 and 99. The port can take up to a minute to come up again, and until then the trunk list is empty.

On SW1:

```
show interfaces trunk
```

### Commands to enter

One cable to R1 carries all three VLANs, each frame tagged with its VLAN number.

On SW1:

```
configure terminal
interface Ethernet0/0
switchport trunk encapsulation dot1q
switchport mode trunk
switchport trunk allowed vlan 10,20,99
end
<!-- wait 60 -->
```

### What you should see

Ethernet0/0 is trunking with 10,20,99 allowed.

## Create the R1 subinterfaces

For each VLAN, create the subinterface, set the dot1Q encapsulation first, then add the gateway address. IOS rejects the address if the encapsulation is missing.

On R1:

```
show ip interface brief
show running-config interface Ethernet0/0.10
```

### Commands to enter

Each subinterface is the gateway of one VLAN. The encapsulation line says which tag it listens for.

On R1:

```
configure terminal
interface Ethernet0/0.10
encapsulation dot1Q 10
ip address 192.168.10.1 255.255.255.0
interface Ethernet0/0.20
encapsulation dot1Q 20
ip address 192.168.20.1 255.255.255.0
interface Ethernet0/0.99
encapsulation dot1Q 99
ip address 192.168.99.1 255.255.255.0
end
```

### What you should see

All three subinterfaces are up/up with the right addresses.

## Assign the host ports

Put Ethernet0/1 in access VLAN 10 with voice VLAN 20, and Ethernet0/2 in VLAN 99. Enable PortFast on both.

On SW1:

```
show vlan brief
```

### Commands to enter

Each host port joins its VLAN. PortFast lets the port forward at once, which is safe where only an end device is connected. Set it first, so that the VLAN change doesn’t make the port wait.

On SW1:

```
configure terminal
interface Ethernet0/1
spanning-tree portfast
switchport access vlan 10
switchport voice vlan 20
interface Ethernet0/2
spanning-tree portfast
switchport access vlan 99
end
<!-- wait 60 -->
```

### What you should see

Ethernet0/1 is in VLANs 10 and 20, and Ethernet0/2 is in VLAN 99.

## Test each gateway

Wait about a minute after the last change, so that spanning tree opens the ports. Then ping the local gateway from each PC before you test between VLANs.

On USER_PC:

```
ping -c 4 192.168.10.1
```

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

### What you should see

Each PC reaches its own gateway.

## Test between VLANs

Ping MGMT_PC from USER_PC, then check the connected routes on R1.

On USER_PC:

```
ping -c 4 192.168.99.100
```

On R1:

```
show ip route connected
```

### What you should see

The ping succeeds and R1 lists all three subnets as connected.
