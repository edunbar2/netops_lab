# “I log in as admin but can’t change anything”

## See the admin privilege

Check the `admin` user line in `EDGE1`’s running configuration.

On EDGE1:

```
show running-config | include username admin
```

### How it works

(Privilege levels `0` to `15` are explained in “Protect the router’s admin mode”, and `username ... privilege 15 secret` and `show running-config | include username` in “My login doesn’t work on the router”.)

- On Cisco IOS, privilege level `1` is the default for a local user. Because it is the default, the router leaves `privilege 1` **out** of the `username` line in `show running-config`.
- If you do not see the word `privilege` on the line at all, that user is set to level `1` (basic user mode), not level `15`.

### What you should see

```text
username admin secret 9 $9$Hf9jsw90Du9ySE$ZTGTttk.zVyIyBBBORHIWZpju7LiN8Gighe.F8srOPE
```

(Your hash will differ.)

There is no `privilege` keyword anywhere on the line, so `admin` only has default privilege level `1`.

### Why this matters

Because `admin` is at level `1`, logging in with that account drops you into basic user mode (`>`) instead of privileged admin mode (`#`), so you cannot view or change the configuration without escalating.

## Restore privilege 15

Update the `admin` account on `EDGE1` to privilege level `15`.

On EDGE1:

```
configure terminal
username admin privilege 15 secret admin
end
```

### How it works

- Running `username admin privilege 15 secret admin` updates the existing `admin` user to level `15` and stores its password as a hash.

### What you should see

The prompt moves to `EDGE1(config)#` and returns to `EDGE1#` after `end`.

### Why this matters

Giving `admin` privilege `15` places the account straight into full privileged EXEC mode after authentication.

## Prove that it’s fixed

Check the `username admin` line in `EDGE1`’s running configuration again.

On EDGE1:

```
show running-config | include username admin
```

### What you should see

First, this message appeared by itself (your timestamp will differ):

```text
*Dec 31 17:39:54.975: %AAA-6-USER_PRIVILEGE_UPDATE: username: admin privilege updated with priv-15
```

Then `show running-config | include username admin` shows:

```text
*Dec 31 17:39:55.754: %SYS-5-CONFIG_I: Configured from console by consoleusername admin privilege 15 secret 9 $9$175buTiC22wGv.$aGv7C5wuEAfu4kQ8Kx4VUedOi4sXq6nYcoCfbbnPCbU
```

(Your timestamp and hash will differ.)

Here `%SYS-5-CONFIG_I` printed right in front of the `username` line. The setting itself is `username admin privilege 15 secret 9 ...`, so `privilege 15` is now explicitly shown on the line.

### Why this matters

The router confirms both in its AAA log message and in the running configuration that `admin` now holds privilege level `15`, with its password still stored as a hash.
