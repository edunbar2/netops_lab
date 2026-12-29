# SENK Guided Build: ASAv Inside-Outside Dynamic NAT Baseline

## Confirm the interfaces

Check names, security levels and addresses on ASAV1, and ping both neighbors.

The commands on ASAV1 work after enable. If its prompt ends in >, send enable and admin first. admin is the enable password.

On ASAV1:

```
enable
admin
```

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

### Commands to enter

The object is a name for the inside network, so that a rule can point to it. The first time you enter configuration mode, ASAV1 may ask about anonymous error reporting. Type N and press Enter before you send the second box.

On ASAV1:

```
configure terminal
```

On ASAV1:

```
object network INSIDE_NET
subnet 10.80.0.0 255.255.0.0
end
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

### Commands to enter

This rule changes the source address of all inside machines to the outside address of ASAV1. Ports keep their connections apart.

On ASAV1:

```
configure terminal
object network INSIDE_NET
nat (inside,outside) dynamic interface
end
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
