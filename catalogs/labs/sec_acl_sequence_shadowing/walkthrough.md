# “Our office users can’t open the internal web server”

## See the order of the access list on CORE1

Inspect `USER_TO_SERVER` in `CORE1`’s running configuration, then test TCP port `443` from `USER_PC` to `SERVER1` (`10.80.20.100`).

On CORE1:

```
show running-config | section ip access-list extended USER_TO_SERVER
```

On USER_PC:

```
nc -vv -w 5 10.80.20.100 443
```

### How it works

(Top-down first-match-wins, the implicit deny, and wildcard masks are explained in the lesson *How an access list decides*. Extended ACLs and `nc` are explained in “We blocked that traffic, but it still gets through”, and `| section` in “The new branch can’t reach head office”.)

- `show running-config | section ip access-list extended USER_TO_SERVER` prints the named extended ACL along with the sequence number at the start of each rule (`10`, `20`, `30`, `40`).
- Adding `log` at the end of an ACL line tells IOS to print a console log message whenever a packet matches that rule.
- `nc -vv -w 5 10.80.20.100 443` tries a TCP connection to port `443`. `-vv` turns on extra verbose output (including `sent` and `rcvd` byte counts), and `-w 5` waits up to `5` seconds before giving up. (There is no `-z` flag here.)

### What you should see

From `show running-config | section ip access-list extended USER_TO_SERVER` on `CORE1`:

```text
ip access-list extended USER_TO_SERVER
 10 deny ip 10.80.10.0 0.0.0.255 any log
 20 permit tcp 10.80.10.0 0.0.0.255 10.80.20.0 0.0.0.255 eq 443
 30 permit icmp 10.80.10.0 0.0.0.255 10.80.20.0 0.0.0.255
 40 deny ip any any log
```

From `nc -vv -w 5 10.80.20.100 443` on `USER_PC`:

```text
nc: 10.80.20.100 (10.80.20.100:443): Host is unreachable
sent 0, rcvd 0
```

Line `10` denies all IP traffic from `10.80.10.0/24` to `any` destination. Because the router stops at the first matching line, packets from `USER_PC` (`10.80.10.100`) to `10.80.20.100` on port `443` never reach line `20` (the HTTPS permit) or line `30` (the ICMP permit). On `USER_PC`, `nc` reports `Host is unreachable`.

### Why this matters

Line `20` is correct, yet completely shadowed by the broader `deny` on line `10`. You need to remove line `10` so traffic reaches the specific permits.

## Remove the deny that hides the permit

Open `USER_TO_SERVER` on `CORE1` and remove the broad `deny` line.

On CORE1:

```
configure terminal
ip access-list extended USER_TO_SERVER
no deny ip 10.80.10.0 0.0.0.255 any log
end
```

### How it works

(Named standard ACL mode `ip access-list standard` is explained in “I can reach the router, but not the internet”.)

- `ip access-list extended USER_TO_SERVER` enters extended named ACL configuration mode (`CORE1(config-ext-nacl)#`).
- `no deny ip 10.80.10.0 0.0.0.255 any log` deletes that single rule (line `10`). The other lines keep their original sequence numbers (`20`, `30`, `40`).

### What you should see

Timestamps and the exact moment the log line lands will vary:

```text
CORE1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
CORE1(config)#
*Dec 31 17:11:36.487: %SEC-6-IPACCESSLOGP: list USER_TO_SERVER denied tcp 10.80.10.100(39283) -> 10.80.20.100(443), 1 packet 
CORE1(config)#ip access-list extended USER_TO_SERVER
CORE1(config-ext-nacl)#no deny ip 10.80.10.0 0.0.0.255 any log
CORE1(config-ext-nacl)#end
```

The `%SEC-6-IPACCESSLOGP` message came from the `log` keyword on line `10` during your earlier `nc` test. It confirms `USER_TO_SERVER` denied the TCP packet from `10.80.10.100` to `10.80.20.100` on port `443`. Just keep typing through the message.

### Why this matters

Removing only the shadowing `deny` keeps the specific HTTPS permit (line `20`), the ICMP permit (line `30`), and the explicit `deny ip any any log` at the end (line `40`).

## Prove that it’s fixed

Check `USER_TO_SERVER` on `CORE1` again, then repeat the `nc` test from `USER_PC`.

On CORE1:

```
show running-config | section ip access-list extended USER_TO_SERVER
```

On USER_PC:

```
nc -vv -w 5 10.80.20.100 443
```

### What you should see

From `show running-config | section ip access-list extended USER_TO_SERVER` on `CORE1` (the `%SYS-5-CONFIG_I` line ran right onto the start of the ACL output here; yours may appear separately or at a different moment, with a different timestamp):

```text
*Dec 31 17:11:39.548: %SYS-5-CONFIG_I: Configured from console by consoleip access-list extended USER_TO_SERVER
 20 permit tcp 10.80.10.0 0.0.0.255 10.80.20.0 0.0.0.255 eq 443
 30 permit icmp 10.80.10.0 0.0.0.255 10.80.20.0 0.0.0.255
 40 deny ip any any log
```

From `nc -vv -w 5 10.80.20.100 443` on `USER_PC`:

```text
nc: 10.80.20.100 (10.80.20.100:443): Connection refused
sent 0, rcvd 0
```

Line `10` is gone, so line `20` (`permit tcp ... eq 443`) is now the first rule in `USER_TO_SERVER`, while lines `30` and `40` remain in place with their original numbers. On `USER_PC`, `nc` changed from `Host is unreachable` to `Connection refused`. That change matters: `Connection refused` shows the path works and traffic now reaches `10.80.20.100`, and `SERVER1` itself rejects the connection only because nothing is listening on port `443`.

### Why this matters

Testing the change confirms HTTPS traffic from `10.80.10.0/24` to `10.80.20.0/24` is no longer blocked by `CORE1`, while all other traffic still hits the final `deny ip any any log`.
