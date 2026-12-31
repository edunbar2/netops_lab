# “The router won’t let me turn on SSH”

## See that SSH is off

Check EDGE’s SSH status and search its running configuration for its hostname and domain name.

On EDGE:

```
show ip ssh
show running-config | include hostname|domain name
```

### What you should see

From `show ip ssh`, keeping only the key lines:

```text
SSH Disabled - version 2.0
%Please create EC or RSA keys to enable SSH (and of atleast 2048 bits for SSH v2 in case of RSA).
IOS Keys in SECSH format(ssh-rsa, base64 encoded): NONE
IOS Keys in SECSH format(ssh-ec, base64 encoded): NONE
```

(`show ip ssh` is explained in “I can’t log in to the router over SSH”, and `|` meaning “or” inside `| include` in “My PC is plugged in, but nothing loads”.) SSH is disabled because EDGE has no encryption keys yet.

From `show running-config | include hostname|domain name`:

```text
hostname EDGE
```

EDGE has a hostname (`EDGE`), but no domain name.

### Why this matters

SSH needs an RSA key to encrypt sessions, and the router needs both a hostname and a domain name to build that key’s name.

## Try to make a key

Try generating a 2048-bit RSA key right now so you can read the router’s exact error message.

On EDGE:

```
configure terminal
crypto key generate rsa modulus 2048
end
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `crypto key generate rsa modulus 2048` asks the router to create an RSA key pair that is `2048` bits long (the minimum shown by `show ip ssh` for SSH v2).

### What you should see

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#crypto key generate rsa modulus 2048
% Please define a domain-name first.
EDGE(config)#end
```

EDGE refuses with `% Please define a domain-name first.` (A `%PARSER-5-HIDDEN` warning and `%SYS-5-CONFIG_I` appear afterward; the warning is normal on this IOS version.)

### Why this matters

The router tells you directly why SSH will not turn on: you must set a domain name before generating the RSA key.

## Give the router a domain name

Set the domain name to `lab.local`, then generate the 2048-bit RSA key again. After `end`, wait about 20 seconds for SSH to finish starting.

On EDGE:

```
configure terminal
ip domain name lab.local
crypto key generate rsa modulus 2048
end
<!-- wait 20 -->
```

### How it works

- `ip domain name lab.local` gives the router a domain name. Combined with `hostname EDGE`, the router names the key `EDGE.lab.local`.

### What you should see

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#ip domain name lab.local
EDGE(config)#crypto key generate rsa modulus 2048
The name for the keys will be: EDGE.lab.local

% The key modulus size is 2048 bits
% Generating 2048 bit RSA keys, keys will be non-exportable...
[OK] (elapsed time was 1 seconds)
EDGE(config)#end
```

After `end`, log messages appear on their own (your timestamps will differ):

```text
*Dec 29 12:29:32.665: %CRYPTO_ENGINE-5-KEY_ADDITION: A key named EDGE.lab.local has been generated or imported by crypto-engine
*Dec 29 12:29:32.666: %SSH-5-ENABLED: SSH 2.0 has been enabled
```

(The harmless `%PARSER-5-HIDDEN` warning, a temporary `EDGE.lab.local.server` key notice, and `%SYS-5-CONFIG_I` also appear.)

### Why this matters

Generating the RSA key enables SSH 2.0 automatically.

## Prove that it's fixed

Check `show ip ssh` and inspect EDGE’s stored RSA public key.

On EDGE:

```
show ip ssh
show crypto key mypubkey rsa
```

### How it works

- `show crypto key mypubkey rsa` displays the router’s RSA public keys, including when they were created, their name, their size in bits, and their raw hex data.

### What you should see

From `show ip ssh`, keeping only the key lines:

```text
SSH Enabled - version 2.0
IOS Keys in SECSH format(ssh-rsa, base64 encoded): EDGE.lab.local
Modulus Size : 2048 bits
```

From `show crypto key mypubkey rsa`, showing only the first lines of the `EDGE.lab.local` key (leaving out the rest of the hex data and the temporary `EDGE.lab.local.server` key):

```text
% Key pair was generated at: 12:29:32 UTC Dec 29 2026
Key name: EDGE.lab.local
Key type: RSA KEYS      2048 bits
 Storage Device: not specified
 Usage: General Purpose Key
 Key is not exportable. Redundancy enabled.
 Key Data:
  30820122 300D0609 2A864886 F70D0101 01050003 82010F00 3082010A 02820101
```

SSH version `2.0` is now enabled with the `2048`-bit key named `EDGE.lab.local`.

### Why this matters

Checking both commands confirms the domain name, RSA key, and SSH service are all in place and ready for encrypted logins.
