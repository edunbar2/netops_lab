# Pick the right HTTP method for reading

This lab has nothing to configure. On `AUTO_WS`, read `/root/ccna/api/rest_task.txt` and decide which HTTP method matches the task.

### What does the task in `/root/ccna/api/rest_task.txt` ask the REST API to do?

- [ ] Delete an old router configuration
- [ ] Create a brand-new user account
- [x] Retrieve interface state
- [ ] Replace every VLAN on a switch

The note says: `Task: retrieve interface state from a REST API.` It only wants to read information, not change anything.

### Which HTTP method should replace the proposed `POST` for this task?

- [x] `GET`
- [ ] `PUT`
- [ ] `PATCH`
- [ ] `DELETE`

`GET` reads data without changing anything on the device or server, so it is the right method for retrieving interface state.

### Why is `POST` a poor match for this task?

- [ ] `POST` only works when reading JSON files on a local disk
- [ ] `POST` cannot travel over HTTPS
- [ ] `POST` automatically deletes the interface after reading it
- [x] `POST` is meant to create or submit data, not just read it

In REST APIs, each HTTP method signals your intent. `POST` sends new data to create or trigger something, while `GET` asks to look at existing data.
