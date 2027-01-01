# Require an encrypted session for every admin login

## See which management protocols EDGE1 answers

From `MGMT_PC`, test both SSH (TCP port `22`) and Telnet (TCP port `23`) on `EDGE1` (`10.80.99.1`).

On MGMT_PC:

```
nc -vz -w 3 10.80.99.1 22
nc -vz -w 3 10.80.99.1 23
```

### How it works

(`nc -vz -w 3` is explained in “We blocked that traffic, but it still gets through”, and why Telnet is unsafe while SSH is encrypted in “Make remote access encrypted only”.)

- TCP port `22` is SSH; TCP port `23` is Telnet.

### What you should see

```text
/ # nc -vz -w 3 10.80.99.1 22
10.80.99.1 (10.80.99.1:22) open
/ # nc -vz -w 3 10.80.99.1 23
10.80.99.1 (10.80.99.1:23) open
```

Both port `22` and port `23` answer `open`.

### Why this matters

You have confirmed that `EDGE1` accepts both encrypted SSH and plaintext Telnet from `MGMT_PC`. You will repeat these two checks after hardening the VTY lines.

## Look at what the VTY lines let in

Inspect the `line vty` section and confirm SSH is enabled and ready before you disable Telnet.

On EDGE1:

```
show running-config | section line vty
show ip ssh
```

### How it works

(VTY lines, `| section`, and `show ip ssh` are explained in “I can’t log in to the router over SSH”.)

- `access-class MGMT_ONLY in` restricts which source IP addresses may connect to these VTY lines.
- `login authentication VTY_AUTH` and `authorization exec VTY_AUTH` link the VTY lines to AAA login and command-level rules. Keep all three lines intact.

### What you should see

From `show running-config | section line vty`:

```text
line vty 0 4
 access-class MGMT_ONLY in
 authorization exec VTY_AUTH
 login authentication VTY_AUTH
 transport input telnet ssh
```

From `show ip ssh`, keeping the key lines:

```text
SSH Enabled - version 2.0
Authentication timeout: 120 secs; Authentication retries: 3
Minimum expected Diffie Hellman key size : 2048 bits
IOS Keys in SECSH format(ssh-rsa, base64 encoded): EDGE1.lab.local
Modulus Size : 2048 bits
```

- `transport input telnet ssh` allows both Telnet and SSH.
- `SSH Enabled - version 2.0` with a `2048` bit RSA key (`EDGE1.lab.local`) confirms SSH is already running and ready to handle logins.

### Why this matters

Because SSH is already configured and answering on port `22`, removing Telnet will not lock out encrypted management access.

## Take Telnet away from the VTY lines

Replace `transport input telnet ssh` with `transport input ssh` on `line vty 0 4`.

On EDGE1:

```
configure terminal
line vty 0 4
transport input ssh
end
```

### How it works

(Configuration levels, `line vty 0 4`, `transport input ssh`, and `end` are explained in “I can’t log in to the router over SSH”.)

- Setting `transport input` replaces the entire list of allowed protocols, so entering `transport input ssh` removes `telnet` while leaving `access-class`, `authorization exec`, and `login authentication` unchanged.

### What you should see

```text
EDGE1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE1(config)#line vty 0 4
EDGE1(config-line)#transport input ssh
EDGE1(config-line)#end
```

### Why this matters

This single command closes the unencrypted Telnet path without disturbing any of the other VTY access controls.

## Prove that only SSH is left

Test Telnet (`23`) and SSH (`22`) from `MGMT_PC` again, then verify `line vty 0 4` and `show ip ssh` on `EDGE1`.

On MGMT_PC:

```
nc -vz -w 3 10.80.99.1 23
nc -vz -w 3 10.80.99.1 22
```

On EDGE1:

```
show running-config | section line vty
show ip ssh
```

### What you should see

From `MGMT_PC`:

```text
/ # nc -vz -w 3 10.80.99.1 23
/ # nc -vz -w 3 10.80.99.1 22
10.80.99.1 (10.80.99.1:22) open
```

- Port `23` prints nothing and returns to the prompt after the timeout—Telnet is no longer open.
- Port `22` still says `open`.

On `EDGE1`, a `%SYS-5-CONFIG_I: Configured from console by console` line may appear by itself, and a `%SSH-5-SSH_CLOSE` message (from the `nc` check closing its connection) may appear right before `line vty 0 4`.

From `show running-config | section line vty`:

```text
line vty 0 4
 access-class MGMT_ONLY in
 authorization exec VTY_AUTH
 login authentication VTY_AUTH
 transport input ssh
```

From `show ip ssh`, keeping the same key lines:

```text
SSH Enabled - version 2.0
Authentication timeout: 120 secs; Authentication retries: 3
Minimum expected Diffie Hellman key size : 2048 bits
IOS Keys in SECSH format(ssh-rsa, base64 encoded): EDGE1.lab.local
Modulus Size : 2048 bits
```

Only `ssh` remains on `transport input`, and SSH version `2.0` stays active.

### Why this matters

Testing both ports from `MGMT_PC` proves Telnet is closed and SSH still answers, while checking `line vty 0 4` confirms the other management controls stayed in place.
