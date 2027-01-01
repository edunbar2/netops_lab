# “Our admin can’t log in to the edge device”

## See the problem for yourself

Ping `10.80.254.2` (`ASAV1`) from `EDGE1` to confirm `EDGE1`’s outside link is working. Keep your console session open while you work so you cannot lock yourself out.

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
Success rate is 100 percent (5/5), round-trip min/avg/max = 4/4/5 ms
```

(Your round-trip times will differ.)

All five replies arrive, so `EDGE1` has basic link reachability to `ASAV1`.

### Why this matters

Ruling out a link problem lets you focus directly on how `EDGE1` checks logins.

## Find where the fault is

Check the AAA lines in `EDGE1`’s running configuration.

On EDGE1:

```
show running-config | include aaa
```

### How it works

(AAA, TACACS+, default versus named method lists, and local fallback are explained in the lesson *How a device checks who you are* and in “I can’t log in to one of the core devices”. `| include` is explained in “Which router is this switch connected to?”.)

- `aaa group server tacacs+ TACACS-SERVERS` defines a named TACACS+ server group.
- `VTY_AUTH` is a named method list used for VTY logins (`aaa authentication login VTY_AUTH ...`) and EXEC authorization (`aaa authorization exec VTY_AUTH ...`). IOS tries the methods in each list from left to right.

### What you should see

```text
aaa new-model
aaa group server tacacs+ TACACS-SERVERS
aaa authentication login VTY_AUTH group TACACS-SERVERS
aaa authorization exec VTY_AUTH group TACACS-SERVERS 
aaa session-id common
```

Neither `VTY_AUTH` line includes `local` after `group TACACS-SERVERS`.

### Why this matters

If the TACACS+ server group does not answer, `EDGE1` has no fallback method for either VTY login authentication or EXEC authorization, so administrators are locked out.

## Make the fix

Remove both `VTY_AUTH` method lists and recreate them with `local` added after `group TACACS-SERVERS`. Wait about 60 seconds after `end` before proving the fix.

On EDGE1:

```
configure terminal
no aaa authentication login VTY_AUTH
aaa authentication login VTY_AUTH group TACACS-SERVERS local
no aaa authorization exec VTY_AUTH
aaa authorization exec VTY_AUTH group TACACS-SERVERS local
end
<!-- wait 60 -->
```

### How it works

- `no aaa authentication login VTY_AUTH` and `no aaa authorization exec VTY_AUTH` remove the old named method lists.
- Re-entering each command with `group TACACS-SERVERS local` configures `EDGE1` with `TACACS-SERVERS` followed by `local`. As general IOS behaviour (not recorded here), IOS tries `TACACS-SERVERS` first and falls back to local user accounts only if the TACACS+ server does not answer; a server that responds and rejects a bad password does not trigger fallback.

### What you should see

```text
EDGE1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE1(config)#no aaa authentication login VTY_AUTH
EDGE1(config)#aaa authentication login VTY_AUTH group TACACS-SERVERS local
EDGE1(config)#no aaa authorization exec VTY_AUTH
*Jan  1 04:18:18.497: %AAA-6-METHOD_LIST_STATE: authen mlist  pvt_authen_0 of DOT1X service is marked for notifyingstate and its current state is : DEAD
*Jan  1 04:18:19.419: %AAA-6-METHOD_LIST_STATE: authen mlist  pvt_authen_0 of DOT1X service is marked for notifyingstate and its current state is : DEAD
EDGE1(config)#aaa authorization exec VTY_AUTH group TACACS-SERVERS local
*Jan  1 04:18:20.345: %AAA-6-METHOD_LIST_STATE: authen mlist  pvt_authen_0 of DOT1X service is marked for notifyingstate and its current state is : DEAD
*Jan  1 04:18:21.265: %AAA-6-METHOD_LIST_STATE: authen mlist  pvt_authen_0 of DOT1X service is marked for notifyingstate and its current state is : DEAD
EDGE1(config)#end
```

The unrelated `DOT1X` `%AAA-6-METHOD_LIST_STATE` messages may appear while editing the AAA lines (timestamps will differ); you can ignore them. Wait about 60 seconds before running the next step.

### Why this matters

Adding `local` after `group TACACS-SERVERS` on both login authentication and EXEC authorization configures a local fallback method alongside central TACACS+.

## Prove that it's fixed

Confirm `EDGE1` still reaches `10.80.254.2` and verify both `VTY_AUTH` lines now include `local`.

On EDGE1:

```
ping 10.80.254.2
show running-config | include aaa
```

### What you should see

**Needs recording:** the current recording has no login test while TACACS+ is unreachable, so fallback is not yet proven. This proof section is a placeholder until a new recording lands with `ssh -l admin 10.80.255.1` from `MGMT_PC`, then the password (`admin`) on its own line, then `show users` on `EDGE1`, showing that login succeeds with the local user while the TACACS+ server is unreachable.

From the current recording (configuration check and link ping only):

Before `ping`, `%SYS-5-CONFIG_I` may appear by itself (timestamp will differ):

```text
*Jan  1 04:18:22.182: %SYS-5-CONFIG_I: Configured from console by console
EDGE1#
```

From `ping 10.80.254.2` (times will differ):

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.80.254.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 4/4/5 ms
```

From `show running-config | include aaa`:

```text
aaa new-model
aaa group server tacacs+ TACACS-SERVERS
aaa authentication login VTY_AUTH group TACACS-SERVERS local
aaa authorization exec VTY_AUTH group TACACS-SERVERS local 
aaa session-id common
```

Both `VTY_AUTH` lines now end with `local`, while `aaa new-model`, `aaa group server tacacs+ TACACS-SERVERS`, and `aaa session-id common` remain intact. This step inspects only the running configuration and link ping—it does not simulate a TACACS+ outage or test a VTY login.

### Why this matters

**Needs recording:** once re-recorded with the SSH login from `MGMT_PC` and `show users` on `EDGE1`, this step will prove local login fallback succeeds while the TACACS+ server is unreachable. The current recording confirms only that both `VTY_AUTH` lines now list `local` after `group TACACS-SERVERS` for login authentication and EXEC authorization.
