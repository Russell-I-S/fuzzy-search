# Fuzzy Search
Fuzzy Search microservice for PNW Monoliths CS361.

A small search service that any of our sites can use. A site makes a collection (bags,
devices, workouts...), picks which fields to search, and adds, updates and removes items as
its own data changes. Searching returns the closest matches first, each with a 0-100 score,
even when the search is misspelled, only part of a name, or has the words in a different
order ("speedy monogrm" finds "Speedy 30 Monogram"). Collections are saved to `data.json`
so they're still there after the service restarts. Uses Python and Flask.

- Base URL: `http://127.0.0.1:5047`
- Communication: REST API (JSON in, JSON out)

## Running it

1. Open a terminal in this folder
2. Make a virtual environment: `python -m venv .venv`
3. Turn it on: `.venv\Scripts\activate.bat` (Command Prompt), `.venv\Scripts\Activate.ps1` (PowerShell), or `source .venv/bin/activate` (Mac/Linux)
4. Install Flask: `python -m pip install -r requirements.txt`
5. Start the service:
```sh
cd src
python app.py
```
The service runs at http://127.0.0.1:5047

## How to request data

| What | Method and path | Body | Write key? |
| ---- | --------------- | ---- | ---------- |
| make a collection | `POST /collections` | `{"name": "bags", "fields": ["name", "serial"]}` | no |
| add or update an item | `PUT /collections/<name>/items/<id>` | the item, like `{"name": "Alma BB"}` | yes |
| remove an item | `DELETE /collections/<name>/items/<id>` | none | yes |
| get one item | `GET /collections/<name>/items/<id>` | none | no |
| search | `GET /collections/<name>/search?q=<words>&limit=10` | none | no |

- `fields` is the list of item fields the search looks at.
- Making a collection sends back its `write_key`. That's the only time you get it, so keep
  it on your server (in your `.env`). Send it in an `X-Write-Key` header to add, update or
  remove items.
- `PUT` replaces the whole item, so an update needs every field, not just the changed one.
- `limit` is optional and defaults to 10.

Example request (Python):

```python
import json
import urllib.request
import urllib.parse
import urllib.error

# make the collection once and save the key it sends back
body = {"name": "bags", "fields": ["name", "serial"]}
request = urllib.request.Request("http://127.0.0.1:5047/collections", data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
write_key = json.loads(urllib.request.urlopen(request).read().decode("utf-8"))["write_key"]

# add an item
item = {"name": "Speedy 30 Monogram", "serial": "SN4521"}
request = urllib.request.Request("http://127.0.0.1:5047/collections/bags/items/bag-7", data=json.dumps(item).encode("utf-8"),
                                 headers={"Content-Type": "application/json", "X-Write-Key": write_key}, method="PUT")
urllib.request.urlopen(request)

# search
search_url = "http://127.0.0.1:5047/collections/bags/search?q=" + urllib.parse.quote("speedy monogrm")
```

## How to receive data

Everything comes back as JSON in the response to the same request.

- Search: `200` with the matches, highest score first. Nothing matching is still a `200`, just
  with an empty `results` list. Items scoring under 60 are left out.
```json
{"query": "speedy monogrm", "results": [
  {"id": "bag-7", "score": 96, "item": {"name": "Speedy 30 Monogram", "serial": "SN4521", "id": "bag-7"}}
]}
```
- Make a collection: `201` with `{"name": ..., "fields": [...], "write_key": "..."}`
- Add/update an item: `200` with `{"saved": {...the item...}}`
- Remove an item: `200` with `{"removed": "<id>"}`
- Errors: JSON `{"error": "<what went wrong>"}` with one of these codes:
  - `400` bad body, missing fields, or an empty search
  - `401` missing or wrong write key
  - `403` the write key belongs to a different collection
  - `404` no collection or item with that name or id
  - `409` a collection with that name already exists

Example of receiving (Python):

```python
try:
    with urllib.request.urlopen(search_url) as response:
        data = json.loads(response.read().decode("utf-8"))
        for result in data["results"]:
            print(result["score"], result["item"]["name"])

except urllib.error.HTTPError as error:
    # 400/401/403/404 errors end up here, the body has the error message
    problem = json.loads(error.read().decode("utf-8"))
    print(error.code, problem["error"])
```

The full test program is in `test_program.py`. Start the service, then run
`python test_program.py` from this folder. It runs the cases for both user stories plus the
write key and error checks, and prints PASS or FAIL for each one.

## UML sequence diagram

```mermaid
sequenceDiagram
    actor Client as Test program
    participant API as fuzzy-search
    participant File as data.json

    Client->>API: POST /collections (name, fields)
    API->>File: save_data()
    API-->>Client: 201 with write_key

    Client->>API: PUT /collections/bags/items/bag-7 (item + X-Write-Key)
    API->>API: check_key()
    alt key is right
        API->>File: save_data()
        API-->>Client: 200 saved item
    else no key or wrong key
        API-->>Client: 401 or 403 JSON error
    end

    Client->>API: GET /collections/bags/search?q=speedy monogrm
    API->>API: score_item() for every item
    API-->>Client: 200 results sorted by score
```
