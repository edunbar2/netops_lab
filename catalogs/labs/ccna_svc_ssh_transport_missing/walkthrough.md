# “I can’t log in to the router over SSH”

## Check that SSH itself is ready

Before checking the remote login lines, confirm that SSH is turned on and that a local account exists on EDGE.

On EDGE:

```
show ip ssh
show running-config | include username
```

### How it works

(`show`, the `#` prompt, and `| include` are explained in “I can print, but no websites open” and “Which router is this switch connected to?”.)

- `show ip ssh` reports whether SSH is enabled on the router, which version it runs, and its host key details.
- `show running-config | include username` searches the running configuration for local user accounts. (Local accounts are explained in “My login doesn’t work on the router”.)

### What you should see

From `show ip ssh`, keeping only the key lines:

```text
SSH Enabled - version 2.0
Authentication timeout: 120 secs; Authentication retries: 3
IOS Keys in SECSH format(ssh-rsa, base64 encoded): EDGE.lab.local
Modulus Size : 2048 bits
```

- `SSH Enabled - version 2.0` shows SSH is running on the router.
- `EDGE.lab.local` and `2048 bits` show the router has an RSA host key for SSH.

From `show running-config | include username`:

```text
username admin privilege 15 secret 9 $9$NphnZRTDUa3cuU$eWO96MD1WidZ0tpXHbnH6djXsOFiKk3NVTgvem1YFP2
```

A local `admin` account is already configured.

### Why this matters

SSH itself is enabled with a host key, and a user account exists. The fault is not that SSH is missing globally, so check the lines that accept remote logins next.

## Look at the remote access lines

Inspect the VTY section of EDGE’s running configuration to see what it allows.

On EDGE:

```
show running-config | section line vty
```

### How it works

- **VTY lines** (virtual teletype lines) are the virtual ports a router uses for remote logins over the network, such as SSH. `line vty 0 4` covers five sessions at once (numbered `0` through `4`).
- `| section` is another pipe filter. Unlike `| include`, which keeps only matching single lines, `| section` prints each matching heading plus the indented lines under it.

### What you should see

```text
line vty 0 4
 login local
 transport input none
```

- `login local` tells the router to check usernames and passwords against its local user list.
- `transport input none` blocks every remote login protocol on lines `0` through `4`, including SSH.

### Why this matters

Even though SSH is enabled, `transport input none` stops any SSH connection from entering the VTY lines. You have found the cause.

## Allow SSH on the lines

Move into VTY line configuration mode and allow SSH.

On EDGE:

```
configure terminal
line vty 0 4
transport input ssh
end
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `line vty 0 4` enters configuration mode for VTY lines `0` through `4`. The prompt changes to `EDGE(config-line)#`.
- `transport input ssh` replaces `none` so those lines accept SSH connections only.

### What you should see

The prompt moves into line configuration mode and returns to `EDGE#`:

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#line vty 0 4
EDGE(config-line)#transport input ssh
EDGE(config-line)#end
```

### Why this matters

You changed only the allowed transport protocol on the VTY lines, keeping remote access locked to SSH rather than opening other protocols.

## Prove that it's fixed

Read the VTY section and `show ip ssh` again to confirm the new setting is active and SSH is still enabled.

On EDGE:

```
show running-config | section line vty
show ip ssh
```

### What you should see

From `show running-config | section line vty`:

```text
line vty 0 4
 login local
 transport input ssh
```

The `%SYS-5-CONFIG_I` message may appear right after; it only notes that the configuration changed.

From `show ip ssh`, keeping the same key lines:

```text
SSH Enabled - version 2.0
Authentication timeout: 120 secs; Authentication retries: 3
IOS Keys in SECSH format(ssh-rsa, base64 encoded): EDGE.lab.local
Modulus Size : 2048 bits
```

`transport input ssh` is now set on `line vty 0 4`, and SSH version `2.0` is enabled.

### Why this matters

Checking both `line vty 0 4` and `show ip ssh` confirms that SSH is running on the router and that the VTY lines now let SSH logins in.
