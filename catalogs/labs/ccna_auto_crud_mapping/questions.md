# Match CRUD actions to HTTP methods

This lab has nothing to configure. On `AUTO_WS`, read `/root/ccna/api/rest_task.txt` and check its proposed mapping between CRUD actions and HTTP methods.

### In the proposed mapping in `/root/ccna/api/rest_task.txt`, which action is wrongly paired with `DELETE`?

- [ ] Create
- [ ] Read
- [x] Update
- [ ] Delete

The worksheet proposes `Update=DELETE`. That is dangerous because `DELETE` removes an item instead of changing it.

### Which list correctly pairs every CRUD action with its HTTP method?

- [ ] Create=`GET`, Read=`POST`, Update=`DELETE`, Delete=`PATCH`
- [x] Create=`POST`, Read=`GET`, Update=`PUT`/`PATCH`, Delete=`DELETE`
- [ ] Create=`DELETE`, Read=`PUT`, Update=`GET`, Delete=`POST`
- [ ] Create=`PATCH`, Read=`DELETE`, Update=`POST`, Delete=`GET`

`POST` creates a new item, `GET` reads data without changing it, `PUT` or `PATCH` updates an item, and `DELETE` removes it.

### When updating an existing item, how is `PATCH` different from `PUT`?

- [ ] `PATCH` only reads the item and never changes it
- [ ] `PATCH` removes the item after saving a copy
- [x] `PATCH` changes only the fields you send, while `PUT` replaces the whole item
- [ ] `PUT` can only run over HTTP without encryption

Use `PUT` when sending the full replacement for an item, and `PATCH` when you only want to update part of it.
