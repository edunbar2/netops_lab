# NetOps Labs Roadmap

NetOps Labs should let someone pick a track, choose a lab, complete it and clean it up without ever opening GNS3. GNS3 stays as the engine that runs the devices. What gets replaced is its interface: learners stop needing it at release 0.5.0, and everyday work no longer needs it at 1.0.0.

NetOps Labs is becoming a training platform that introduces people to IT and also serves advanced users. It is primarily for students, and potentially a larger audience. Networking stays the deepest subject, with complete coverage as a goal.

The interface moves into the browser at 0.5.0, before large features are added. People can then use it without installing anything, and new screens are not built twice.

| Release | Milestone | Outcome |
| --- | --- | --- |
| 0.4.1 | Reliable labs | Build labs proven on a real GNS3 server |
| 0.5.0 | In the browser | From picking a track to cleanup in one place |
| 0.5.1 | Checked work | Automatic pass or fail, progress, and CCNA Foundations finished |
| 0.5.2 | Existing content complete | Every existing lab, walkthrough and lesson verified |
| 0.5.3 | Shared | Accounts, limits and mentor tools |
| 0.6 | Learn from real people | Fixes from student use, and tracks beyond networking |
| 0.7 | Realistic practice | Packet capture, random faults and exam practice |
| 0.8 | Deeper tracks | Network Automation, more labs and longer projects |
| 0.9 | Build your own | Build and edit any topology |
| 1.0.0 | Proven | A stable platform that replaces the GNS3 interface |

The order matters more than the version numbers, and no dates are set. Numbering restarted at 0.4.1, the first tagged release; 1.0.0 is the full replacement. Everything listed under the releases before it is in place by then.

0.4.1, 0.5.0 and 0.5.1 are released, and 0.5.2 is the current release. Students get access at 0.5.3, after 0.5.2 has confirmed that all existing content is complete.

## Where the app stands today

[The learning site](LEARNING_SITE.md) takes a learner from picking a track to cleanup in the browser. Much of the content for it still has to be written. Checked on December 29, 2026, with the 0.5.1 release.

| Step | Today on the site | Missing |
| --- | --- | --- |
| Pick a track | Six ordered paths: CCNA Foundations, CCNP ENCOR, CCNP ENARSI, Network Troubleshooting, Secure Enclave Networking and RHEL9 Operations. A learner can join several under My tracks | The new tracks |
| Choose a lab | Each path shows what comes next. Of the 237 labs, 199 are in a path and the other 38 are extra practice. A search page finds any of them, and no title gives the fault away | |
| Read a lesson | Fifty-five lessons with quick questions. CCNP ENCOR, CCNP ENARSI, Network Troubleshooting, Secure Enclave and RHEL9 have every planned lesson | The lessons still planned for CCNA Foundations |
| Build the lab | One Start button, with progress for each device and several devices set up at once | |
| Follow the steps | 73 of the 237 labs have their own steps, including 53 of the 61 on the CCNA path and its extra practice. Every build lab walkthrough gives the commands | A walkthrough for every lab, with both reviews |
| Use the consoles | Live terminals, the ASAv screen, a clickable diagram, and commands to copy or send | |
| Check the work | “Check my work” on 83 labs, including every build lab and every lab on the CCNA path except its skill check lab | Pass or fail for the other labs |
| Clean up | Finish saves notes and removes the lab from GNS3. Discard removes it and saves nothing. Start over redoes one device or the whole lab, and checkpoints put one router or switch back to saved settings | |
| Track progress | One record of lessons and labs, progress in each module, a suggested next lab, a CCNA skill check, and a return to the same step | A separate record for each person |

Topologies can only be viewed, not changed. Editing a topology, snapshots, packet capture and managing device templates still need GNS3.

## 0.4.1 Reliable labs

Finish the stabilization work. The desktop app has been removed, so the lab generator is checked through the command line and the learning site.

**Scope:** merge the open lab fixes, move the affected campus labs to a switch image that works, and test the remaining build labs on GNS3.

**Done when:**

- All 25 build labs have been completed on a real server by following their written steps.
- A sample of troubleshooting labs from every track that has them starts with the intended fault and can be solved.

## 0.5.0 The learner's path in the browser

A learner goes from choosing a track to a cleaned-up server in one browser window. This version is for one person on a private network.

