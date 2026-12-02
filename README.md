# fuzzy-search

Flask microservice that searches a saved collection of items and finds the closest matches, even with typos, partial names, or words out of order.

## Run

```sh
python -m venv .venv
.venv\Scripts\activate.bat
pip install -r requirements.txt
cd src
python app.py
```

Runs on http://127.0.0.1:5047. Test it with `python test_program.py` from this folder.

## How to request data

| Method | Path | Body | Needs `X-Write-Key` header |
| ------ | ---- | ---- | -------------------------- |
| POST | `/collections` | `{"name": "bags", "fields": ["name", "serial"]}` | no |
| PUT | `/collections/<name>/items/<id>` | the item, like `{"name": "Alma BB"}` | yes |
| DELETE | `/collections/<name>/items/<id>` | none | yes |
| GET | `/collections/<name>/search?q=<words>&limit=10` | none | no |

Making a collection gives back a `write_key`. Save it, you need it to add or remove items.

```python
import json, urllib.request, urllib.parse

url = "http://127.0.0.1:5047/collections/bags/search?q=" + urllib.parse.quote("speedy monogrm")
response = urllib.request.urlopen(url)
```

## How to receive data

Responses are JSON. A search returns matches sorted by score (0-100). No matches is still a 200 with an empty list.

```python
data = json.loads(response.read().decode("utf-8"))
for result in data["results"]:
    print(result["score"], result["item"]["name"])
```

```json
{"query": "speedy monogrm", "results": [{"id": "bag-7", "score": 97, "item": {"name": "Speedy 30 Monogram"}}]}
```

Errors come back as `{"error": "..."}` with 400 (bad request), 401 (missing or wrong key), 403 (key for a different collection), 404 (not found), or 409 (collection already exists).

## UML sequence diagram

```mermaid
sequenceDiagram
    actor Client as Test program
    participant API as fuzzy-search

    Client->>API: PUT /collections/bags/items/bag-7 (item + X-Write-Key)
    alt key is right
        API-->>Client: 200 saved
    else no key or wrong key
        API-->>Client: 401 or 403 error
    end

    Client->>API: GET /collections/bags/search?q=speedy monogrm
    API->>API: score_item() for each item
    API-->>Client: 200 results sorted by score
```
