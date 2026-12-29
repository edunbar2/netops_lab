# Northbound and southbound controller APIs

This lab has nothing to configure. On `AUTO_WS`, read `/root/ccna/api/rest_task.txt` and check how it describes a controller’s APIs.

### What is wrong with the proposed statement in `/root/ccna/api/rest_task.txt`?

- [ ] It leaves out the controller altogether
- [ ] It claims controllers only work with wireless access points
- [x] It swaps northbound and southbound API roles
- [ ] It says applications cannot use APIs

The note says northbound connects controllers to devices and southbound connects applications to controllers. Those two roles are backwards.

### What uses a controller’s northbound API?

- [x] Applications and scripts that talk to the controller
- [ ] Switches sending frames straight to each other
- [ ] Power supplies inside the rack
- [ ] Unused ports kept in shutdown mode

Picture applications at the top, the controller in the middle, and network devices at the bottom. Facing up (north), the northbound API lets apps and scripts ask the controller for data or changes.

### What does a controller’s southbound API talk to?

- [ ] End users’ web browsers
- [ ] Billing spreadsheets outside the network
- [ ] Only the local PC’s screen
- [x] Network devices such as routers and switches

Facing down (south) from the controller, the southbound API lets the controller send settings to and read status from the routers and switches it manages.