- **Interface:** a new design, built around learning paths. A home page resumes where the learner left off, and track pages and lessons are easy to read. It has light and dark themes, keyboard access, and layouts for laptop and tablet widths. The page designs were approved on December 27, 2026.
- **Front end:** SvelteKit, talking to a Python service that reuses the existing lab-building code.
- **Servers:** the app keeps a list of GNS3 servers and records where each lab runs. It uses one at first, but never assumes there is only one.
- **Guided tracks:** each track opens as a path instead of a filtered list. Modules come in order, each with a short introduction, its goals, a mix of lessons and labs, estimated times and a clear next step. Search across all labs stays. Labs that repeat a topic, or wait for a repair, are listed as extra practice.
- **My tracks:** a learner can join several tracks at once. Each shows where they left off and what's next, the home page leads with the last one used, and a lab that is in two tracks counts as done in both.
- **Two CCNP paths:** CCNP Enterprise is split into an ENCOR path and an ENARSI path.
- **Lessons without a lab:** introductory ideas such as IP addressing and VLANs get a lesson page of their own. Each sits just before the first lab that needs it and ends with a few quick questions. Labs link back to the lesson instead of repeating it. Lessons need no devices on the server, and they get the same writing review as walkthroughs.
- **Lab page:** one Start button, steps beside a real terminal, the ASAv screen in the page, reset, and a Finish button that saves notes and removes the lab from GNS3.
- **Two ways to take a lab:** Guided explains every step. Challenge gives hints that open one at a time, with the full walkthrough at the end.
- **Lab titles:** troubleshooting labs are titled the way a user would report the problem, such as "My PC is plugged in, but nothing loads". Beginner paths and Guided mode also name the topic the lab teaches. Challenge mode and the Network Troubleshooting track hide the topic until the lab is finished. Longer build labs are titled as the job to do, because that gives nothing away.
- **Resume:** return to a lab exactly where it was left.
- **Clickable diagram:** select a device to open its console.
- **Copy or send a command:** straight from a step to the right device.
- **Faster starts:** show build progress and set devices up in parallel.

**Done when:**

- All five existing tracks open as ordered paths (CCNP Enterprise as two, ENCOR and ENARSI), and every lab belongs to a path or to extra practice.
- A newcomer can start the right first lab without being told where to click.
- One lab from each of those tracks can be completed without opening GNS3, a VNC viewer or the lab files.
- A troubleshooting lab can be taken in Guided or Challenge mode, and Challenge never shows the answer early.
- The VLAN trunk lab starts in clearly less time than in 0.4.1, and shows its progress while it builds.
- Finishing a lab leaves none of its devices or projects on the server.
- Closing the browser mid-lab loses nothing, and the learner returns to the same step.

## 0.5.1 Checked work and progress

- **Check My Work:** reads the devices and explains what still fails without giving the answer away. The catalog describes expected results in sentences, so each lab needs [checks the app can run](LAB_CHECKS.md). Checks test the outcome, such as a route or a ping, so that any valid solution passes.
- **Progress:** kept for each track, with a suggested next lab.
- **Checkpoints:** undo a mistake or reset one device without rebuilding the lab. GNS3's own snapshots need the whole lab stopped first, so checkpoints save and restore device configurations instead.
- **Skill check:** a few quick questions for each module of a track, which suggest where to start. CCNA Foundations has the first one, and other tracks can get theirs without new code.

**Done when:**

- CCNA Foundations is finished: all eight planned lessons, and a reviewed walkthrough for each of the 60 labs on its path and in its extra practice, except the seven held for CCNA v2.0.
- Every build lab and each of those 60 CCNA labs has checks. A lab whose check isn’t ready when everything else is gets it in 0.5.2, and the release notes say so.
- Each check fails on the starting lab and passes on the finished one, on a real server.
- Labs without checks say so clearly.
- A learner can return one device to a checkpoint while the others keep running.
- At least one track has a skill check that places a learner in the right module.

## 0.5.2 Existing content complete

Every existing walkthrough, lab and lesson is finished and verified before any student gets access.

**Scope:** the 237 labs in the five existing tracks, and the lessons those tracks need. The new foundation tracks are not part of it, because they belong to 0.5.3 and later.

**Done when:**

