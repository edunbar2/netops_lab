# RHEL9 Guided Build: SELinux HTTPD Context Recovery with restorecon

## See the failure

Request `http://localhost/index.html` (`-s` hides progress output, and `-I` shows only the HTTP response headers). Then check the normal suspects: whether `httpd` is active and the standard Linux permissions on `/srv/labsite`.

On RHEL9_SRV:

```
curl -sI http://localhost/index.html
systemctl is-active httpd
ls -l /srv/labsite
```

### What you should see

The answer is HTTP `403` (Forbidden) although `httpd` is `active` and `index.html` is readable by everyone. That rules out the service and normal file permissions, so SELinux is the next suspect.

## Find the denial

Check that SELinux is `Enforcing` (`getenforce`), then search the audit log for recent denials (`-m AVC` filters for SELinux denials, and `-ts recent` looks at the last 10 minutes). Note the source context (`scontext`), target context (`tcontext`), and file name. If `ausearch` prints no matches, request the page again with `curl -sI http://localhost/index.html` so a fresh denial lands inside the 10-minute window.

On RHEL9_SRV:

```
getenforce
sudo ausearch -m AVC -ts recent
```

### What you should see

A denial showing `httpd_t` refused access to a file with type `user_home_t`.

## Compare the labels

Compare your path with the standard web directory (`-Z` shows SELinux labels and `-d` shows the directory itself, not its contents), and ask the policy database what default label your path should have (`matchpathcon`).

On RHEL9_SRV:

```
ls -Zd /srv/labsite /var/www/html
matchpathcon /srv/labsite/index.html
```

### What you should see

`/var/www/html` has type `httpd_sys_content_t`, while `/srv/labsite` has `user_home_t`. `matchpathcon` reports a non-web default type for `/srv/labsite/index.html`, so running `restorecon` alone would not give it `httpd_sys_content_t`.

## Add the persistent rule

Add a persistent `semanage fcontext` rule giving `/srv/labsite` and everything inside it type `httpd_sys_content_t`. (Unlike `chcon`, which only changes labels temporarily until the next relabel, a saved `fcontext` rule survives relabels.) Check existing local rules with `sudo semanage fcontext -l -C` — `-l -C` lists only local customizations instead of all built-in rules.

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

Your `/srv/labsite(/.*)?` rule is listed as a local customization with type `httpd_sys_content_t`.

## Relabel the path

Apply the new policy rule to the files on disk with a recursive, verbose `restorecon`, then confirm the labels with `ls -Z /srv/labsite`.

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

`restorecon` lists the files it relabels, and `ls -Z /srv/labsite` shows type `httpd_sys_content_t`.

## Verify the page and the policy

Load the page, run restorecon again, and look for new denials.

On RHEL9_SRV:

```
curl -s http://localhost/index.html
sudo restorecon -Rv /srv/labsite
sudo ausearch -m AVC -ts recent
```

### What you should see

The page returns `SELinux lab page` and the second `restorecon` prints nothing (meaning the files already match the saved policy). `ausearch` can still list the old denials from before your fix if less than 10 minutes have passed; compare their timestamps to confirm none are newer.
