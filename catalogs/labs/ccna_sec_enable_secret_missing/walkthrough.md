# Protect the router’s admin mode

## See what protects admin mode

Check your current privilege level on EDGE and look for any `enable` password lines in the running configuration.

On EDGE:

```
show privilege
show running-config | include enable
```

### How it works

(`show`, the `#` prompt, and `| include` are explained in “I can print, but no websites open” and “Which router is this switch connected to?”.)

Cisco routers use **privilege levels** from `0` to `15` to control which commands a user may run.

- Level `1` is basic user mode (the `>` prompt), which only allows limited checks.
- Level `15` is full privileged (admin) mode (the `#` prompt), where you can view everything and change the configuration.
- `show privilege` prints your current privilege level.

### What you should see

From `show privilege`:

```text
Current privilege level is 15
```

From `show running-config | include enable`: nothing is printed. There is no `enable secret` protecting level `15`.

### Why this matters

Without an enable secret, admin mode has no password of its own. Anyone at the router’s console can type `enable` and get full control.

## Set an enable secret

Configure an `enable secret` password on EDGE.

On EDGE:

```
configure terminal
enable secret Lab-Secret-1
end
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `enable secret` sets the password required to enter privileged mode (level `15`).
- Unlike the older `enable password` command, `enable secret` runs the password through a one-way **hash** before saving it in the configuration. Anyone reading `show running-config` sees only the scrambled hash, not `Lab-Secret-1`.

### What you should see

The prompt moves into configuration mode and back to `EDGE#`:

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#enable secret Lab-Secret-1
EDGE(config)#end
```

### Why this matters

Using `enable secret` protects admin mode while keeping the actual password hidden if someone views or copies the configuration file.

## Prove that it's fixed

Verify that the `enable secret` line is now in EDGE’s running configuration.

On EDGE:

```
show running-config | include enable secret
```

### What you should see

```text
*Dec 29 01:29:03.694: %SYS-5-CONFIG_I: Configured from console by consoleenable secret 9 $9$ll3DW/3yltADEE$Q/h5qnwQ9S3nMMAPyIJ2GfiSNtHLwYgYanf8Khq05tY
```

Here, the `%SYS-5-CONFIG_I` log message printed right in front of the `enable secret` line. The setting itself is `enable secret 9 $9$...`, showing the password stored as a hash instead of `Lab-Secret-1`. (Your hash will differ.)

### Why this matters

Confirming the hashed `enable secret` entry shows privileged mode is now protected and the plain-text password is not exposed in the configuration.
