# CCNA Guided Build: Router-on-a-Stick Inter-VLAN Routing

## Find the router uplink

Check the network diagram to find the SW1 port facing R1, and confirm that neither side carries VLANs yet.

On SW1:

```
show interfaces trunk
```

On R1:

```
show ip interface brief
```

### What you should see

You can confirm that SW1 Ethernet0/0 connects to R1 Ethernet0/0, and that no trunk is listed yet.

## Create the VLANs

Create VLANs 10, 20, and 99 on SW1 using the names from the lab requirements.

On SW1:

```
show vlan brief
```

### What you should see

All three VLANs are listed as active.

## Build the trunk

On SW1 Ethernet0/0, set dot1q encapsulation, enable trunk mode, and allow only VLANs 10, 20, and 99. The port can take up to a minute to come up again, and until then the trunk list is empty.

On SW1:

```
show interfaces trunk
```

### What you should see

Ethernet0/0 shows a status of trunking with 10,20,99 allowed.

## Create the R1 subinterfaces

For each VLAN, create the subinterface, set the dot1Q encapsulation first, and then add the gateway address. Cisco IOS rejects the address if the encapsulation is missing.

On R1:

```
show ip interface brief
show running-config interface Ethernet0/0.10
```

### What you should see

All three subinterfaces are up/up with their assigned gateway addresses.

## Assign the host ports

Put Ethernet0/1 in access VLAN 10 with voice VLAN 20, and place Ethernet0/2 in VLAN 99. Enable PortFast on both ports so host connections come up immediately.

On SW1:

```
show vlan brief
```

### What you should see

Ethernet0/1 is assigned to VLANs 10 and 20, and Ethernet0/2 is in VLAN 99.

## Test each gateway

Wait about a minute after the last change so that spanning tree finishes opening the ports. Ping the local gateway from each PC first before testing traffic between VLANs.

On USER_PC:

```
ping -c 4 192.168.10.1
```

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

### What you should see

Each PC successfully reaches its own gateway.

## Test between VLANs

Test inter-VLAN routing by pinging MGMT_PC from USER_PC, then confirm the connected routes on R1.

On USER_PC:

```
ping -c 4 192.168.99.100
```

On R1:

```
show ip route connected
```

### What you should see

The inter-VLAN ping succeeds, and R1 lists all three subnets as connected.
