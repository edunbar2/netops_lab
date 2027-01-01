# How a device checks who you are

Reading time: 3 minutes

Walking into a secure office building takes three steps at the front desk: showing your badge to prove who you are, having the turnstile check which floors your badge opens, and leaving a timestamped entry in the visitor log. Network devices protect remote logins in much the same way using **AAA** (Authentication, Authorization, and Accounting).

- **Authentication** verifies identity, usually with a username and password.
- **Authorization** decides what that person is allowed to do, such as which commands they may run.
- **Accounting** records who logged in, when they connected, and what changes they made.

Instead of keeping separate passwords on every router, most teams point devices at a central AAA server using one of two protocols:

- **TACACS+** uses **TCP port 49**, encrypts the whole message (payload), and keeps authentication, authorization, and accounting separate. That lets an admin allow show commands while blocking config changes, making TACACS+ ideal for managing routers and switches.
- **RADIUS** uses **UDP** (port **1812** for authentication and authorization, port **1813** for accounting). It encrypts only the password and combines authentication with authorization, making it popular for Wi-Fi and VPN access.

To define how a router checks logins, you configure an ordered **method list** tried from left to right. A `default` list applies automatically unless overridden, whereas a **named method list** does nothing until you attach its exact name to the **VTY lines** (remote login lines).

Always include the router’s **local** user database as the last fallback method. The router tries the next method only when the AAA server fails to answer, never for a mistyped password. Without local fallback, losing reachability to the AAA server locks administrators out.

```networks
title: Remote login with AAA and local fallback
Admin workstation | 192.0.2.10 | Connects via SSH (TCP 22)
Router VTY lines | Named AAA list | Tries TACACS+ first, local database if unreachable
AAA server | 198.51.100.20 | TACACS+ (TCP 49) | Checks identity, rights, and logs
caption: Named method lists apply only to the lines where they are attached.
```

Protecting the login path also means locking down how sessions arrive and what rights they receive. Configure VTY lines to accept only **SSH** (encrypted over TCP port 22) rather than **Telnet** (cleartext over TCP port 23), and attach a VTY access list so only trusted management subnets can connect. Finally, check account **privilege levels**, which run from 0 to 15 on Cisco devices: level 1 lands in basic user mode, while level 15 grants full administrative access.

## Words to know

- **AAA:** Authentication, Authorization, and Accounting, the framework for checking identity, rights, and activity logs.
- **TACACS+:** an AAA protocol on TCP port 49 that encrypts the full payload and separates all three AAA functions.
- **RADIUS:** an AAA protocol on UDP ports 1812 and 1813 that encrypts only the password and combines authentication with authorization.
- **Method list:** an ordered sequence of authentication sources a router checks from left to right.
- **VTY lines:** virtual terminal lines that accept remote management connections such as SSH.
- **Privilege level:** a numeric access tier from 0 to 15 controlling which commands a user can run.

## Check yourself

### Why is TACACS+ generally preferred over RADIUS for administering routers and switches?

- [ ] It uses UDP so logins finish faster without a connection handshake
- [x] It encrypts the full packet payload and separates authentication, authorization, and accounting
- [ ] It automatically replaces SSH with encrypted Telnet

TACACS+ uses TCP port 49, encrypts the entire payload, and separates authorization from authentication so individual commands can be controlled.

### A method list names a TACACS+ server first and the local database second. When does the router check the local database?

- [x] Only when the TACACS+ server does not respond
- [ ] Whenever a user types the wrong password
- [ ] On every login so both databases stay synchronized

Fallback triggers only when the primary server is unreachable or returns an error. If the server responds and rejects a bad password, the login stops there.

### How does a default AAA method list differ from a named AAA method list?

- [ ] A default list works only for RADIUS, while a named list works only for TACACS+
- [ ] A default list skips local fallback, while a named list ignores the AAA server
- [x] A default list applies automatically unless overridden, while a named list applies only to the lines where it is attached

A router automatically applies the default method list to logins that do not specify another list. Named lists take effect only on lines configured to reference that exact name.

### An administrator logs in with a local account set to privilege level 1 instead of 15. What happens?

- [ ] The router blocks the SSH connection before asking for a password
- [x] The session opens in basic user mode without full administrative privileges
- [ ] The router automatically upgrades the session to level 15 over SSH

Privilege level 1 grants basic user EXEC access. Full administrative control needs privilege level 15, for example by entering enable mode.
