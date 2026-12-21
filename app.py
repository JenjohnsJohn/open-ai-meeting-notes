import json
import os
from pathlib import Path
import shlex
import sys
import tempfile


def save(path, data):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as file:
        json.dump(data, file, allow_nan=False)
    os.replace(file.name, path)


def run(folder, command):
    path = folder / STATE
    backup = folder / (STATE + ".backup")
    if command == "restore":
        data = json.loads(backup.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("invalid backup")
        save(path, data)
        return data
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if command == "backup":
        save(backup, data)
        return "backup saved"
    if command == "show":
        return data
    args = shlex.split(command)
    if not args:
        raise ValueError("missing command")
    output = handle(data, *args)
    save(path, data)
    return output


STATE = "open-ai-meeting-notes.json"
HELP = "note \"line\" | summarize"

import http.client


def generate(prompt):
    model = os.environ.get("LOCAL_MODEL")
    if not model:
        return {"preview": prompt}
    client = http.client.HTTPConnection("127.0.0.1", 11434, timeout=60)
    try:
        body = json.dumps({"model": model, "prompt": prompt, "stream": False})
        client.request("POST", "/api/generate", body, {"Content-Type":"application/json"})
        response = client.getresponse()
        if response.status != 200:
            raise ValueError("model unavailable")
        return json.loads(response.read(2_000_000))["response"]
    except http.client.HTTPException as error:
        raise ValueError("model request failed") from error
    finally:
        client.close()

def handle(data, action, *args):
    lines = data.setdefault("lines", [])
    if action == "note" and len(args) == 1:
        lines.append(args[0])
        return len(lines)
    if action == "summarize" and lines:
        data["brief"] = generate("Extract decisions and actions from:\n"+"\n".join(lines))
        return data["brief"]
    raise ValueError("add notes first")


if __name__ == "__main__":
    print(HELP)
    print("show | backup | restore | quit")
    for line in sys.stdin:
        if line.strip() == "quit":
            break
        try:
            print(json.dumps(run(Path.cwd(), line.strip()), ensure_ascii=True))
        except (ValueError, KeyError, TypeError, OSError, IndexError, OverflowError) as error:
            print("Check input or local data:", type(error).__name__)
