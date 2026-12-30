# RHEL9 Guided Build: SELinux HTTPD Context Recovery with restorecon

## See the failure

Request the page (`-s` hides progress output, and `-I` shows only the HTTP headers). Then check the normal suspects: the service and the file permissions.

On RHEL9_SRV:

```
curl -sI http://localhost/index.html
systemctl is-active httpd
ls -l /srv/labsite
```

### What you should see

The answer is 403 although httpd runs and the file is readable for everyone.

## Find the denial

Check that SELinux is `Enforcing` (`getenforce`) and search the audit log for recent denials (`-m AVC` picks SELinux denials, and `-ts recent` looks at the last 10 minutes). Note the source type, the target type and the file.

On RHEL9_SRV:

```
getenforce
sudo ausearch -m AVC -ts recent
```

### What you should see

You see httpd_t denied on a file with type user_home_t.

## Compare the labels

Compare your path with the standard web directory (`-Z` shows SELinux labels and `-d` shows the directory itself, not its contents), and ask the policy database what default label your path should have (`matchpathcon`).

On RHEL9_SRV:

```
ls -Zd /srv/labsite /var/www/html
matchpathcon /srv/labsite/index.html
```

### What you should see

The policy has no web type for /srv/labsite, so restorecon alone cannot fix it.

## Add the persistent rule

Use `semanage fcontext` with the type `httpd_sys_content_t` and a pattern that covers the directory and everything in it. `-l -C` lists only local customizations instead of all built-in rules.

On RHEL9_SRV:

```
sudo semanage fcontext -l -C
```

### How it works

`-a -t` adds a rule with that type. `'/srv/labsite(/.*)?'` is a regular expression matching `/srv/labsite` itself and anything inside it; single quotes stop the shell from interpreting the parentheses and `?`.

### Commands to enter

The rule tells SELinux what the label of this path should be, so that a later relabel keeps it.

On RHEL9_SRV:

```
sudo semanage fcontext -a -t httpd_sys_content_t '/srv/labsite(/.*)?'
```

### What you should see

Your rule is listed as a local customization.

## Relabel the path

Apply the rule with a recursive, verbose `restorecon`.

On RHEL9_SRV:

```
ls -Z /srv/labsite
```

### Commands to enter

`semanage fcontext` only updates the policy rule; `restorecon` applies it to files on disk (`-R` recursive, `-v` prints each change).

On RHEL9_SRV:

```
sudo restorecon -Rv /srv/labsite
```

### What you should see

The files have the type `httpd_sys_content_t`.

## Verify the page and the policy

Load the page, run restorecon again, and look for new denials.

On RHEL9_SRV:

```
curl -s http://localhost/index.html
sudo restorecon -Rv /srv/labsite
sudo ausearch -m AVC -ts recent
```

### What you should see

The page returns `"SELinux lab page"` and the second relabel prints nothing. The search can still list the old denials from before your fix (if less than 10 minutes have passed). Compare their times: none is newer.
