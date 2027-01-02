# SENK Guided Build: AAA TACACS+ with Local Fallback

## Test the current login

From CORE1, open an SSH session to EDGE1 with the local admin user. CORE1 acts as the management host in this lab.

On CORE1:

```
ssh -l admin 10.80.255.1
```

Then leave that session, so that `CORE1` is back at its own prompt for the later test.

On CORE1:

```
exit
```

On EDGE1:

```
show running-config | include username
```

### What you should see

CORE1 asks for a password. The lab’s local login is user `admin` with password `admin`. Type the password `admin` when asked. Then `show running-config | include username` lists the fallback user (`username admin privilege 15`).

## Enable AAA

Turn on aaa new-model. Keep your console session open, because this changes how every line handles logins.

On EDGE1:

```
show running-config | section aaa
```

### Commands to enter

This switches EDGE1 to the newer way of checking logins, which can use a server.

On EDGE1:

```
configure terminal
aaa new-model
end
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

### Commands to enter

The router asks servers as a group. The source address is the one a real server would have to allow.

On EDGE1:

```
configure terminal
tacacs server LAB-TAC
address ipv4 10.80.10.100
key LAB-ONLY-KEY
timeout 3
exit
aaa group server tacacs+ LAB-TACACS
server name LAB-TAC
ip tacacs source-interface Loopback0
end
```

### What you should see

The server is listed. The host answers the ping, although no TACACS+ service runs on it.

## Create the method lists

Create the login list and the exec authorization list, both named VTY_AUTH, with the group first and local second.

On EDGE1:

```
show running-config | section aaa
```

### Commands to enter

The order is the order of trying. Local users are used when no server answers.

On EDGE1:

```
configure terminal
aaa authentication login VTY_AUTH group LAB-TACACS local
aaa authorization exec VTY_AUTH group LAB-TACACS local
end
```

### What you should see

Both lists show the group before local.

## Apply the lists to the VTY lines

Set the login authentication and exec authorization lists on VTY lines 0-4. Leave the access class and the SSH setting in place.

On EDGE1:

```
show running-config | section line vty
```

### Commands to enter

Only remote logins use the new lists. The console stays as it is.

On EDGE1:

```
configure terminal
line vty 0 4
login authentication VTY_AUTH
authorization exec VTY_AUTH
end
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

The debug shows the try against TACACS+ fail, at once here because nothing listens on the TACACS+ port. Type the password `admin` when asked, and the password prompt accepts it and the login succeeds with the local user. In show tacacs, the server can still say Alive with no failed connection attempts, so trust the debug.

## Think through the reject case

A server that answers with a reject does not trigger the fallback. If you run a TACACS+ service of your own, test that as well.

On EDGE1:

```
show users
```

### What you should see

You can explain the difference between no answer and a reject.
