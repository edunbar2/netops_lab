# “I can’t log in to one of the core devices”

## See that login depends on TACACS+ alone

Check the AAA section of `CORE2`’s running configuration. Keep your console session open while you work so you cannot lock yourself out.

On CORE2:

```
show running-config | section aaa
```

### How it works

(AAA, TACACS+, default versus named method lists, and local fallback are explained in the lesson *How a device checks who you are*. `| section` is explained in “This router isn’t talking to its neighbor”.)

- `aaa new-model` turns on the AAA framework.
- `aaa authentication login default ...` sets the default login method list, tried from left to right.
- `aaa session-id common` tells IOS to use the same session ID across related AAA records for a login.

### What you should see

```text
aaa new-model
aaa authentication login default group tacacs+
aaa session-id common
```

The `default` login method list contains only `group tacacs+`, with no `local` fallback after it.

### Why this matters

If the TACACS+ server cannot be reached, `CORE2` has no backup method to check logins, so remote access fails completely.

## Add local fallback to the login list

Remove the single-method `default` login line and replace it with one that tries `group tacacs+` first and falls back to `local`.

On CORE2:

```
configure terminal
no aaa authentication login default group tacacs+
aaa authentication login default group tacacs+ local
end
```

### How it works

- `no aaa authentication login default group tacacs+` removes the old default login method list.
- `aaa authentication login default group tacacs+ local` sets the default list to try the TACACS+ server group first and fall back to the device’s local user accounts only if TACACS+ does not answer. (A server that responds and rejects a bad password does not trigger fallback.)

### What you should see

The prompt returns to `CORE2#` after `end`, with no error messages. (You may see unrelated `DOT1X` `%AAA-6-METHOD_LIST_STATE` status messages appear; you can ignore them.)

### Why this matters

Adding `local` after `group tacacs+` keeps central authentication as the first choice while preventing a lockout when the TACACS+ server is down or unreachable.

## Prove that it’s fixed

Check the AAA section of `CORE2`’s running configuration again.

On CORE2:

```
show running-config | section aaa
```

### What you should see

```text
aaa new-model
aaa authentication login default group tacacs+ local
aaa session-id common
```

`aaa new-model` is still enabled, and the `default` login line now reads `aaa authentication login default group tacacs+ local`.

### Why this matters

`CORE2` will now try TACACS+ first and fall back to local usernames if TACACS+ stops responding.
