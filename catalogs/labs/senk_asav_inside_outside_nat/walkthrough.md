# SENK Guided Build: ASAv Inside-Outside Dynamic NAT Baseline

## Set up ASAV1

ASAV1 starts empty. Open its console, which is a graphical window where pasting may not work. Type enable (if it asks for a new password, choose one), then configure terminal. Answer N if it asks about anonymous error reporting. Then type the starting configuration below.

On ASAV1:

```
hostname ASAV1
interface GigabitEthernet0/1
 nameif outside
 security-level 0
 ip address 203.0.113.2 255.255.255.252
 no shutdown
interface GigabitEthernet0/2
 nameif inside
 security-level 100
 ip address 10.80.254.2 255.255.255.252
 no shutdown
interface GigabitEthernet0/3
 nameif dmz
 security-level 50
 ip address 10.80.30.1 255.255.255.0
 no shutdown
route outside 0.0.0.0 0.0.0.0 203.0.113.1
route inside 10.80.0.0 255.255.0.0 10.80.254.1
object network DMZ_WEB
 host 10.80.30.100
 nat (dmz,outside) static 203.0.113.100
access-list OUTSIDE_IN extended permit tcp any host 10.80.30.100 eq 443
access-list OUTSIDE_IN extended permit icmp any any
access-group OUTSIDE_IN in interface outside
end
write memory
show interface ip brief
```

### What you should see

The three configured interfaces are up with their addresses.

## Confirm the interfaces

Check names, security levels and addresses on ASAV1, and ping both neighbors.

On ASAV1:

```
show nameif
show interface ip brief
ping 10.80.254.1
ping 203.0.113.1
```

### What you should see

Inside and outside have the right roles and both neighbors answer.

## See the failure

Ping 198.51.100.100 from USER_PC. The request reaches the outside with its private source address, and INET_R has no route for the reply.

On USER_PC:

```
ping -c 4 198.51.100.100
```

On ASAV1:

```
show run nat
show xlate
```

### What you should see

The ping fails, and no NAT rule covers the inside network.

## Create the object

Create the network object INSIDE_NET with subnet 10.80.0.0 255.255.0.0.

On ASAV1:

```
show run object
```

### What you should see

The object shows the right subnet and mask.

## Add dynamic PAT

Inside the object, translate from inside to outside with the interface address.

On ASAV1:

```
show run nat
show nat
```

### What you should see

The dynamic rule is listed under INSIDE_NET.

## Test with real traffic

Start a continuous ping from USER_PC and read the tables on ASAV1 while it runs. ICMP entries expire quickly. Stop the ping with Ctrl+C.

On USER_PC:

```
ping 198.51.100.100
```

On ASAV1:

```
show xlate
show conn
```

### What you should see

The ping works and a translation to 203.0.113.2 is listed.

## Trace the packet path

Run packet-tracer for the same flow and read each phase.

On ASAV1:

```
packet-tracer input inside icmp 10.80.10.100 8 0 198.51.100.100
```

### What you should see

The NAT phase names INSIDE_NET and the result is allow.
