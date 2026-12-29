# CRUD to HTTP methods

This lab has nothing to configure. On AUTO_WS the worksheet at `/root/ccna/api/rest_task.txt` maps Create, Read, Update and Delete to HTTP methods, and its pairs are wrong — these questions check the mapping.

### Which HTTP method asks an API to create a new item?

- [ ] GET
- [x] POST
- [ ] PUT
- [ ] DELETE

POST sends a new item to a collection and the server creates it, usually answering `201 Created`. The worksheet's `Create=GET` is wrong because GET only reads.

### Which HTTP method reads data without changing anything?

- [x] GET
- [ ] POST
- [ ] PATCH
- [ ] DELETE

GET is a safe method: it asks for a copy of the item and changes nothing on the server. The worksheet's `Read=POST` is wrong because POST creates rather than reads.

### Which HTTP method replaces an existing item with the version the client sends?

- [ ] GET
- [ ] POST
- [x] PUT
- [ ] DELETE

PUT sends the whole representation of the item to its URL and replaces what is there; PATCH changes only the fields that are sent. The worksheet's `Update=DELETE` is wrong because DELETE removes the item.

### Which HTTP method asks the server to remove an item?

- [ ] GET
- [ ] POST
- [x] DELETE
- [ ] PUT

DELETE asks the server to remove the item at the URL, often answering `204 No Content`. The worksheet's `Delete=PATCH` is wrong because PATCH updates the item and leaves it in place.
