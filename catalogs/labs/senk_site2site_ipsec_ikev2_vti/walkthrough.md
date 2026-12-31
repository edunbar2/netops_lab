# SENK Guided Build: Site-to-Site IPsec IKEv2 over VTI

## Test the underlay

Make sure that the two WAN addresses reach each other and that the two PCs do not. Right after the lab is built, the route to the other WAN address can be missing. If it is, wait a minute for BGP.

On COMPB_EDGE1:

```
<!-- wait 60 -->
ping 198.51.100.14
show ip route 198.51.100.14
```

On B_PC1:

```
ping -c 4 10.32.32.101
```

### What you should see

The WAN ping works and the PC ping fails.

## Configure IKEv2

On both routers, create the proposal and policy, a keyring entry for the peer address, and a profile that matches the peer address and uses pre-shared keys in both directions.

On COMPB_EDGE1, BRANCH2:

```
show crypto ikev2 proposal
show crypto ikev2 policy
show crypto ikev2 profile
```

### Commands to enter

IKEv2 is how the two routers prove who they are and agree on keys. Each one names the address of the other.

On COMPB_EDGE1:

```
configure terminal
crypto ikev2 proposal LAB-PROPOSAL
encryption aes-cbc-256
integrity sha256
group 14
exit
crypto ikev2 policy LAB-POLICY
proposal LAB-PROPOSAL
exit
crypto ikev2 keyring LAB-KEYRING
peer BRANCH2
address 198.51.100.14
pre-shared-key LAB-ONLY-PSK
exit
exit
crypto ikev2 profile LAB-IKEV2
match identity remote address 198.51.100.14 255.255.255.255
identity local address 198.51.100.10
authentication remote pre-share
authentication local pre-share
keyring local LAB-KEYRING
end
```

On BRANCH2:

```
configure terminal
crypto ikev2 proposal LAB-PROPOSAL
encryption aes-cbc-256
integrity sha256
group 14
exit
crypto ikev2 policy LAB-POLICY
proposal LAB-PROPOSAL
exit
crypto ikev2 keyring LAB-KEYRING
peer COMPB
address 198.51.100.10
pre-shared-key LAB-ONLY-PSK
exit
exit
crypto ikev2 profile LAB-IKEV2
match identity remote address 198.51.100.10 255.255.255.255
identity local address 198.51.100.14
authentication remote pre-share
authentication local pre-share
keyring local LAB-KEYRING
end
```

### What you should see

Both routers show the same proposal, and each profile names the other router.

## Configure IPsec

Create the transform set, and an IPsec profile that uses it together with the IKEv2 profile.

On COMPB_EDGE1, BRANCH2:

```
show crypto ipsec transform-set
show crypto ipsec profile
```

### Commands to enter

The transform set says how the traffic is encrypted and checked.

On COMPB_EDGE1, BRANCH2:

```
configure terminal
crypto ipsec transform-set LAB-TS esp-aes 256 esp-sha256-hmac
mode tunnel
exit
crypto ipsec profile LAB-IPSEC
set transform-set LAB-TS
set ikev2-profile LAB-IKEV2
end
```

### What you should see

Both routers show the same transform set.

## Create the tunnel interfaces

Create Tunnel0 on each router with its address, source, destination, IPsec tunnel mode and tunnel protection. Wait about 30 seconds before you check. The first ping can lose a packet.

On COMPB_EDGE1:

```
show interfaces Tunnel0
show crypto ikev2 sa
ping 172.16.0.2
```

On BRANCH2:

```
show interfaces Tunnel0
show crypto ikev2 sa
ping 172.16.0.1
```

### Commands to enter

A tunnel interface is encrypted as a whole, so routing decides what goes into it.

On COMPB_EDGE1:

```
configure terminal
interface Tunnel0
ip address 172.16.0.1 255.255.255.252
tunnel source Ethernet0/0
tunnel mode ipsec ipv4
tunnel destination 198.51.100.14
tunnel protection ipsec profile LAB-IPSEC
end
```

On BRANCH2:

```
configure terminal
interface Tunnel0
ip address 172.16.0.2 255.255.255.252
tunnel source Ethernet0/0
tunnel mode ipsec ipv4
tunnel destination 198.51.100.10
tunnel protection ipsec profile LAB-IPSEC
end
<!-- wait 30 -->
```

### What you should see

Tunnel0 is up/up on both routers and the IKEv2 SA is READY.

## Route the LANs through the tunnel

Add a static route for the remote LAN through Tunnel0 on each router. With a VTI, routing decides what is encrypted.

On COMPB_EDGE1, BRANCH2:

```
show ip route static
```

### Commands to enter

Each router sends the other office’s network into the tunnel.

On COMPB_EDGE1:

```
configure terminal
ip route 10.32.32.0 255.255.255.0 Tunnel0
end
```

On BRANCH2:

```
configure terminal
ip route 10.20.20.0 255.255.255.0 Tunnel0
end
```

### What you should see

Each router has the remote LAN through Tunnel0.

## Prove that traffic is encrypted

Note the IPsec counters, ping BR2_PC from B_PC1, and check the counters again.

On COMPB_EDGE1, BRANCH2:

```
show crypto ipsec sa
```

On B_PC1:

```
ping -c 4 10.32.32.101
```

On COMPB_EDGE1, BRANCH2:

```
show crypto ipsec sa
```

### What you should see

The ping works and the counters increase by the number of packets sent.
