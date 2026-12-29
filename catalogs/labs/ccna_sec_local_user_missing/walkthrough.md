# “My login doesn’t work on the router”

## See how the lines check a login

Check how EDGE’s VTY lines authenticate remote logins, list any local user accounts, and confirm SSH itself is enabled.

On EDGE:

```
show running-config | section line vty
show running-config | include username
show ip ssh
```

### How it works

(VTY lines, `| section`, and `show ip ssh` are explained in “I can’t log in to the router over SSH”.)

- `login local` under `line vty 0 4` tells the router to check a username and password against its own list of **local users** stored in the router configuration.

### What you should see

From `show running-config | section line vty`:

```text
line vty 0 4
 login local
 transport input ssh
```

From `show running-config | include username`: nothing is printed. No local user account exists.

From `show ip ssh`, keeping only the key lines:

```text
SSH Enabled - version 2.0
IOS Keys in SECSH format(ssh-rsa, base64 encoded): EDGE.lab.local
Modulus Size : 2048 bits
```

SSH is enabled and the VTY lines already accept it.

### Why this matters

`login local` is configured, yet there are no local users to check against. Without an account on that list, every remote login fails.

## Create the user

Add the missing `admin` local user with full admin privilege and a hashed password.

On EDGE:

```
configure terminal
username admin privilege 15 secret admin
end
```

### How it works

(Privilege levels and why `secret` stores a hash are explained in “Protect the router’s admin mode”.)

- `username admin` creates a local user named `admin`.
- `privilege 15` gives that user full admin access once logged in.
- `secret admin` sets the password to `admin` and stores it as a hash instead of readable text.

### What you should see

The prompt returns to `EDGE#`, followed by two log messages:

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#username admin privilege 15 secret admin
EDGE(config)#end
*Dec 29 01:28:03.723: %AAA-6-USERNAME_CONFIGURATION: user with username: admin configured
*Dec 29 01:28:03.840: %AAA-6-USER_PRIVILEGE_UPDATE: username: admin privilege updated with priv-15
```

(Your timestamps will differ. These messages confirm the account and its privilege level were added.)

### Why this matters

Creating the local `admin` account gives `login local` a valid user entry to match, while `secret` avoids storing the password in plain text.

## Prove that it's fixed

Check EDGE’s running configuration to confirm the new local user is present.

On EDGE:

```
show running-config | include username
```

### What you should see

```text
*Dec 29 01:28:04.626: %SYS-5-CONFIG_I: Configured from console by consoleusername admin privilege 15 secret 9 $9$98Ktys4/EeecRU$g/1FH0.w36x51h4zvOJ9BYh9wIKajivzWS8kXXKnDEI
```

Here, the `%SYS-5-CONFIG_I` log message printed right in front of the `username` line. The setting itself is `username admin privilege 15 secret 9 ...`, showing the password stored as a hash (the hash differs each time).

### Why this matters

Confirming the line in the running configuration shows `login local` now has the `admin` account it needs, with privilege `15` and a hashed password.
