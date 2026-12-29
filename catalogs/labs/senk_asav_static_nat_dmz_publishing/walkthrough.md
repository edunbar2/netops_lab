# SENK Guided Build: ASAv Static NAT for DMZ Publishing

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

The commands on ASAV1 work after enable. If its prompt ends in >, send enable and admin first. admin is the enable password.

On OUTSIDE_CLIENT:

```
nc -vz -w 3 203.0.113.100 443
```

On ASAV1:

```
enable
admin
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

### Commands to enter

A static rule gives the server one fixed outside address, so that outside machines can reach it. The first time you enter configuration mode, ASAV1 may ask about anonymous error reporting. Type N and press Enter before you send the second box.

On ASAV1:

```
configure terminal
```

On ASAV1:

```
object network DMZ_WEB
host 10.80.30.100
nat (dmz,outside) static 203.0.113.100
end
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

### Commands to enter

The access list sees the real address of the server, not the published one. It allows TCP port 443 and nothing else.

On ASAV1:

```
configure terminal
access-list OUTSIDE_IN extended permit tcp any host 10.80.30.100 eq 443
end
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
