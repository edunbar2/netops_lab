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

`inside` is `10.80.254.2/30` (security level `100`, neighbor `EDGE1` at `10.80.254.1`), `outside` is `203.0.113.2/30` (security level `0`, neighbor `INET_R` at `203.0.113.1`), and both neighbors answer.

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

The ping fails. `show run nat` may still list the existing `DMZ_WEB` rule, but no NAT rule covers the inside network, and `show xlate` (active address translations) is empty.

## Create the object

Create the network object `INSIDE_NET` with subnet `10.80.0.0 255.255.0.0` (ASA uses a normal subnet mask for `/16`, not a wildcard mask).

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

The `INSIDE_NET` object shows the right subnet and mask (alongside the existing `DMZ_WEB` object).

## Add dynamic PAT

Inside the object, translate from `inside` to `outside` with the `outside` interface address (`dynamic interface` enables dynamic PAT, sharing `203.0.113.2`).

On ASAV1:

```
show run nat
show nat
```

### How it works

In `nat (inside,outside)`, the real (source) interface comes first and the mapped (destination) interface comes second. `show run nat` displays the configuration, while `show nat` displays rule order and hit counters (which stay at `0` until traffic runs in the next step).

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

Start a continuous ping from `USER_PC` (no `-c`, so it runs until you stop it with `Ctrl+C`) and read the tables on `ASAV1` while it runs. ICMP entries expire quickly. `show conn` shows the active connection (state) table.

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

Run `packet-tracer` for the same flow and read each phase.

On ASAV1:

```
packet-tracer input inside icmp 10.80.10.100 8 0 198.51.100.100
```

### How it works

`input inside` simulates a packet arriving on the `inside` interface, `icmp` is the protocol, `10.80.10.100` is the source IP, `8 0` is ICMP type 8 code 0 (an echo request, or ping), and `198.51.100.100` is the destination IP.

### What you should see

The NAT phase names INSIDE_NET and the result is allow.
