# Make remote access encrypted only

## Check that SSH is ready

Before restricting the VTY lines, make sure SSH is already running on EDGE so you do not lock out encrypted remote access.

On EDGE:

```
show ip ssh
```

### What you should see

Keeping only the key lines:

```text
SSH Enabled - version 2.0
IOS Keys in SECSH format(ssh-rsa, base64 encoded): EDGE.lab.local
Modulus Size : 2048 bits
```

(`show ip ssh` is explained in “I can’t log in to the router over SSH”.) SSH version `2.0` is enabled with a `2048` bit RSA key.

### Why this matters

Never remove Telnet until you know SSH is ready to replace it.

## See which protocols may log in

Check the VTY lines to see which remote login protocols EDGE currently accepts.

On EDGE:

```
show running-config | section line vty
```

### How it works

(VTY lines and `| section` are explained in “I can’t log in to the router over SSH”.)

**Telnet** sends everything—including usernames, passwords, and every command you type—in plain text, so anyone watching the network can read it. **SSH** encrypts the whole session, so captured packets cannot be read.

### What you should see

```text
line vty 0 4
 login local
 transport input telnet ssh
```

Both `telnet` and `ssh` are allowed on `line vty 0 4`.

### Why this matters

Allowing `telnet` leaves an unencrypted way into the router even though SSH is ready.

## Allow only SSH

Change the VTY lines so they accept only SSH.

On EDGE:

```
configure terminal
line vty 0 4
transport input ssh
end
```

### What you should see

The prompt returns to `EDGE#`:

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#line vty 0 4
EDGE(config-line)#transport input ssh
EDGE(config-line)#end
```

(`line vty 0 4` and `transport input ssh` are explained in “I can’t log in to the router over SSH”.)

### Why this matters

This single line removes `telnet` and keeps `ssh`, closing the unencrypted path without turning off remote management.

## Prove that it's fixed

Verify the VTY line setting and confirm SSH is still enabled.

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
*Dec 29 01:27:20.648: %SYS-5-CONFIG_I: Configured from console by console
```

(Your timestamp will differ.) Only `ssh` is listed after `transport input` now.

From `show ip ssh`, keeping the same key lines:

```text
SSH Enabled - version 2.0
IOS Keys in SECSH format(ssh-rsa, base64 encoded): EDGE.lab.local
Modulus Size : 2048 bits
```

### Why this matters

Telnet is no longer accepted on `line vty 0 4`, and SSH version `2.0` remains ready for encrypted logins.
