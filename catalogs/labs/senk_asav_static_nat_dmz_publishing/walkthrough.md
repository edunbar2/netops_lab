# SENK Guided Build: ASAv Static NAT for DMZ Publishing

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
object network INSIDE_NET
 subnet 10.80.0.0 255.255.0.0
 nat (inside,outside) dynamic interface
access-list OUTSIDE_IN extended permit icmp any any
access-group OUTSIDE_IN in interface outside
end
write memory
show interface ip brief
```

### What you should see

The three configured interfaces are up with their addresses.

## Start a test service

On DMZ_WEB, start a listener on port 443. With -e, it hands each connection to a small command, so it keeps running in the background and accepts more than one test. Make sure that it runs before you test the firewall.

On DMZ_WEB:

```
nc -lk -p 443 -e cat &
netstat -ltn
```

### What you should see

DMZ_WEB listens on port 443.

## See the failure

Try the published address from OUTSIDE_CLIENT, and check which rules exist on ASAV1.

On OUTSIDE_CLIENT:

```
nc -vz -w 3 203.0.113.100 443
```

On ASAV1:

```
show run nat
show access-list OUTSIDE_IN
```

### What you should see

The connection fails, and neither a static rule nor an HTTPS rule exists.

## Publish the server

Create DMZ_WEB with the real host address and add the static NAT line for 203.0.113.100.

On ASAV1:

```
show run nat
show xlate
```

### What you should see

show xlate lists the static mapping.

## See that NAT alone is not enough

Run packet-tracer for port 443. The translation works, but the access rule phase still drops the packet.

On ASAV1:

```
packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443
```

### What you should see

The un-NAT phase succeeds and the result is drop.

## Permit HTTPS

Add the rule for TCP 443 to OUTSIDE_IN, with the real address of the server as the destination.

On ASAV1:

```
show access-list OUTSIDE_IN
```

### What you should see

The list shows the HTTPS rule for host 10.80.30.100.

## Test allowed and blocked traffic

From OUTSIDE_CLIENT, test port 443 and then port 22. Check the hit counts.

On OUTSIDE_CLIENT:

```
nc -vz -w 3 203.0.113.100 443
nc -vz -w 3 203.0.113.100 22
```

On ASAV1:

```
show access-list OUTSIDE_IN
```

### What you should see

Port 443 opens, port 22 does not, and the HTTPS rule counts hits.
