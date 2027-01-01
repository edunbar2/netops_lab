# SENK Guided Build: ASAv Inside-Outside Dynamic NAT Baseline

## Confirm the interfaces

Check interface names, security levels, and IP addresses on `ASAV1`, then ping both directly connected neighbors before changing NAT.

The commands below need privileged EXEC mode (a prompt ending in `#`). If `ASAV1`’s prompt ends in `>`, send `enable` and then `admin` first (`admin` is the enable password in this lab). If it already ends in `#`, skip straight to the second box.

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

Ping `OUTSIDE_CLIENT` (`198.51.100.100`) from `USER_PC`. Because `ASAV1` has no NAT rule for the inside network, the packet leaves with `USER_PC`’s private source address (`10.80.10.100`), and `INET_R` has no route back for the reply.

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

The ping fails (100% packet loss). `show run nat` may still list the existing `DMZ_WEB` rule, but no NAT rule covers the inside network, and `show xlate` (active address translations) shows only the static DMZ_WEB entry, `NAT from dmz:10.80.30.100 to outside:203.0.113.100`, with nothing for the inside network.

## Create the object

Create the network object `INSIDE_NET` with subnet `10.80.0.0 255.255.0.0`. Unlike Cisco IOS access lists and OSPF, Cisco ASA uses a normal subnet mask for `/16`, not a wildcard mask. Then inspect with `show run object`.

On ASAV1:

```
show run object
```

### Commands to enter

The object is a name for the inside network so a rule can point to it. The first box enters configuration mode; if `ASAV1` asks about anonymous error reporting, type `N` and press Enter before you send the second box.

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

Inside `INSIDE_NET`, add a rule translating from `inside` to `outside` with the `outside` interface address (`dynamic interface` enables dynamic PAT, sharing `203.0.113.2`). Adding `nat` inside a network object is called Object NAT (Auto NAT). Check with `show run nat` and `show nat`.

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

The dynamic rule is listed under `INSIDE_NET` in `show run nat`, and appears in `show nat` with `0` hits until traffic runs in the next step.

## Test with real traffic

Send four pings from `USER_PC`, then check `show xlate` and `show conn` on `ASAV1` right away, because ICMP entries expire soon after the pings stop. `show conn` shows the active connection (state) table.

On USER_PC:

```
ping -c 4 198.51.100.100
```

On ASAV1:

```
show xlate
show conn
```

### What you should see

The ping receives replies, and `ASAV1` shows an active translation from `10.80.10.100` to `203.0.113.2` along with the matching connection entry.

## Trace the packet path

Run `packet-tracer` on `ASAV1` for the same ping flow and read each decision phase (route lookup, access list, NAT, and inspection) without sending live traffic.

On ASAV1:

```
packet-tracer input inside icmp 10.80.10.100 8 0 198.51.100.100
```

### How it works

`input inside` simulates a packet arriving on the `inside` interface, `icmp` is the protocol, `10.80.10.100` is the source IP, `8 0` is ICMP type 8 code 0 (an echo request, or ping), and `198.51.100.100` is the destination IP.

### What you should see

The NAT phase names `INSIDE_NET` (translating `10.80.10.100` to `203.0.113.2`) and the result is `allow`.
