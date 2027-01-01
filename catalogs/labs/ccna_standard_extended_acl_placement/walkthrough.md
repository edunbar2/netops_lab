# CCNA Guided Build: Standard vs Extended ACL Placement

## Record the open state

Before you filter anything, see what works now. From PC1, test ICMP and TCP ports 22 and 23 to the server. From PC2, test port 23 on DIST1.

On PC1:

```
ping -c 4 10.255.2.2
nc -vz 10.255.2.2 22
nc -vz 10.255.2.2 23
```

On PC2:

```
nc -vz 10.10.20.2 23
```

### What you should see

Everything answers, so any later block comes from your access lists.

## Create the standard ACL

On DIST1 and DIST2, create MGMT_ONLY. A standard ACL matches only the source, so permit 10.10.10.0/24 and end with a logged deny.

On DIST1, DIST2:

```
show access-lists
```

### Commands to enter

Only the user network may manage the switches. The logged deny shows who else tried.

On DIST1, DIST2:

```
configure terminal
ip access-list standard MGMT_ONLY
permit 10.10.10.0 0.0.0.255
deny any log
end
```

### What you should see

MGMT_ONLY has one permit line and one logged deny line.

## Create the extended ACL

On DIST1 and DIST2, create USERS_A_TO_SERVER. Put the two permits first, the logged deny for the server next, and a permit for all other traffic last.

On DIST1, DIST2:

```
show access-lists
```

### Commands to enter

The first line that matches wins, so the permits come before the deny, and the permit for everything else comes last.

On DIST1, DIST2:

```
configure terminal
ip access-list extended USERS_A_TO_SERVER
permit icmp 10.10.10.0 0.0.0.255 host 10.255.2.2
permit tcp 10.10.10.0 0.0.0.255 host 10.255.2.2 eq 22
deny ip 10.10.10.0 0.0.0.255 host 10.255.2.2 log
permit ip any any
end
```

### What you should see

The four entries appear in that order.

## Apply both lists

Use access-class for the VTY lines and an inbound access group on interface Vlan10. Configure both switches, because either one can be the active gateway.

On DIST1, DIST2:

```
show ip interface Vlan10
show running-config | section line vty
```

### Commands to enter

A list does nothing until it is applied.

On DIST1, DIST2:

```
configure terminal
interface Vlan10
ip access-group USERS_A_TO_SERVER in
line vty 0 4
access-class MGMT_ONLY in
end
```

### What you should see

Vlan10 shows the inbound list and the VTY lines show the access class.

## Test the server policy

Repeat the PC1 tests. Ping and port 22 must work, and port 23 must fail.

On PC1:

```
ping -c 4 10.255.2.2
nc -vz 10.255.2.2 22
nc -vz 10.255.2.2 23
ping -c 4 10.255.1.1
```

### What you should see

Only the port 23 test fails. It prints `nc: 10.255.2.2 (10.255.2.2:23): Host is unreachable`, while port 22 prints `open`.

## Test management access and check counters

From PC1, test port 23 on DIST1 at 10.10.10.2. From PC2, use 10.10.20.2. Then read the counters and the log on DIST1.

On PC1:

```
nc -vz 10.10.10.2 23
```

On PC2:

```
nc -vz 10.10.20.2 23
```

On DIST1:

```
show access-lists
show logging
```

### What you should see

PC1 prints `10.10.10.2 (10.10.10.2:23) open`. PC2 prints nothing, because no connection is made, so that silence is the result. On DIST1, the `MGMT_ONLY` list shows `20 deny any log (1 match)`, and the matching lines count the attempts.