- Each of the 237 labs meets every point under "A lab is done when" below, including both reviews and automatic checks. A lab that isn't worth finishing is removed, if the maintainer agrees.
  - Skill check labs need a check and hints, but no walkthrough, which would give the answers away.
  - Seven CCNA labs move to the CCNA v2.0 update and get their walkthroughs there: `ccna_svc_ntp_wrong_server`, `ccna_auto_rest_wrong_http_verb`, `ccna_auto_crud_mapping`, `ccna_auto_api_auth_type`, `ccna_auto_json_invalid`, `ccna_auto_controller_roles` and `ccna_wifi_guest_isolation_requirement`.
  - The hands-on review may replay the walkthrough's commands on a real server, if someone other than the writer then reads the output as a student would. It also checks the lab's hints against that output. An ASAv step that can't be replayed is checked by hand.
- After a lab loads, each device's settings are compared with what was sent, and a difference is reported.
- Each existing track has a written list of the lessons it needs. All of them are written, have quick questions and have passed the writing review.
- Each track has been taken on the site from its first item to its last, in order, on a real server.
- A report lists every lab and lesson with what it still lacks, and shows nothing missing.

## 0.5.3 Shared

Several people can use the same installation without seeing or breaking each other's labs. Accounts open only after 0.5.2 is done.

- **Accounts and limits:** invited accounts, private labs and progress, a limit on running labs, automatic shutdown of forgotten labs, and choosing a server by its free memory.
- **Mentor tools:** assign labs, leave notes on a learner's work, see progress and where someone gets stuck, and join a console to help.
- **"This step confused me" button:** reports the lab and step, so the walkthroughs that need work are easy to find.
- **Help desk basics:** IT Foundations covers taking a ticket, asking the right questions and common "it won't connect" problems. No Windows machines are needed.
- **Per-person permissions:** an admin can allow a person to use a restricted track or lab. Everyone else sees it as locked.

Learners only ever connect to NetOps Labs, which talks to GNS3 for them. GNS3 2.2 is often run without a login, so it should never be reachable by learners or from the internet. Anyone hosting labs for other people also needs to check that the license of each device image allows it.

**Done when:**

- IT Foundations and Linux Foundations are complete.
- Two people can run the same lab at once, and neither can open the other's.
- When the server is full, a learner is told to wait and running labs are unaffected.
- An outsider cannot reach GNS3 or a device console directly.
- A mentor can assign a lab, and see when the learner finishes it or gets stuck.
- A learner completes a lab from their own home with no help on setup.

## 0.6 Learn from real people

- Fix what the first students get stuck on.
- Troubleshooting Foundations.
- Update the CCNA path for v2.0, which replaces v1.1 on February 3, 2027.
- Back up and restore accounts and progress.
- **Linux and services:** web servers, DNS, databases and backups, following on from Linux Foundations.
- **Help desk and Windows:** accounts, password resets and shared folders, taught on a Samba domain controller, so no Windows license is needed.
- **Windows labs:** Windows Server, Active Directory and group policy, built first for the maintainer's own use on Microsoft's evaluation copies. Students get them only after Microsoft agrees in writing. NetOps Labs never includes Windows itself: whoever runs the server adds their own copy, as with the Cisco images.

**Done when:**

- The main problems found by the first students are fixed.
- A backup has been restored successfully.
- Each new track that students can use has been completed from its first lesson to its last lab.

## 0.7 Realistic practice

- Packet capture in the browser.
- Link delay and loss, for "it's slow" tickets.
- Exam practice: a timed lab with no hints and a score at the end.
- Random faults, so a lab can be repeated without knowing the answer.
- Security Foundations.

**Done when:** a learner can capture traffic in the browser, take a timed exam, and repeat a lab with a different fault.

## 0.8 Deeper tracks

- Network Automation.
- More RHEL9 and Network Troubleshooting labs, plus the missing EIGRP, MPLS and DMVPN labs.
- Longer projects, such as building a small company's network over several labs.

**Done when:** Network Automation has guided builds, the listed gaps have labs, and one project can be finished from end to end.

## 0.9 Build your own

Build, change and save any topology in NetOps Labs, and turn one into a lab.

**Scope:** add, move, cable and remove devices; snapshots; import and export; device templates; saving a topology as a new lab; a lab editor in the browser for changing text, steps and configuration and previewing the result; and sharing a lab as a file someone else can import.

**Done when:**

- A new topology can be built, configured, saved, reopened and published as a lab without opening GNS3.
- A GNS3 project made elsewhere can be opened and edited.
- A shared lab can be imported into another installation.

## 1.0.0 Proven

No big new features. This release makes NetOps Labs a full replacement for the GNS3 interface.

**Done when:**

- The maintainer has gone a month without needing the GNS3 interface. Installing the server and adding device images may still happen outside the app.
- The setup guide, upgrades and security have been reviewed.

