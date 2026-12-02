# Written by: Russell Stanko
# Date: 12/02/2026
# Fuzzy Search microservice for PNW Monoliths CS361
# a site makes a collection (bags, devices, workouts...), adds its items to it,
# then searches it. typos, half names and words out of order still find things

import json
import os
import secrets
from difflib import SequenceMatcher
from flask import Flask, jsonify, request

app = Flask(__name__)

PORT = 5047
DATA_FILE = "data.json"


# ---------- saving and loading ----------

# everything lives in one dict that gets saved to data.json after every change,
# so collections are still there after the service restarts
def load_data():
    if not os.path.exists(DATA_FILE):
        return {}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(collections, f, indent=2)


collections = load_data()


# ---------- scoring ----------

def similar(a, b):
    # 0 to 1, how alike two words or strings are
    return SequenceMatcher(None, a, b).ratio()


def word_score(query_word, field_words):
    # best match for one search word against the words in a field.
    # "dead" counts as a full match for "deadlift" since it's the start of it
    best = 0
    for word in field_words:
        if word.startswith(query_word) or query_word in word:
            return 1
        best = max(best, similar(query_word, word))
    return best


def score_text(query, text):
    query = query.lower().strip()
    text = str(text).lower()

    # compare the whole thing, and also word by word so the order doesn't matter
    whole = similar(query, text)
    field_words = text.split()
    query_words = query.split()
    total = 0
    for q in query_words:
        total += word_score(q, field_words)
    by_words = total / len(query_words)

    return round(max(whole, by_words) * 100)


def get_score(result):
    # used to sort results from highest score to lowest
    return result["score"]


def score_item(query, item, fields):
    # an item's score is its best score across the fields the collection searches
    best = 0
    for field in fields:
        if field in item:
            best = max(best, score_text(query, item[field]))
    return best


# ---------- helpers ----------

def error(message, status):
    return jsonify({"error": message}), status


def check_key(name):
    # returns an error response if the write key is wrong, or None if it's ok
    key = request.headers.get("X-Write-Key")
    if not key:
        return error("missing write key (send it in the X-Write-Key header)", 401)
    if key == collections[name]["write_key"]:
        return None
    # a real key for some other collection gets 403, a made up one gets 401
    for other in collections.values():
        if other["write_key"] == key:
            return error("that write key belongs to a different collection", 403)
    return error("wrong write key", 401)


# ---------- routes ----------

@app.route("/collections", methods=["POST"])
def create_collection():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return error("request body must be a JSON object", 400)

    name = body.get("name")
    fields = body.get("fields")
    if not isinstance(name, str) or name.strip() == "":
        return error("name has to be a non-empty string", 400)
    if not isinstance(fields, list) or len(fields) == 0 or not all(isinstance(f, str) for f in fields):
        return error("fields has to be a list of field names to search, like [\"name\"]", 400)
    if name in collections:
        return error(f"collection {name} already exists", 409)

    key = secrets.token_hex(16)
    collections[name] = {"write_key": key, "fields": fields, "items": {}}
    save_data()
    # this is the only time the key is sent back, so the site has to keep it
    return jsonify({"name": name, "fields": fields, "write_key": key}), 201


@app.route("/collections/<name>/items/<item_id>", methods=["PUT"])
def add_or_update_item(name, item_id):
    if name not in collections:
        return error(f"no collection named {name}", 404)
    problem = check_key(name)
    if problem:
        return problem

    item = request.get_json(silent=True)
    if not isinstance(item, dict):
        return error("item must be a JSON object", 400)

    # PUT replaces the whole item, so an old name doesn't hang around after an update
    item["id"] = item_id
    collections[name]["items"][item_id] = item
    save_data()
    return jsonify({"saved": item})


@app.route("/collections/<name>/items/<item_id>", methods=["DELETE"])
def remove_item(name, item_id):
    if name not in collections:
        return error(f"no collection named {name}", 404)
    problem = check_key(name)
    if problem:
        return problem
    if item_id not in collections[name]["items"]:
        return error(f"no item with id {item_id}", 404)

    del collections[name]["items"][item_id]
    save_data()
    return jsonify({"removed": item_id})


@app.route("/collections/<name>/items/<item_id>", methods=["GET"])
def get_item(name, item_id):
    if name not in collections:
        return error(f"no collection named {name}", 404)
    if item_id not in collections[name]["items"]:
        return error(f"no item with id {item_id}", 404)
    return jsonify(collections[name]["items"][item_id])


@app.route("/collections/<name>/search", methods=["GET"])
def search(name):
    if name not in collections:
        return error(f"no collection named {name}", 404)

    query = request.args.get("q", "").strip()
    if query == "":
        return error("add what to search for, like ?q=speedy", 400)
    try:
        limit = int(request.args.get("limit", 10))
    except ValueError:
        return error("limit has to be a whole number", 400)

    fields = collections[name]["fields"]
    results = []
    for item in collections[name]["items"].values():
        score = score_item(query, item, fields)
        # anything under 60 isn't really a match, so it's left out
        if score >= 60:
            results.append({"id": item["id"], "score": score, "item": item})

    results.sort(key=get_score, reverse=True)
    return jsonify({"query": query, "results": results[:limit]})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=PORT, debug=True)
