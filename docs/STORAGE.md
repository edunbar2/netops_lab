# What the site needs from storage

This is the same for every site, whatever cluster or computer it runs on. How a site provides it is up to the site.

## What a site provides

| | Data volume | Backup location |
| --- | --- | --- |
| Holds | The live database, and files of running labs | Finished copies of the database |
| Folder in the container | `/data` | `/backup` |
| Storage | A block or local disk. **Not NFS or SMB** | Anything that can be mounted as a folder, also NFS or SMB |
| Used by | One pod at a time (`ReadWriteOnce`) | Can be shared by several sites |
| Size | 5 GB | 5 GB |
| Access | User 10001 can read and write | User 10001 can read, write, rename and delete |

The backup location should be on other hardware than the data volume. Otherwise one broken disk takes both.

SQLite needs file locks that work. On network shares they often don't, and two writers can then damage the database. A backup is a finished file that nobody writes to any more, so there it does not matter.

## What the site does

- **Everything worth keeping is in the data folder.** The container can be replaced at any time.
- **It backs up by itself:** every night after 3 in the site's time zone (`TZ`), and before it first runs a new version. If it was off at night, it catches up.
- **It checks every copy** by reading it back from the backup location, and keeps the newest 14 of its own. It never touches other files there.
- **It says when backups stop.** The home page shows a notice after a failed backup, or when the newest copy is older than 36 hours. The reason is in the site's log. `/api/status` gives the same answer to a monitoring tool.
- **It does not rely on features of one cluster**, such as volume snapshots.

A failed backup does not stop the site, also not before an update. But the pod only starts when the backup location can be mounted, so a share that is away can delay a restart.

## Restore

Pick a copy, or say `latest`. The copy is checked first, and the site uses it once it starts again.

On Kubernetes, with your own namespace after `-n`:

```bash
kubectl -n netops-labs exec deployment/netops-labs -- python -m netops_labs.learning.backup list
kubectl -n netops-labs exec deployment/netops-labs -- python -m netops_labs.learning.backup restore latest
kubectl -n netops-labs rollout restart deployment/netops-labs
```

The database that was replaced stays in the data folder as `replaced-by-restore.sqlite3`, until the next restore.

**When the site doesn't start,** there is no pod to run the command in. Name the copy in the setting `NETOPS_RESTORE` instead, and the site restores it before it opens the database. This also goes back to an older version, which can't read a database that a newer one has changed:

```bash
kubectl -n netops-labs set env deployment/netops-labs NETOPS_RESTORE=learning-home-20270101-080000.sqlite3
```

Each copy is restored only once, so the setting can stay without undoing later work. If the copy is missing or damaged, the site doesn't start, and its log says why. To use the same copy a second time, use the `restore` command, or give the file a new name in the backup folder.

**On a new cluster,** install the site as usual, with the same backup location or with the copy placed in the new one. Then do the same. A copy from a site with another name works too, by its file name.

Labs run on the GNS3 server and are not part of a backup. A lab that was started after the copy was made keeps running there, but the site no longer knows it. Remove it in GNS3: its project is called `NetOpsLabs_<site>_<lab>_…`.

## Why SQLite

One site runs one copy of the app, and SQLite handles that for a group of students. Another database would mean a server to run and look after at every site. It is worth another look for hundreds of learners, or for more than one copy of the app at once.
