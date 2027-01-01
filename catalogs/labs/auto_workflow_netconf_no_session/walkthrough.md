# “My script can’t connect to the router”

## See the problem for yourself

Compare SSH (port `22`) and NETCONF (port `830`) from `AUTO_WS` to `EDGE1` (`10.160.99.1`).

On AUTO_WS:

```
nc -zvv -w 3 10.160.99.1 22; echo exit=$?
nc -zvv -w 3 10.160.99.1 830; echo exit=$?
```

### How it works

(`nc -zvv -w 3 ...; echo exit=$?` is explained in “Logging in to AUTO_R1 works, but my tool can’t connect”.)

Pay attention to the error text for port `830`. When a service is simply turned off, `nc` usually reports `Connection refused`. When an access list rejects the connection, the router sends back an ICMP unreachable message, and `nc` reports `Host is unreachable` (as seen in “We blocked that traffic, but it still gets through”).

### What you should see

```text
/ # nc -zvv -w 3 10.160.99.1 22; echo exit=$?
10.160.99.1 (10.160.99.1:22) open
sent 0, rcvd 0
exit=0
/ # nc -zvv -w 3 10.160.99.1 830; echo exit=$?
nc: 10.160.99.1 (10.160.99.1:830): Host is unreachable
sent 0, rcvd 0
exit=1
```

Port `22` is `open` (`exit=0`), while port `830` returns `Host is unreachable` (`exit=1`).

### Why this matters

SSH works and port `830` comes back as `Host is unreachable`, which points toward an access list blocking NETCONF rather than a stopped router service.

## Find where the fault is

Look at the `MGMT-IN` extended access list on `EDGE1`.

On EDGE1:

```
show ip access-lists MGMT-IN
```

### How it works

Adding the list name `MGMT-IN` after `show ip access-lists` displays only that access list instead of every list on the router. (Extended access lists are explained in “We blocked that traffic, but it still gets through”.)

### What you should see

```text
EDGE1#show ip access-lists MGMT-IN
Extended IP access list MGMT-IN
    10 deny tcp any any eq 830
    20 permit ip any any (12 matches)
```

Line `10` (`deny tcp any any eq 830`) blocks all TCP traffic to port `830` (NETCONF). Line `20` permits all other IP traffic and shows `(12 matches)`. Note that line `10` shows no match count here even after the test from `AUTO_WS`, so check the rule itself rather than relying only on the counter.

### Why this matters

You have found the rule blocking NETCONF sessions while letting SSH through.

## Make the fix

Remove `MGMT-IN` from `GigabitEthernet2` and delete the access list, then wait about 60 seconds before testing again.

On EDGE1:

```
configure terminal
interface GigabitEthernet2
no ip access-group MGMT-IN in
exit
no ip access-list extended MGMT-IN
end
<!-- wait 60 -->
```

### How it works

- `no ip access-group MGMT-IN in` detaches the access list from `GigabitEthernet2` (the interface facing `AUTO_WS`).
- `exit` returns from interface configuration mode to global configuration mode.
- `no ip access-list extended MGMT-IN` deletes the list itself. Because the only other line in `MGMT-IN` was `permit ip any any`, removing the list has the same effect as removing just the `deny` line. (On a production router with other rules in the list, remove only the unwanted `deny` entry.)

### What you should see

```text
EDGE1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE1(config)#interface GigabitEthernet2
EDGE1(config-if)#no ip access-group MGMT-IN in
EDGE1(config-if)#exit
EDGE1(config)#no ip access-list extended MGMT-IN
EDGE1(config)#end
```

The prompt returns to `EDGE1#`.

### Why this matters

Detaching the access list before deleting it keeps `GigabitEthernet2` clean without a reference to a removed list.

## Prove that it's fixed

Test both SSH (port `22`) and NETCONF (port `830`) again from `AUTO_WS`.

On AUTO_WS:

```
nc -zvv -w 3 10.160.99.1 22; echo exit=$?
nc -zvv -w 3 10.160.99.1 830; echo exit=$?
```

### What you should see

```text
/ # nc -zvv -w 3 10.160.99.1 22; echo exit=$?
10.160.99.1 (10.160.99.1:22) open
sent 0, rcvd 0
exit=0
/ # nc -zvv -w 3 10.160.99.1 830; echo exit=$?
10.160.99.1 (10.160.99.1:830) open
sent 0, rcvd 0
exit=0
```

Both ports now report `open` and `exit=0`.

### Why this matters

SSH still works and NETCONF port `830` is open, proving the `MGMT-IN` access list was blocking your automation session.
