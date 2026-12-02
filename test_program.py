# Written by: Russell Stanko
# Date: 12/02/2026
# Test program for the Fuzzy Search microservice
# start the service first (cd src, python app.py), then run: python test_program.py
#
# this only talks to the service over HTTP. it doesn't import app.py

import json
import random
import urllib.error
import urllib.parse
import urllib.request

URL = "http://127.0.0.1:5047"

passed = 0
failed = 0


# sends a request and gives back (status code, json response)
def send(method, path, body=None, key=None):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if key:
        headers["X-Write-Key"] = key
    request = urllib.request.Request(URL + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        # 400/401/403/404 end up here but they still have a json body
        return error.code, json.loads(error.read().decode("utf-8"))


def search(collection, words):
    return send("GET", f"/collections/{collection}/search?q=" + urllib.parse.quote(words))


def check(description, result):
    global passed, failed
    if result:
        print("  PASS", description)
        passed += 1
    else:
        print("  FAIL", description)
        failed += 1


# make sure the service is running first
try:
    send("GET", "/collections/none/search?q=x")
except urllib.error.URLError:
    print("Could not reach the Fuzzy Search service at " + URL)
    print("Start it with: cd src, then python app.py")
    raise SystemExit

# random names so the test can run more than once (collections are saved to a file)
bags = f"bags{random.randint(1000, 9999)}"
devices = f"devices{random.randint(1000, 9999)}"

print("=== Setup: make a collection and add items ===")
status, data = send("POST", "/collections", {"name": bags, "fields": ["name", "serial"]})
print(" ", data)
check("making a collection returns 201", status == 201)
check("it sends back a write key", "write_key" in data)
key = data["write_key"]

send("PUT", f"/collections/{bags}/items/bag-7", {"name": "Speedy 30 Monogram", "serial": "SN4521"}, key)
send("PUT", f"/collections/{bags}/items/bag-12", {"name": "Alma BB", "serial": "SN7730"}, key)
status, data = send("PUT", f"/collections/{bags}/items/bag-42", {"name": "Neverfull MM", "serial": "SN1188"}, key)
check("adding an item returns 200", status == 200)

print("=== Story 1: find items despite typos ===")
status, data = search(bags, "speedy monogrm")
print(" ", data["results"][0]["item"]["name"], "score", data["results"][0]["score"])
check("'speedy monogrm' finds Speedy 30 Monogram first", data["results"][0]["id"] == "bag-7")

status, data = search(bags, "monogram speedy")
check("words out of order still find it first", data["results"][0]["id"] == "bag-7")

status, data = search(bags, "4521")
check("part of a serial number finds the bag", data["results"][0]["id"] == "bag-7")

status, data = search(bags, "a")
scores = [r["score"] for r in data["results"]]
print("  scores for 'a':", scores)
check("every score is from 0 to 100", all(0 <= s <= 100 for s in scores))
check("results are sorted highest score first", scores == sorted(scores, reverse=True))

status, data = search(bags, "zzqxv")
print(" ", data)
check("no match gives 200 with an empty list", status == 200 and data["results"] == [])

print("=== Story 2: keep the collection in sync ===")
status, data = search(bags, "neverfull")
check("an added item can be found", data["results"][0]["id"] == "bag-42")

send("PUT", f"/collections/{bags}/items/bag-42", {"name": "Neverfull GM", "serial": "SN1188"}, key)
status, data = search(bags, "neverfull gm")
check("after an update the new name comes up first", data["results"][0]["id"] == "bag-42")
status, data = send("GET", f"/collections/{bags}/items/bag-42")
check("the old name is gone", data["name"] == "Neverfull GM")

status, data = send("DELETE", f"/collections/{bags}/items/bag-42", key=key)
check("removing an item returns 200", status == 200)
status, data = search(bags, "neverfull")
check("a removed item doesn't come back in searches", all(r["id"] != "bag-42" for r in data["results"]))

print("=== Write keys and errors ===")
status, data = send("PUT", f"/collections/{bags}/items/bag-99", {"name": "Fake Bag"})
print(" ", data)
check("no write key gives 401", status == 401)

status, data = send("PUT", f"/collections/{bags}/items/bag-99", {"name": "Fake Bag"}, "not-a-real-key")
check("a wrong write key gives 401", status == 401)

status, other = send("POST", "/collections", {"name": devices, "fields": ["name"]})
status, data = send("PUT", f"/collections/{bags}/items/bag-99", {"name": "Fake Bag"}, other["write_key"])
print(" ", data)
check("another collection's key gives 403", status == 403)
status, data = search(bags, "fake bag")
check("the collection didn't change", data["results"] == [])

status, data = search("nothing-here", "bag")
check("searching a collection that doesn't exist gives 404", status == 404)

status, data = send("GET", f"/collections/{bags}/search?q=")
check("an empty search gives 400", status == 400)

print()
print(f"{passed} passed, {failed} failed")
