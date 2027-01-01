# Why SELinux says no

Reading time: 3 minutes

Every Linux administrator eventually hits a puzzling moment: a web server returns “Permission denied” on a file that clearly exists, has the right owner, and even passes wide-open permissions like `chmod 777`. On Red Hat Enterprise Linux (RHEL) 9, the usual reason is **SELinux** (Security-Enhanced Linux).

Think of SELinux like a hospital’s badge and color-coded sticker system. Standard Linux permissions act like the door lock on a file room. Even if the door is unlocked, a security guard checks whether your staff badge matches the colored sticker on a folder before letting you open it. Technically, SELinux enforces **Mandatory Access Control (MAC)** in the kernel *after* standard Linux user and group permissions pass. Opening up file permissions never satisfies SELinux.

SELinux runs in one of three **modes**:

- **Enforcing:** the RHEL 9 default, which actively blocks policy violations and logs each denial.
- **Permissive:** allows actions to proceed but logs what *would* have been blocked, making it useful for troubleshooting.
- **Disabled:** turns SELinux off completely, with no enforcement and no logging, which is discouraged on production servers.

To decide what is allowed, SELinux attaches a four-part **security context** (label) to every running process, file, and port in the form `user:role:type:level`, such as `system_u:object_r:httpd_sys_content_t:s0`. On RHEL 9, the third part, **type**, drives **type enforcement**. Each confined service (one limited by SELinux policy) runs in a specific process type (domain) and may touch only approved file types. For example, a web server running as `httpd_t` may read files labeled `httpd_sys_content_t`, but SELinux blocks it from reading files labeled `user_home_t`.

```networks
title: Two checks before Linux allows a service to read a file
Step 1: Linux permissions | Owner, group, and mode bits | Must pass first | Even chmod 777 only clears Step 1
Step 2: SELinux type check | Process domain httpd_t | Allowed: httpd_sys_content_t | Blocked: user_home_t
caption: Both checks must succeed; a mismatched SELinux type triggers a denial even on world-readable files.
```

How do files end up with the wrong sticker? A classic trap is **`mv` versus `cp`**:

- **Copying (`cp`)** creates a new file that inherits the default SELinux label of the destination directory.
- **Moving (`mv`)** keeps the file’s original label. Moving a web page from a home directory into `/var/www/html/` brings its `user_home_t` label along, so the web server cannot read it.

SELinux stores expected path labels in its **file context policy**. Running **`restorecon`** resets a file’s label to match that policy (and for custom directories outside standard paths, administrators save a file context rule first (with `semanage fcontext -a -t httpd_sys_content_t '/srv/web(/.*)?'`) so relabels apply the right type). Finally, **SELinux booleans** act as policy switches that toggle optional behaviors, such as letting a web server make outbound network connections, without writing custom policy code.

## Words to know

- **Mandatory Access Control (MAC):** kernel-enforced security rules checked after standard Linux permissions pass.
- **SELinux mode:** whether SELinux blocks and logs denials (Enforcing), only logs them (Permissive), or is off (Disabled).
- **Security context:** the `user:role:type:level` label attached to processes, files, and ports.
- **Type enforcement:** policy rules deciding which process types (domains) may access which file types.
- **`restorecon`:** the command that resets file labels to match SELinux file context policy.
- **SELinux boolean:** an on/off switch toggling an optional SELinux behavior.

## Check yourself

### A web server fails to read a file even after someone runs chmod 777 on it. Why can SELinux still block access?

- [ ] Standard Linux file permissions are ignored completely on RHEL 9
- [x] SELinux enforces Mandatory Access Control in the kernel after standard permissions pass, so open file permissions do not override a label mismatch
- [ ] chmod 777 automatically switches SELinux into Disabled mode

Linux checks traditional owner, group, and mode permissions first, and then SELinux checks its Mandatory Access Control policy. If the process type is not allowed to read the file’s SELinux type, the kernel denies access regardless of chmod 777.

### You create a web page in your home directory and move it with mv into a web server folder. Why does SELinux block the web server from reading it?

- [x] Moving a file preserves its original user_home_t label instead of inheriting the destination directory’s web content label
- [ ] Moving a file removes its SELinux context completely
- [ ] The mv command is only permitted when SELinux is in Permissive mode

Unlike cp, which creates a new file that inherits the destination directory’s default label, mv keeps the file’s existing security context. Running restorecon resets the label to match the directory’s file context policy.

### What happens when SELinux is set to Permissive mode?

- [ ] SELinux blocks unauthorized actions silently without writing any logs
- [ ] SELinux disables all standard Linux user and group permissions
- [x] SELinux allows operations that violate policy while logging what would have been denied

Permissive mode leaves SELinux loaded and logs policy denials so you can diagnose issues without breaking live services.

### What does an SELinux boolean let an administrator do?

- [ ] Reset a moved file’s label back to its directory default
- [x] Turn an optional SELinux policy behavior on or off without writing custom policy modules
- [ ] Permanently bypass file context rules for every process on the server

Booleans are built-in policy switches for common optional behaviors, such as allowing a web server to initiate outbound network connections.
