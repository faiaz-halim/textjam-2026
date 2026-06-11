import urllib.request
import json
import urllib.error
import urllib.parse

def test_official():
    try:
        req = urllib.request.Request("https://official-joke-api.appspot.com/jokes/random")
        with urllib.request.urlopen(req, timeout=5) as resp:
            print("Official:", json.loads(resp.read().decode("utf-8")))
    except Exception as e:
        print("Official error:", e)

def test_groandeck():
    try:
        req = urllib.request.Request("https://groandeck.com/api/v1/random")
        with urllib.request.urlopen(req, timeout=5) as resp:
            print("Groandeck:", json.loads(resp.read().decode("utf-8")))
    except Exception as e:
        print("Groandeck error:", e)

test_official()
test_groandeck()
