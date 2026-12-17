import json
from pathlib import Path
import os
from dotenv import load_dotenv
import requests
import re
from urllib.parse import urlsplit, parse_qs, unquote

env_path = os.path.join('envs', 'media.env')
load_dotenv(dotenv_path=env_path)


def _youtube_api_key() -> str:
    key = os.getenv("YTAPI")
    if not key:
        raise ValueError("YouTube API key is missing. Set YTAPI in envs/media.env or in the environment.")
    return key


MEDIA_FILE = Path(__file__).resolve().parent / "media.json"


def get_media(owner):
    try:
        with open(MEDIA_FILE, "r") as f:
            data = json.load(f)
    except FileNotFoundError:
        return None

    requests = data.get(owner, {}).get("requests", [])
    if requests:
        ret = requests[0]
        with open(MEDIA_FILE, "w") as f:
            data.setdefault(owner, {})["requests"] = requests
            json.dump(data, f, indent=4)
        return ret
    else:
        return None 

def validate_media(owner, media, allow_local=False):
    if not isinstance(media, str) or any(ord(c) < 32 for c in media):
        raise ValueError("Invalid media URL")
    if allow_local and media.startswith("/api/local-media/"):
        parts = [unquote(p) for p in media.split("/")[3:]]
        if (len(parts) in (2, 3) and parts[0] == owner and
                all(p and p not in (".", "..") and "/" not in p and chr(92) not in p
                    and not any(ord(c) < 32 for c in p) for p in parts)
                and "?" not in media and "#" not in media):
            return "local", media
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", media):
        return "youtube", "https://youtu.be/" + media
    try:
        url = urlsplit(media)
        if url.scheme != "https" or url.username or url.password or url.port is not None:
            raise ValueError("Invalid media URL")
        host = url.hostname
        if host in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"):
            if host == "youtu.be":
                video_id = url.path[1:]
            elif url.path == "/watch":
                video_id = parse_qs(url.query).get("v", [""])[0]
            else:
                match = re.fullmatch(r"/(?:shorts|embed|v|e)/([^/]+)", url.path)
                video_id = match.group(1) if match else ""
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
                return "youtube", "https://youtu.be/" + video_id
        if host == "open.spotify.com" and re.fullmatch(r"/(?:track|album|playlist)/[A-Za-z0-9]+/?", url.path):
            return "spotify", "https://open.spotify.com" + url.path.rstrip("/")
    except ValueError:
        pass
    raise ValueError("Unsupported media URL")


def set_media(owner, user, media):
	platform, media = validate_media(owner, media)
	try:
		with open(MEDIA_FILE, "r") as f:
			data = json.load(f)
	except FileNotFoundError:
		data = {}

	if owner not in data:
		data[owner] = {"requests": []}#
        
	
	name = "Unknown"
    
	if(platform == "youtube"):
		video_id = media.split("v=")[-1].split("&")[0] if "v=" in media else media.split("/")[-1] if "/" in media else media
		api_url = "https://www.googleapis.com/youtube/v3/videos"
		response = requests.get(api_url, params={"part": "snippet", "id": video_id, "key": _youtube_api_key()}, timeout=10, allow_redirects=False)
		if response.status_code == 200:
			data_json = response.json()
			if data_json["items"]:
				name = data_json["items"][0]["snippet"]["title"]
			else:
				name = "Unknown YouTube Video"
		else:
			name = "Unknown YouTube Video"

	data[owner]["requests"].append({
		"Platform": platform,
        "song_name": name,
		"username": user,
		"media": media
	})
	with open(MEDIA_FILE, "w") as f:
		json.dump(data, f, indent=4)


def set_media_top(owner, user, media):
	platform, media = validate_media(owner, media, allow_local=True)
	# Same as set_media, but inserts at the FRONT of the queue (index 0).
	# Used for owner songs pushed from the Mediashare site so they play next
	# and sit in the top row for the Twitch bot. The owner marker is carried in
	# `user` (the Mediashare site sends "US<channel>").
	try:
		with open(MEDIA_FILE, "r") as f:
			data = json.load(f)
	except FileNotFoundError:
		data = {}

	if owner not in data:
		data[owner] = {"requests": []}

	name = "Unknown"

	if(platform == "youtube"):
		video_id = media.split("v=")[-1].split("&")[0] if "v=" in media else media.split("/")[-1] if "/" in media else media
		api_url = "https://www.googleapis.com/youtube/v3/videos"
		response = requests.get(api_url, params={"part": "snippet", "id": video_id, "key": _youtube_api_key()}, timeout=10, allow_redirects=False)
		if response.status_code == 200:
			data_json = response.json()
			if data_json["items"]:
				name = data_json["items"][0]["snippet"]["title"]
			else:
				name = "Unknown YouTube Video"
		else:
			name = "Unknown YouTube Video"

	data[owner]["requests"].insert(0, {
		"Platform": platform,
		"song_name": name,
		"username": user,
		"media": media,
		"owner_song": True
	})
	with open(MEDIA_FILE, "w") as f:
		json.dump(data, f, indent=4)


def get_all_media(owner):
    try:
        with open(MEDIA_FILE, "r") as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    return data.get(owner, {}).get("requests", [])


def remove_media(owner, index):
	try:
		with open(MEDIA_FILE, "r") as f:
			data = json.load(f)
	except FileNotFoundError:
		return False

	requests = data.get(owner, {}).get("requests", [])
	if 0 <= index < len(requests):
		requests.pop(index)
		with open(MEDIA_FILE, "w") as f:
			data.setdefault(owner, {})["requests"] = requests
			json.dump(data, f, indent=4)
		return True
	else:
		return False