## Lab content, alongside every release

Every lab should walk the student through all the steps it takes, in plain language. Today 73 of the 237 distinct labs have their own steps, and not all of those have had both reviews.

- **Modular labs:** each lab has its own folder with its description, walkthrough, starting and finished configuration, and later its checks. Topologies, lessons and track paths are separate files. Adding a lab should need no change to the app's code.
- **Full walkthroughs:** each step says what to do, why, on which device, which commands to use and what the student should see. Troubleshooting labs walk through the diagnosis as well as the fix. New tracks are written this way from the start. Existing labs are rewritten track by track, starting with CCNA Foundations.
- **Two separate reviews:** neither reviewer wrote the walkthrough. The writing review looks for skipped steps, unexplained terms and stiff wording. The hands-on review follows the steps on a real server exactly as a student would. A lab is published only after both sets of findings are resolved.
- **New labs:** 176 of the distinct labs are troubleshooting and 25 are guided builds, so new work should favor guided builds.

**A lab is done when:**

- It has its own folder and passes the automatic catalog checks.
- Its walkthrough has passed both reviews.
- Troubleshooting labs also have hints for Challenge mode.
- From 0.5.1, the app can check it.

Content also improves with every release:

- Map every networking lab to the exam topics, to show what's missing.
- Give every track the same shape: lessons, guided labs, challenges, then a final project.
- Use the "This step confused me" reports to choose what to rewrite.

## Tracks

The five existing tracks stay: CCNA Foundations, CCNP Enterprise, Secure Enclave Networking, Network Troubleshooting and RHEL9 Operations. Four foundation tracks give students and interns a gentle way in, in this order:

| Track | Covers | Leads into |
| --- | --- | --- |
| 1. IT Foundations (new) | How computers, networks and services fit together: IP addresses, DNS, DHCP, web servers, reading logs, writing a good ticket | The other foundation tracks |
| 2. Linux Foundations (new) | Command line, files, permissions, services, networking with nmcli, simple scripts | RHEL9 Operations |
| 3. Troubleshooting Foundations (new) | A repeatable method, practiced on small broken setups that mix Linux and networking, including packet captures | Network Troubleshooting |
| 4. Security Foundations (new) | SSH keys, firewalls, least privilege, patching, spotting suspicious activity in logs and captures | Secure Enclave Networking |

Each track opens with lessons, and labs begin once there is something to practice. Troubleshooting labs read like a real ticket, such as "I can't open the intranet". The first two tracks are finished before students join at 0.5.3, Troubleshooting Foundations at 0.6 and Security Foundations at 0.7. RHEL9 Operations (8 labs) and Network Troubleshooting also need more labs, and CCNP ENARSI has only one for EIGRP and none for MPLS or DMVPN.

**Linux and services (new):** web servers, DNS, databases and backups, after Linux Foundations. It arrives at 0.6.

**Help desk and Windows (new):** help desk basics start in IT Foundations at 0.5.3, and the track itself arrives at 0.6, as described there.

**Network Automation (new):** the first labs use Ansible to configure RHEL servers and Cisco switches. Later labs add configuration backup, checks before and after a change, Python and device APIs. The catalog has 29 automation labs, but nearly all ask the student to find a fault or read output, so this track needs new guided builds.

**Linux machines in the labs:** student labs use Rocky Linux 9 as full virtual machines, so that nmcli, systemd, firewalld and SELinux behave as they do on RHEL. Plan for about 2 GB of memory each and one or two per lab. Measured on GNS3, a server uses less than 500 MB in the RHEL9 labs and starts in about half a minute. The eight RHEL9 labs already run on it, see [the image guide](ROCKY9_LAB_IMAGE.md). Alpine and VPCS only play background hosts.

## After 1.0.0

- **DevOps:** beyond Network Automation, such as Git and containers.
- **Security operations:** reading logs, spotting attacks and responding.
- **Cloud basics.**
- **AI tutor:** answers questions about the current lab and gives hints without giving away the solution.
- **Data Center track:** Nexus switching, vPC and VXLAN.

## Not planned

- Payments, public sign-up, or a phone version.
- Replacing GNS3's engine. NetOps Labs still needs a GNS3 server.
- Full labs for SD-WAN and Catalyst Center, which need Cisco's large controllers.
- Full ISE labs before 1.0.0. FreeRADIUS teaches 802.1X first. ISE may come later as an option for people with their own copy, if Cisco's license allows it.
