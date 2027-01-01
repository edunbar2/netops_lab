# “Users can still reach anything they try”

## See the problem for yourself

Check the `USER_EGRESS` access list on `EDGE_R`, and test that `EDGE_R` can still reach its upstream neighbor.

On EDGE_R:

```
show ip access-lists USER_EGRESS
ping 10.150.254.2
```

### How it works

(`show access-lists`, extended access lists, wildcard masks, and top-down first-match evaluation are explained in the lesson *How an access list decides* and in “The wrong office subnet gets translated”.)

- `show ip access-lists USER_EGRESS` limits the output to IPv4 access lists and shows only the named list `USER_EGRESS`, with the sequence number at the start of each line. (`ping` from a router is explained in “A whole building is offline”.)

### What you should see

From `show ip access-lists USER_EGRESS`:

```text
Extended IP access list USER_EGRESS
    10 permit ip any any
    20 permit tcp 10.150.10.0 0.0.0.255 any eq 443
    30 permit tcp 10.150.10.0 0.0.0.255 any eq www
    40 deny ip any any log
```

From `ping 10.150.254.2`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.150.254.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 4/4/5 ms
```

Line `10` is `permit ip any any`, sitting above the web permits (`20` and `30`) and the final deny (`40`). The ping to `10.150.254.2` succeeds (`5/5`).

### Why this matters

Because the router stops at the first matching line, `10 permit ip any any` matches every IPv4 packet before lines `20`, `30`, or `40` are ever checked.

## Find the entry that matches everything

Search the running configuration for the broad permit line, then view `USER_EGRESS` again to confirm its exact entries before you rebuild it.

On EDGE_R:

```
show running-config | include permit ip any any
show ip access-lists USER_EGRESS
```

### What you should see

(`| include` is explained in “Check who is plugged into each switch”.)

From `show running-config | include permit ip any any`:

```text
 10 permit ip any any
```

From `show ip access-lists USER_EGRESS`:

```text
Extended IP access list USER_EGRESS
    10 permit ip any any
    20 permit tcp 10.150.10.0 0.0.0.255 any eq 443
    30 permit tcp 10.150.10.0 0.0.0.255 any eq www
    40 deny ip any any log
```

Line `10` is the `permit ip any any` rule that shadows the rest of `USER_EGRESS`.

### Why this matters

Checking the exact entries first ensures you keep the intended rules and drop only the broad permit when rebuilding the list.

## Rebuild the list with the broad permit removed

Delete `USER_EGRESS` and recreate it with only the intended HTTPS, HTTP, and ICMP permits for `10.150.10.0/24`, ending with `deny ip any any log`.

On EDGE_R:

```
configure terminal
no ip access-list extended USER_EGRESS
ip access-list extended USER_EGRESS
permit tcp 10.150.10.0 0.0.0.255 any eq 443
permit tcp 10.150.10.0 0.0.0.255 any eq 80
permit icmp 10.150.10.0 0.0.0.255 any
deny ip any any log
end
```

### How it works

(`configure terminal`, `no`, and `end` are explained in “A whole building is offline”.)

- `no ip access-list extended USER_EGRESS` removes the existing named extended access list so you can replace it cleanly in order.
- `ip access-list extended USER_EGRESS` creates the list again and moves into extended ACL configuration mode (`config-ext-nacl`), where IOS numbers each line (`10`, `20`, `30`, `40`) as you enter it.
- `permit icmp 10.150.10.0 0.0.0.255 any` allows ICMP (such as `ping`) from the user LAN, which the previous broken list had left out.
- `log` at the end of `deny ip any any log` tells the router to log packets that hit the final deny rule instead of dropping them silently.

### What you should see

The prompt returns to `EDGE_R#` after `end`, with no error messages.

### Why this matters

Removing `permit ip any any` lets the specific permits and the final logged deny take effect in the intended order.

## Prove that it’s fixed

Display `USER_EGRESS` again to confirm the broad permit is gone and the specific rules are in place.

On EDGE_R:

```
show ip access-lists USER_EGRESS
```

### How it works

- When you enter `eq 80`, IOS displays the well-known port name `eq www` in `show ip access-lists`, while leaving `eq 443` as `eq 443`.

### What you should see

```text
Extended IP access list USER_EGRESS
    10 permit tcp 10.150.10.0 0.0.0.255 any eq 443
    20 permit tcp 10.150.10.0 0.0.0.255 any eq www
    30 permit icmp 10.150.10.0 0.0.0.255 any
    40 deny ip any any log
```

`permit ip any any` is gone. Lines `10`, `20`, and `30` permit HTTPS (`443`), HTTP (`www`), and ICMP from `10.150.10.0 0.0.0.255`, and line `40` denies and logs everything else.

### Why this matters

Now traffic from users is evaluated against the specific policy entries, and anything not explicitly allowed is denied and logged.
