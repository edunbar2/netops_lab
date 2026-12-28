# CCNA Guided Build: Standard vs Extended ACL Placement

## Record the open state

Before filtering any traffic, verify what works right now. From PC1, test ping and TCP ports 22 and 23 to the server. From PC2, connect to port 23 on DIST1.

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

All connections succeed, confirming that any later block comes from your access lists.

## Create the standard ACL

On DIST1 and DIST2, create standard access list MGMT_ONLY. Standard ACLs match only the source address, so permit 10.10.10.0/24 and end with a logged deny.

On DIST1, DIST2:

```
show access-lists
```

### What you should see

MGMT_ONLY displays one permit line followed by one logged deny line.

## Create the extended ACL

On DIST1 and DIST2, create extended access list USERS_A_TO_SERVER. Put the two permits first, the logged deny for the server next, and a permit for all other traffic last.

On DIST1, DIST2:

```
show access-lists
```

### What you should see

All four entries appear in that exact order.

## Apply both lists

Apply access-class to the VTY lines and an inbound access group on interface Vlan10. Configure both switches, because either one can act as the active gateway.

On DIST1, DIST2:

```
show ip interface Vlan10
show running-config | section line vty
```

### What you should see

Vlan10 confirms the inbound list and the VTY lines show the access class.

## Test the server policy

Repeat the tests from PC1. Ping and port 22 must work, while port 23 must fail.

On PC1:

```
ping -c 4 10.255.2.2
nc -vz 10.255.2.2 22
nc -vz 10.255.2.2 23
ping -c 4 10.255.1.1
```

### What you should see

Only the port 23 connection test fails.

## Test management access and check counters

From PC1, connect to port 23 on DIST1 at 10.10.10.2. From PC2, test connection to 10.10.20.2. Then inspect the match counters and the log on DIST1.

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

PC1 connects, PC2 is refused, and the matching ACL lines count each attempt.
