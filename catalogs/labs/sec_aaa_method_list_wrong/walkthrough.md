# “Remote logins accept any password”

## See the problem for yourself

First confirm from `EDGE1` that the link to `ASAV1` (`10.80.254.2`) is up and passing traffic.

On EDGE1:

```
ping 10.80.254.2
```

### What you should see

(`ping` from a router is explained in “I can’t reach the shared folder on the other side”.)

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.80.254.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 4/5/6 ms
```

All five pings reply (`5/5`). Your times will differ.

### Why this matters

This confirms the link between `EDGE1` and `ASAV1` is healthy before you inspect the login settings.

## Find where the fault is

Read the AAA settings and the VTY line settings on `EDGE1`.

On EDGE1:

```
show running-config | section aaa
show running-config | section line vty
```

### How it works

(AAA, method lists, and named lists on VTY lines are explained in the lesson *How a device checks who you are*; `| section` in “The new branch can’t reach head office”; and VTY lines in “I can’t log in to the router over SSH”.)

- `aaa new-model` turns on AAA configuration on the router.
- `aaa authentication login VTY_AUTH ...` defines a named login method list called `VTY_AUTH`. The method `none` skips password checking altogether, so any password is accepted.
- `aaa authorization exec VTY_AUTH local` defines the matching exec authorization list using the router’s local accounts.
- Under `line vty 0 4`, `login authentication VTY_AUTH` and `authorization exec VTY_AUTH` attach those named lists to remote logins.

### What you should see

From `show running-config | section aaa`:

```text
aaa new-model
aaa authentication login VTY_AUTH none
aaa authorization exec VTY_AUTH local 
aaa session-id common
```

From `show running-config | section line vty`:

```text
line vty 0 4
 access-class MGMT_ONLY in
 authorization exec VTY_AUTH
 login authentication VTY_AUTH
 transport input ssh
```

The VTY lines are already attached to `VTY_AUTH`, and `authorization exec VTY_AUTH` already says `local`. Only `aaa authentication login VTY_AUTH none` is wrong.

### Why this matters

Because `line vty 0 4` actively uses `VTY_AUTH`, setting its login method to `none` disables password checks for remote SSH logins.

## Make the fix

Remove the `none` entry for `VTY_AUTH`, replace it with `local` so logins check `EDGE1`’s local user accounts, and wait about 60 seconds before checking.

On EDGE1:

```
configure terminal
no aaa authentication login VTY_AUTH none
aaa authentication login VTY_AUTH local
end
<!-- wait 60 -->
```

### What you should see

Your prompt returns to `EDGE1#`. Unrelated `%AAA-6-METHOD_LIST_STATE` messages for `DOT1X` may appear while you make this change; you can ignore them. Wait about 60 seconds before checking.

### Why this matters

Switching `VTY_AUTH` from `none` to `local` makes the router check passwords against its own local user accounts instead of letting any password through.

## Prove that it’s fixed

Verify that `EDGE1` still reaches `10.80.254.2` and that `VTY_AUTH` now uses `local`.

On EDGE1:

```
ping 10.80.254.2
show running-config | section aaa
```

### What you should see

From `ping 10.80.254.2`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.80.254.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 4/5/9 ms
```

From `show running-config | section aaa`:

```text
aaa new-model
aaa authentication login VTY_AUTH local
aaa authorization exec VTY_AUTH local 
aaa session-id common
```

`ping` still succeeds (`5/5`, your times will differ), and `aaa authentication login VTY_AUTH local` now replaces `none`.

### Why this matters

Both authentication and exec authorization for `VTY_AUTH` now require `EDGE1`’s local accounts, closing the bypass that accepted any password.
