# SENK Guided Build: AAA TACACS+ with Local Fallback

## Test the current login

From CORE1, open an SSH session to EDGE1 with the local admin user. CORE1 acts as the management host in this lab.

On CORE1:

```
ssh -l admin 10.80.255.1
```

On EDGE1:

```
show running-config | include username
```

### What you should see

The login works, and you can see which local user is the fallback.

## Enable AAA

Turn on aaa new-model. Keep your console session open, because this changes how every line handles logins.

On EDGE1:

```
show running-config | section aaa
```

### What you should see

AAA is enabled and the console still responds.

## Define the TACACS+ server

Create LAB-TAC with its address, a lab-only key and the timeout. Add it to the group LAB-TACACS with Loopback0 as the source.

On EDGE1:

```
show tacacs
ping 10.80.10.100 source Loopback0
```

### What you should see

The server is listed. The host answers the ping, although no TACACS+ service runs on it.

## Create the method lists

Create the login list and the exec authorization list, both named VTY_AUTH, with the group first and local second.

On EDGE1:

```
show running-config | section aaa
```

### What you should see

Both lists show the group before local.

## Apply the lists to the VTY lines

Set the login authentication and exec authorization lists on VTY lines 0-4. Leave the access class and the SSH setting in place.

On EDGE1:

```
show running-config | section line vty
```

### What you should see

The VTY lines reference both lists.

## Prove the fallback

Turn on the AAA debug on the EDGE1 console, then log in again from CORE1.

On EDGE1:

```
debug tacacs
debug aaa authentication
```

On CORE1:

```
ssh -l admin 10.80.255.1
```

On EDGE1:

```
show tacacs
undebug all
```

### What you should see

The debug shows the try against TACACS+ fail, at once here because nothing listens on the TACACS+ port. Then the login works with the local user. In show tacacs, the server can still say Alive with no failed connection attempts, so trust the debug.

## Think through the reject case

A server that answers with a reject does not trigger the fallback. If you run a TACACS+ service of your own, test that as well.

On EDGE1:

```
show users
```

### What you should see

You can explain the difference between no answer and a reject.
