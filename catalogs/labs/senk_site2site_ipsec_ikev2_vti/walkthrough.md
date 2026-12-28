# SENK Guided Build: Site-to-Site IPsec IKEv2 over VTI

## Test the underlay

Make sure that the two WAN addresses reach each other and that the two PCs do not. Right after the lab is built, the route to the other WAN address can be missing. If it is, wait a minute for BGP.

On COMPB_EDGE1:

```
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

### What you should see

Both routers show the same proposal, and each profile names the other router.

## Configure IPsec

Create the transform set, and an IPsec profile that uses it together with the IKEv2 profile.

On COMPB_EDGE1, BRANCH2:

```
show crypto ipsec transform-set
show crypto ipsec profile
```

### What you should see

Both routers show the same transform set.

## Create the tunnel interfaces

Create Tunnel0 on each router with its address, source, destination, IPsec tunnel mode and tunnel protection.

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

### What you should see

Tunnel0 is up/up on both routers and the IKEv2 SA is READY.

## Route the LANs through the tunnel

Add a static route for the remote LAN through Tunnel0 on each router. With a VTI, routing decides what is encrypted.

On COMPB_EDGE1, BRANCH2:

```
show ip route static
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
